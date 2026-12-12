"""Carga idempotente de OP-01: descargar → normalizar → validar → publicar.

La garantía de idempotencia tiene dos patas:

1. **Sobrescritura de partición**: cada par (proveedor, fecha efectiva)
   se publica con ``os.replace`` atómico, así que reejecutar la misma carga
   deja el mismo estado lógico y nunca duplica filas.
2. **Huella lógica**: el manifiesto guarda el SHA-256 del contenido
   canónico. Si una reejecución produce la misma huella, se omite la
   escritura y la partición queda marcada como reutilizada.

Un corte a mitad de escritura no deja partición parcial visible: el
temporal se limpia y la versión anterior sigue intacta.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from fx.errores import EsquemaInvalidoError
from fx.ingest import http_client
from fx.ingest.frankfurter_normalize import normalizar_respuesta_filtrada
from fx.ingest.fx_policy import PoliticaFx, agrupar_por_proveedor, validar_respuesta
from fx.io import barrer_temporales_huerfanos, escribir_archivo_atomico, ruta_particion_hive
from fx.ops import MetricasEjecucion, MetricasGrupo, escribir_salud

LOG = logging.getLogger(__name__)

Descargador = Callable[[str], Any]


@dataclass(frozen=True)
class ConfigCarga:
    raiz_datos: Path
    base_url: str = http_client.URL_POR_DEFECTO
    base: str = "EUR"
    uso: str = "INFORMATIONAL_REFERENCE"
    timeout_s: float = http_client.TIMEOUT_S_POR_DEFECTO
    reintentos: int = http_client.REINTENTOS_POR_DEFECTO


def huella_logica(filas: list[dict[str, Any]]) -> str:
    """SHA-256 del contenido canónico ordenado por (quote, fecha)."""
    canonico = json.dumps(
        sorted(filas, key=lambda f: (f["quote"], f["fecha_efectiva"])),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _rate_types_por_proveedor(politica: PoliticaFx) -> dict[str, str]:
    resultado: dict[str, str] = {}
    for fuente in politica.fuentes.values():
        anterior = resultado.setdefault(fuente.proveedor, fuente.rate_type)
        if anterior != fuente.rate_type:
            raise EsquemaInvalidoError(
                f"{fuente.proveedor} tiene rate_type incompatibles: no se puede "
                "elegir catálogo sin ambigüedad."
            )
    return resultado


def _leer_manifiesto(particion: Path) -> dict[str, Any] | None:
    manifiesto = particion / "_manifiesto.json"
    if not manifiesto.is_file():
        return None
    try:
        return json.loads(manifiesto.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _particion_intacta(particion: Path) -> bool:
    """True si el parquet y el crudo existen y el parquet no está truncado.

    La huella del manifiesto no basta para reutilizar: si el parquet se
    borró o se truncó por fuera de la carga, reutilizar daría por buena
    una partición ilegible y la salud quedaría en ``ok`` sin datos.
    """
    parquet = particion / "data.parquet"
    if not parquet.is_file() or not (particion / "crudo.json").is_file():
        return False
    try:
        with parquet.open("rb") as fichero:
            cabecera = fichero.read(4)
            fichero.seek(-4, 2)
            pie = fichero.read(4)
    except OSError:
        return False
    return cabecera == b"PAR1" and pie == b"PAR1"


def publicar_particion(
    particion: Path,
    *,
    filas: list[dict[str, Any]],
    crudo: Any,
    manifiesto: Mapping[str, Any],
) -> bool:
    """Publica partición + crudo + manifiesto; True si escribió, False si era idéntica.

    La comparación se hace contra la huella del manifiesto existente: si
    coincide, no se toca nada y la carga cuenta como reutilizada.
    """
    huella = huella_logica(filas)
    anterior = _leer_manifiesto(particion)
    if (
        anterior is not None
        and anterior.get("huella_logica") == huella
        and _particion_intacta(particion)
    ):
        LOG.info(
            "carga.particion_reutilizada",
            extra={"particion": str(particion), "filas": len(filas)},
        )
        return False

    marco = pl.DataFrame(filas)
    crudo_texto = json.dumps(crudo, ensure_ascii=False, indent=2, sort_keys=True)
    manifiesto_texto = json.dumps(
        {**dict(manifiesto), "huella_logica": huella}, ensure_ascii=False, indent=2
    )

    def _escribir_parquet(temporal: Path) -> None:
        marco.write_parquet(temporal)

    def _escribir_texto(texto: str) -> Callable[[Path], None]:
        def _escribir(temporal: Path) -> None:
            temporal.write_text(texto, encoding="utf-8")

        return _escribir

    escribir_archivo_atomico(particion / "data.parquet", _escribir_parquet)
    escribir_archivo_atomico(particion / "crudo.json", _escribir_texto(crudo_texto))
    escribir_archivo_atomico(particion / "_manifiesto.json", _escribir_texto(manifiesto_texto))
    LOG.info(
        "carga.particion_publicada",
        extra={"particion": str(particion), "filas": len(filas), "huella": huella[:12]},
    )
    return True


def ejecutar_carga(
    politica: PoliticaFx,
    config: ConfigCarga,
    fecha_solicitada: date,
    *,
    descargador: Descargador | None = None,
) -> MetricasEjecucion:
    """Ejecuta una carga completa para ``fecha_solicitada`` y devuelve métricas.

    Un grupo que falla (red o esquema) se registra en las métricas y no
    bloquea a los demás; el estado de salud final refleja si hubo fallos.
    """
    if descargador is None:

        def _descargar(url: str) -> Any:
            return http_client.descargar_tasas(
                url, timeout_s=config.timeout_s, reintentos=config.reintentos
            )

        descargador = _descargar

    raiz_datos = Path(config.raiz_datos)
    huerfanos = barrer_temporales_huerfanos(raiz_datos)
    if huerfanos:
        LOG.warning(
            "carga.temporales_huerfanos_barridos",
            extra={"eliminados": len(huerfanos)},
        )
    marcador = raiz_datos / "estado" / "carga_en_curso.json"
    if marcador.is_file():
        try:
            anterior = json.loads(marcador.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            anterior = {}
        LOG.warning(
            "carga.anterior_sin_terminar",
            extra={"marcador_anterior": anterior},
        )
    marcador.parent.mkdir(parents=True, exist_ok=True)
    marcador.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "inicio": datetime.now(UTC).isoformat(timespec="seconds"),
                "fecha_solicitada": fecha_solicitada.isoformat(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    metricas = MetricasEjecucion(
        inicio=datetime.now(UTC).isoformat(timespec="seconds"),
        fecha_solicitada=fecha_solicitada.isoformat(),
    )
    rate_types = _rate_types_por_proveedor(politica)

    for proveedor, divisas in agrupar_por_proveedor(politica).items():
        grupo = MetricasGrupo(proveedor=proveedor, fecha_efectiva="", divisas=sorted(divisas))
        metricas.grupos.append(grupo)
        inicio_grupo = time.monotonic()
        LOG.info(
            "carga.grupo_inicio",
            extra={"proveedor": proveedor, "fecha": fecha_solicitada.isoformat()},
        )
        try:
            url = http_client.construir_url(
                config.base_url,
                fecha=fecha_solicitada,
                base=config.base,
                divisas=list(divisas),
                proveedor=proveedor,
            )
            payload = descargador(url)
            filas = normalizar_respuesta_filtrada(
                payload,
                fecha_solicitada=fecha_solicitada,
                proveedor_esperado=proveedor,
                rate_type_por_proveedor=rate_types,
                policy_version=politica.version,
            )
            validar_respuesta(
                filas,
                proveedor_esperado=proveedor,
                divisas_pedidas=list(divisas),
                fecha_solicitada=fecha_solicitada,
                politica=politica,
                uso=config.uso,
            )
            # La partición se nombra por fecha EFECTIVA (puede ser anterior
            # en fin de semana), no por la solicitada.
            filas_por_fecha: dict[str, list[dict[str, Any]]] = {}
            for fila in filas:
                filas_por_fecha.setdefault(fila["fecha_efectiva"], []).append(fila)
            for fecha_efectiva, filas_fecha in sorted(filas_por_fecha.items()):
                particion = ruta_particion_hive(
                    config.raiz_datos / "bronze" / "tipos_cambio",
                    {"provider": proveedor, "fecha_efectiva": fecha_efectiva},
                )
                escribio = publicar_particion(
                    particion,
                    filas=filas_fecha,
                    crudo=payload,
                    manifiesto={
                        "proveedor": proveedor,
                        "fecha_solicitada": fecha_solicitada.isoformat(),
                        "fecha_efectiva": fecha_efectiva,
                        "divisas": sorted(f["quote"] for f in filas_fecha),
                        "filas": len(filas_fecha),
                        "policy_version": politica.version,
                        "uso": config.uso,
                    },
                )
                if escribio:
                    grupo.filas += len(filas_fecha)
                else:
                    grupo.filas += len(filas_fecha)
                    grupo.reutilizada = True
            grupo.fecha_efectiva = ",".join(sorted(filas_por_fecha))
        except Exception as exc:  # noqa: BLE001 — el grupo no debe tumbar la carga
            grupo.error = f"{type(exc).__name__}: {exc}"
            LOG.error(
                "carga.grupo_error",
                extra={"proveedor": proveedor, "error": grupo.error},
            )
        finally:
            grupo.duracion_s = round(time.monotonic() - inicio_grupo, 2)

    metricas.fin = datetime.now(UTC).isoformat(timespec="seconds")
    if not metricas.fallos:
        estado = "ok"
    elif len(metricas.fallos) >= len(metricas.grupos):
        estado = "error"
    else:
        estado = "degradado"
    marcador.unlink(missing_ok=True)
    escribir_salud(
        config.raiz_datos,
        estado=estado,
        metricas=metricas,
        detalle=(
            "Carga completa sin fallos."
            if estado == "ok"
            else (
                "Ningún grupo publicó: revisa la fuente antes de reejecutar."
                if estado == "error"
                else f"Fallaron los grupos: {', '.join(metricas.fallos)}."
            )
        ),
    )
    LOG.info(
        "carga.fin",
        extra={
            "fecha": fecha_solicitada.isoformat(),
            "filas": metricas.filas_totales,
            "fallos": metricas.fallos,
            "estado": estado,
        },
    )
    return metricas
