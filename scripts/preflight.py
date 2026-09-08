"""Comprobación de prearranque: no descarga tasas ni escribe en ``data/``.

Ejecutar antes de la primera ingesta y tras cambiar configuración. Con
``--network`` compara el catálogo remoto actual con los proveedores aprobados,
pero nunca actualiza la política automáticamente.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from fx.errores import ConfiguracionInvalidaError
from fx.ingest.fx_policy import PoliticaFx, leer_politica
from fx.ingest.provider_catalog import leer_y_validar_catalogo, validar_catalogo

RAIZ = Path(__file__).resolve().parents[1]
RUTA_PIPELINE = RAIZ / "config" / "pipeline.yml"
RUTA_POLITICA = RAIZ / "config" / "fx_sources.yml"
RUTA_CATALOGO = RAIZ / "config" / "frankfurter_providers.json"
URL_CATALOGO = "https://api.frankfurter.dev/v2/providers"
_CAMPOS_SNAPSHOT = {
    "key",
    "name",
    "country_code",
    "rate_type",
    "pivot_currency",
    "data_url",
    "terms_url",
    "start_date",
    "end_date",
    "publish_cadence",
    "currencies",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Comprueba si OP-01 puede arrancar con seguridad.")
    parser.add_argument(
        "--network",
        action="store_true",
        help="compara /v2/providers actual sin descargar tipos de cambio",
    )
    args = parser.parse_args()

    comprobaciones: list[str] = []
    try:
        _python(comprobaciones)
        politica = leer_politica(RUTA_POLITICA)
        rate_types = leer_y_validar_catalogo(RUTA_CATALOGO, politica)
        comprobaciones.append(
            f"política y snapshot coherentes ({len(politica.fuentes)} divisas, "
            f"{len(rate_types)} proveedores)"
        )
        cfg = _leer_pipeline()
        _validar_pipeline(cfg)
        comprobaciones.append("pipeline.yml cerrado y con automatización desactivada")
        _validar_git()
        comprobaciones.append("sin datos ni secretos versionados")
        if args.network:
            cambio = _validar_red(politica)
            comprobaciones.append("catálogo remoto compatible con la política aprobada")
            if cambio:
                comprobaciones.append(
                    "AVISO: cambió la estructura seleccionada; revisar un snapshot nuevo"
                )
    except (ConfiguracionInvalidaError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"PREARRANQUE: NO LISTO\n- {exc}", file=sys.stderr)
        return 1

    print("PREARRANQUE: LISTO")
    for item in comprobaciones:
        print(f"- {item}")
    if not args.network:
        print("- red no comprobada (añade --network antes de la primera ejecución real)")
    return 0


def _python(resultado: list[str]) -> None:
    if sys.version_info[:2] != (3, 12):
        raise ConfiguracionInvalidaError(
            "Python debe ser 3.12.x; se está usando "
            f"{sys.version_info.major}.{sys.version_info.minor}."
        )
    resultado.append(f"Python {sys.version_info.major}.{sys.version_info.minor}")


def _leer_pipeline() -> dict[str, Any]:
    try:
        cfg = yaml.safe_load(RUTA_PIPELINE.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfiguracionInvalidaError(f"No se pudo leer {RUTA_PIPELINE}: {exc}") from exc
    if not isinstance(cfg, dict):
        raise ConfiguracionInvalidaError("pipeline.yml debe contener un objeto.")
    return cfg


def _validar_pipeline(cfg: dict[str, Any]) -> None:
    if set(cfg) != {"version", "entorno", "frankfurter", "rutas", "publicacion", "programacion"}:
        raise ConfiguracionInvalidaError("Claves raíz inesperadas en pipeline.yml.")
    if cfg.get("version") != 1 or cfg.get("entorno") != "dev":
        raise ConfiguracionInvalidaError("pipeline.yml debe estar en version=1 y entorno=dev.")
    frankfurter = cfg.get("frankfurter")
    if not isinstance(frankfurter, dict):
        raise ConfiguracionInvalidaError("Falta el bloque frankfurter de pipeline.yml.")
    if frankfurter.get("base_url") != "https://api.frankfurter.dev/v2":
        raise ConfiguracionInvalidaError("La base_url de Frankfurter no es la aprobada.")
    if frankfurter.get("uso_diario") != "INFORMATIONAL_REFERENCE":
        raise ConfiguracionInvalidaError("El uso diario debe ser INFORMATIONAL_REFERENCE.")
    if frankfurter.get("concurrencia_maxima") != 1:
        raise ConfiguracionInvalidaError("El prearranque exige concurrencia_maxima=1.")
    backfill = frankfurter.get("backfill")
    if not isinstance(backfill, dict) or not isinstance(backfill.get("desde"), date):
        raise ConfiguracionInvalidaError("backfill.desde debe ser una fecha YAML explícita.")
    dias = backfill.get("dias_por_bloque")
    if not isinstance(dias, int) or isinstance(dias, bool) or not 1 <= dias <= 366:
        raise ConfiguracionInvalidaError("dias_por_bloque debe estar entre 1 y 366.")
    if backfill.get("reanudar_desde_manifiesto") is not True:
        raise ConfiguracionInvalidaError("El backfill debe poder reanudarse desde manifiesto.")
    if backfill.get("aceptar_fila_contexto_anterior") is not True:
        raise ConfiguracionInvalidaError("Debe declararse la fila de contexto anterior de rangos.")
    programacion = cfg.get("programacion")
    if not isinstance(programacion, dict) or programacion.get("habilitada") is not False:
        raise ConfiguracionInvalidaError(
            "No se habilita el schedule antes de dos ejecuciones manuales."
        )
    rutas = cfg.get("rutas")
    if not isinstance(rutas, dict) or set(rutas) != {
        "raw",
        "bronze",
        "manifests",
        "quarantine",
        "logs",
    }:
        raise ConfiguracionInvalidaError("El contrato de rutas está incompleto.")
    for nombre, valor in rutas.items():
        ruta = Path(str(valor))
        if ruta.is_absolute() or ".." in ruta.parts or not ruta.parts or ruta.parts[0] != "data":
            raise ConfiguracionInvalidaError(f"Ruta {nombre} insegura o fuera de data/: {valor!r}.")


def _validar_git() -> None:
    salida = subprocess.check_output(
        ["git", "ls-files"], cwd=RAIZ, text=True, encoding="utf-8"
    ).splitlines()
    prohibidas = [
        ruta
        for ruta in salida
        if Path(ruta).name == ".env"
        or Path(ruta).suffix.lower() in {".parquet", ".duckdb", ".pbix"}
    ]
    if prohibidas:
        raise ConfiguracionInvalidaError(f"Artefactos locales versionados: {prohibidas}.")


def _validar_red(politica: PoliticaFx) -> bool:
    peticion = urllib.request.Request(URL_CATALOGO, headers={"User-Agent": "fx-aeropuertos/0.1"})
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:  # noqa: S310
        contenido = respuesta.read()
    remoto = json.loads(contenido)
    if not isinstance(remoto, list):
        raise ConfiguracionInvalidaError("El catálogo remoto ya no es una lista.")
    snapshot = json.loads(RUTA_CATALOGO.read_text(encoding="utf-8"))
    claves = {item["key"] for item in snapshot["providers"]}
    seleccion = [
        {campo: item.get(campo) for campo in _CAMPOS_SNAPSHOT}
        for item in remoto
        if isinstance(item, dict) and item.get("key") in claves
    ]
    candidato = {
        "schema_version": 1,
        "source_url": URL_CATALOGO,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "source_sha256": hashlib.sha256(contenido).hexdigest(),
        "scope": "providers_approved_or_under_review",
        "providers": seleccion,
    }
    validar_catalogo(candidato, politica)
    return _firma_estructural(candidato) != _firma_estructural(snapshot)


def _firma_estructural(catalogo: dict[str, Any]) -> str:
    """Ignora metadatos de captura y ``end_date``, que avanza cada publicación."""
    proveedores = []
    for item in sorted(catalogo["providers"], key=lambda proveedor: proveedor["key"]):
        estable = {clave: valor for clave, valor in item.items() if clave != "end_date"}
        proveedores.append(estable)
    return json.dumps(proveedores, sort_keys=True, ensure_ascii=False)


if __name__ == "__main__":
    raise SystemExit(main())
