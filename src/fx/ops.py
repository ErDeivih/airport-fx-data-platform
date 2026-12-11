"""Observabilidad mínima: logs estructurados, métricas y salud.

Los logs salen en JSON por línea para poder filtrarlos por partición sin
leer miles de líneas de texto libre. Las métricas de cada ejecución se
guardan junto al manifiesto de la carga y el estado global en
``estado/salud.json``, que es lo que vigila la CI, Docker y los drills.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path


class FormateadorJson(logging.Formatter):
    """Formatea cada registro como un objeto JSON en una línea."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        evento = {
            "momento": datetime.now(UTC).isoformat(timespec="seconds"),
            "nivel": record.levelname.lower(),
            "modulo": record.name,
            "mensaje": record.getMessage(),
        }
        for clave, valor in record.__dict__.items():
            if clave not in (
                "args",
                "asctime",
                "created",
                "exc_info",
                "exc_text",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "module",
                "msecs",
                "msg",
                "name",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "stack_info",
                "taskName",
                "thread",
                "threadName",
            ):
                try:
                    json.dumps(valor)
                    evento[clave] = valor
                except (TypeError, ValueError):
                    evento[clave] = str(valor)
        return json.dumps(evento, ensure_ascii=False)


def configurar_logs(nivel: str = "INFO") -> None:
    """Configura la raíz de logging una vez; llamar al arrancar cada CLI."""
    raiz = logging.getLogger()
    if any(isinstance(manejador.formatter, FormateadorJson) for manejador in raiz.handlers):
        return
    manejador = logging.StreamHandler()
    manejador.setFormatter(FormateadorJson())
    raiz.addHandler(manejador)
    raiz.setLevel(getattr(logging, nivel.upper(), logging.INFO))


@dataclass
class MetricasGrupo:
    proveedor: str
    fecha_efectiva: str
    divisas: list[str]
    filas: int = 0
    duracion_s: float = 0.0
    reutilizada: bool = False
    error: str | None = None


@dataclass
class MetricasEjecucion:
    inicio: str = ""
    fin: str = ""
    fecha_solicitada: str = ""
    grupos: list[MetricasGrupo] = field(default_factory=list)

    @property
    def filas_totales(self) -> int:
        return sum(grupo.filas for grupo in self.grupos if grupo.error is None)

    @property
    def fallos(self) -> list[str]:
        return [grupo.proveedor for grupo in self.grupos if grupo.error is not None]

    def como_dict(self) -> dict:
        return {
            "inicio": self.inicio,
            "fin": self.fin,
            "fecha_solicitada": self.fecha_solicitada,
            "filas_totales": self.filas_totales,
            "fallos": self.fallos,
            "grupos": [asdict(grupo) for grupo in self.grupos],
        }


ESTADOS_SALUD = ("ok", "degradado", "error")


def escribir_salud(
    raiz_datos: str | Path,
    *,
    estado: str,
    metricas: MetricasEjecucion,
    detalle: str = "",
) -> Path:
    """Escribe ``estado/salud.json`` de forma atómica."""
    if estado not in ESTADOS_SALUD:
        raise ValueError(f"Estado de salud inválido: {estado!r}.")
    from fx.io import escribir_archivo_atomico

    raiz = Path(raiz_datos)
    destino = raiz / "estado" / "salud.json"
    contenido = {
        "estado": estado,
        "detalle": detalle,
        "actualizado_el": datetime.now(UTC).isoformat(timespec="seconds"),
        "metricas": metricas.como_dict(),
    }
    texto = json.dumps(contenido, ensure_ascii=False, indent=2)

    def _escribir(temporal: Path) -> None:
        temporal.write_text(texto, encoding="utf-8")

    escribir_archivo_atomico(destino, _escribir)
    return destino


def leer_salud(raiz_datos: str | Path) -> dict:
    """Lee el último estado de salud; lanza FileNotFoundError si no hay."""
    destino = Path(raiz_datos) / "estado" / "salud.json"
    return json.loads(destino.read_text(encoding="utf-8"))
