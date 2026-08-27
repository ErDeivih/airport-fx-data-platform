"""Primitivas de E/S segura para las futuras capas bronze, silver y gold.

Una escritura atómica publica el archivo nuevo de una sola vez: primero se crea
un temporal en el mismo directorio y después ``os.replace`` sustituye el destino.
Si el proceso falla antes, el archivo anterior continúa intacto.

Este módulo no conoce Polars ni Parquet. Quien llama aporta una función que
escribe el temporal; así la garantía se prueba ahora sin adelantar dependencias
ni acoplarla a un formato concreto.

LÍMITES DE LA GARANTÍA (conviene tenerlos delante, porque casi nadie los declara):

- **Atomicidad no es durabilidad.** ``os.replace`` publica el nombre de una vez,
  pero sin ``fsync`` del fichero antes y del **directorio** después, un corte de
  corriente puede dejar un nombre nuevo apuntando a contenido truncado, o perder
  el propio renombrado. Aquí se hacen los dos.
- **La unidad atómica es un fichero, no un directorio.** Un ``rename`` sobre un
  directorio solo funciona si el destino está vacío. Por eso en este proyecto
  cada partición es **un único** parquet: publicar atómicamente una partición de
  N ficheros no se hace con renombrados, se hace con un formato de tabla
  (Iceberg, Delta) que confirma un manifiesto.
- **Windows.** ``os.replace`` va por ``MoveFileExW``: falla con ``PermissionError``
  si el destino está abierto por otro proceso (Power BI leyendo ``gold/``, un
  antivirus). En POSIX ese caso funciona sin más.
- **Sistemas de ficheros de red y almacenamiento de objetos.** NFS y SMB no dan
  la garantía de extremo a extremo, y **S3 no tiene renombrado**: es COPY+DELETE,
  dos operaciones. La regla "una partición = un fichero" es lo que permite que un
  único ``PutObject`` siga siendo la publicación cuando esto viva en la nube.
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
        _sincronizar_directorio(destino.parent)
    except Exception as exc:
        temporal.unlink(missing_ok=True)
        if isinstance(exc, EscrituraAtomicaError):
            raise
        raise EscrituraAtomicaError(f"No se pudo escribir atómicamente {destino}: {exc}") from exc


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


def _sincronizar_directorio(directorio: Path) -> None:
    """Persiste la entrada de directorio creada por ``os.replace``.

    Sin esto, el contenido está a salvo pero el nombre nuevo puede perderse en un
    corte de corriente. En Windows no se puede abrir un directorio como fichero,
    así que la llamada se omite: allí la garantía la da el propio sistema.
    """
    try:
        descriptor = os.open(directorio, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)
