"""Primitivas de E/S segura para las futuras capas bronze, silver y gold.

Una escritura atómica publica el archivo nuevo de una sola vez: primero se crea
un temporal en el mismo directorio y después ``os.replace`` sustituye el destino.
Si el proceso falla antes, el archivo anterior continúa intacto.

Este módulo no conoce Polars ni Parquet. Quien llama aporta una función que
escribe el temporal; así la garantía se prueba ahora sin adelantar dependencias
ni acoplarla a un formato concreto.
"""

from __future__ import annotations

import os
import re
import uuid
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path

from fx.errores import EscrituraAtomicaError

_NOMBRE_PARTICION = re.compile(r"^[a-z][a-z0-9_]*$")


def escribir_archivo_atomico(
    destino: str | Path,
    escritor: Callable[[Path], None],
) -> None:
    """Escribe y sustituye un archivo sin dejar un destino parcial.

    ``escritor`` debe crear el archivo que recibe. El temporal vive junto al
    destino porque ``os.replace`` solo ofrece la garantía necesaria dentro del
    mismo sistema de archivos.
    """
    destino = Path(destino)
    if destino.exists() and destino.is_dir():
        raise EscrituraAtomicaError(f"El destino es un directorio: {destino}.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.parent / f".{destino.name}.{uuid.uuid4().hex}.tmp"

    try:
        escritor(temporal)
        if not temporal.is_file():
            raise EscrituraAtomicaError(
                f"El escritor terminó sin crear el temporal esperado: {temporal.name}."
            )
        # Fuerza el contenido al dispositivo antes de publicar el nombre final.
        # Windows exige un descriptor escribible para fsync; ``rb+`` funciona
        # también en Unix y no modifica el contenido por sí solo.
        with temporal.open("rb+") as archivo:
            os.fsync(archivo.fileno())
        os.replace(temporal, destino)
    except Exception as exc:
        temporal.unlink(missing_ok=True)
        if isinstance(exc, EscrituraAtomicaError):
            raise
        raise EscrituraAtomicaError(f"No se pudo escribir atómicamente {destino}: {exc}") from exc


def barrer_temporales_huerfanos(raiz: str | Path) -> list[Path]:
    """Elimina los temporales `.*.tmp` huérfanos bajo ``raiz``.

    Un kill -9 entre la creación del temporal y el ``os.replace`` deja el
    temporal abandonado: ``escribir_archivo_atomico`` ya no está vivo para
    limpiarlo. La siguiente carga debe barrerlos al arrancar para que no se
    acumulen. Solo toca ficheros ``.*.tmp``; lo demás no se toca nunca.
    Devuelve la lista de eliminados.
    """
    raiz = Path(raiz)
    eliminados: list[Path] = []
    if not raiz.is_dir():
        return eliminados
    for candidato in sorted(raiz.rglob("*.tmp")):
        if not candidato.is_file() or not candidato.name.startswith("."):
            continue
        try:
            candidato.unlink()
            eliminados.append(candidato)
        except OSError:
            continue
    return eliminados


def ruta_particion_hive(
    raiz: str | Path,
    particiones: Mapping[str, str | int | date],
) -> Path:
    """Construye ``clave=valor`` sin permitir escapes ni nombres ambiguos."""
    if not particiones:
        raise ValueError("Debe indicarse al menos una partición.")
    ruta = Path(raiz)
    for clave, valor_crudo in particiones.items():
        if not _NOMBRE_PARTICION.fullmatch(clave):
            raise ValueError(f"Nombre de partición inválido: {clave!r}.")
        valor = valor_crudo.isoformat() if isinstance(valor_crudo, date) else str(valor_crudo)
        if not valor or valor in {".", ".."} or "/" in valor or "\\" in valor or "=" in valor:
            raise ValueError(f"Valor de partición inseguro para {clave}: {valor!r}.")
        ruta /= f"{clave}={valor}"
    return ruta
