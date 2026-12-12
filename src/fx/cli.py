"""CLI del proyecto: ingesta de OP-01 y lectura de salud.

Ejemplos:

    fx ingesta --ejemplo                 # carga la instantánea local, sin red
    fx ingesta --vivo --fecha 2026-08-14 # descarga de Frankfurter
    fx ingesta --vivo --desde 2026-08-10 --hasta 2026-08-14
    fx salud                             # muestra estado/salud.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import UTC, date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fx.ingest import http_client
from fx.ingest.fx_policy import leer_politica
from fx.ingest.loader import ConfigCarga, ejecutar_carga
from fx.ops import configurar_logs, leer_salud

LOG = logging.getLogger(__name__)

FECHA_EJEMPLO = date(2026, 8, 14)


def raiz_repo() -> Path:
    """Localiza la raíz del repo (config/ y datos-ejemplo/).

    Orden: variable FX_REPO_ROOT, directorio de trabajo, ubicación del
    paquete. Así el binario instalado en Docker (WORKDIR /app) y el uso
    local desde la raíz funcionan sin rutas quemadas.
    """
    candidatas = []
    if os.environ.get("FX_REPO_ROOT"):
        candidatas.append(Path(os.environ["FX_REPO_ROOT"]))
    candidatas.append(Path.cwd())
    candidatas.append(Path(__file__).resolve().parents[2])
    for candidata in candidatas:
        if (candidata / "config" / "fx_sources.yml").is_file():
            return candidata
    return Path.cwd()


def descargador_ejemplo(directorio: Path):
    """Devuelve un descargador que sirve la instantánea local por proveedor."""

    def _descargar(url: str):
        proveedor = parse_qs(urlparse(url).query).get("providers", [""])[0].lower()
        candidato = sorted(directorio.glob(f"{proveedor}_*.json"))
        if not candidato:
            raise FileNotFoundError(f"Sin instantánea de ejemplo para el proveedor {proveedor!r}.")
        return json.loads(candidato[0].read_text(encoding="utf-8"))

    return _descargar


def comando_ingesta(args: argparse.Namespace) -> int:
    configurar_logs()
    raiz = raiz_repo()
    raiz_datos = Path(args.raiz_datos)
    politica = leer_politica(raiz / "config" / "fx_sources.yml")
    config = ConfigCarga(
        raiz_datos=raiz_datos,
        base_url=args.base_url,
        uso=args.uso,
        timeout_s=args.timeout_s,
        reintentos=args.reintentos,
    )
    if args.ejemplo and args.vivo:
        print("Elige --ejemplo o --vivo, no ambos.", file=sys.stderr)
        return 2
    descargador = descargador_ejemplo(raiz / "datos-ejemplo") if args.ejemplo else None
    if args.fecha:
        fechas = [date.fromisoformat(args.fecha)]
    else:
        desde = date.fromisoformat(args.desde)
        hasta = date.fromisoformat(args.hasta)
        if hasta < desde:
            print("--hasta no puede ser anterior a --desde.", file=sys.stderr)
            return 2
        fechas = [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]

    fallos = 0
    for fecha in fechas:
        if args.ejemplo and fecha != FECHA_EJEMPLO:
            print(
                f"La instantánea de ejemplo solo cubre {FECHA_EJEMPLO}; "
                f"pide esa fecha o usa --vivo.",
                file=sys.stderr,
            )
            return 2
        metricas = ejecutar_carga(politica, config, fecha, descargador=descargador)
        LOG.info(
            "cli.ingesta_fecha",
            extra={
                "fecha": fecha.isoformat(),
                "filas": metricas.filas_totales,
                "fallos": metricas.fallos,
            },
        )
        fallos += len(metricas.fallos)
    return 1 if fallos else 0


def comando_salud(args: argparse.Namespace) -> int:
    raiz_datos = Path(args.raiz_datos)
    try:
        salud = leer_salud(raiz_datos)
    except FileNotFoundError:
        print(f"Sin salud registrada en {raiz_datos}/estado/salud.json.")
        return 2
    print(json.dumps(salud, ensure_ascii=False, indent=2))
    codigo = 0 if salud.get("estado") == "ok" else 1
    marcador = raiz_datos / "estado" / "carga_en_curso.json"
    if marcador.is_file():
        print(
            "Atención: la última carga no terminó (marcador "
            "estado/carga_en_curso.json presente: posible kill a mitad "
            "de escritura). Reejecuta la fecha antes de fiarte del estado.",
        )
        codigo = 1
    if args.max_antiguedad_h is not None:
        try:
            from datetime import datetime as _dt

            actualizado = _dt.fromisoformat(salud.get("actualizado_el", ""))
            edad_h = (_dt.now(UTC) - actualizado).total_seconds() / 3600
        except (ValueError, TypeError):
            print("Atención: no se pudo leer la antigüedad de la salud.")
            return 1
        if edad_h > args.max_antiguedad_h:
            print(
                f"Atención: la salud tiene {edad_h:.1f} h "
                f"(límite {args.max_antiguedad_h} h). La última carga es "
                "demasiado antigua: puede faltar el día de hoy.",
            )
            codigo = 1
    return codigo


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fx", description="Operativa de OP-01.")
    sub = parser.add_subparsers(dest="comando", required=True)

    ingesta = sub.add_parser("ingesta", help="Ejecutar una carga de tipos de cambio.")
    ingesta.add_argument("--fecha", default=None, help="Fecha solicitada (AAAA-MM-DD).")
    ingesta.add_argument("--desde", default="2026-08-14")
    ingesta.add_argument("--hasta", default="2026-08-14")
    ingesta.add_argument(
        "--ejemplo",
        action="store_true",
        help="Usar la instantánea local de datos-ejemplo (sin red).",
    )
    ingesta.add_argument(
        "--vivo", action="store_true", help="Descargar de Frankfurter (requiere red)."
    )
    ingesta.add_argument("--raiz-datos", default=os.environ.get("FX_DATA_ROOT", "data"))
    ingesta.add_argument(
        "--base-url",
        default=os.environ.get("FX_FRANKFURTER_URL", http_client.URL_POR_DEFECTO),
    )
    ingesta.add_argument("--uso", default="INFORMATIONAL_REFERENCE")
    ingesta.add_argument("--timeout-s", type=float, default=30.0)
    ingesta.add_argument("--reintentos", type=int, default=3)
    ingesta.set_defaults(funcion=comando_ingesta)

    salud = sub.add_parser("salud", help="Mostrar el último estado de salud.")
    salud.add_argument("--raiz-datos", default=os.environ.get("FX_DATA_ROOT", "data"))
    salud.add_argument(
        "--max-antiguedad-h",
        type=float,
        default=None,
        help="Falla (exit 1) si la salud es más antigua que estas horas.",
    )
    salud.set_defaults(funcion=comando_salud)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    return args.funcion(args)


if __name__ == "__main__":
    raise SystemExit(main())
