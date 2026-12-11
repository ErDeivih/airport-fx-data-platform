"""Drills de incidentes de OP-01: ensayar la rotura y medir la recuperación.

Cada escenario deja el sistema en un estado roto controlado, comprueba que
el daño está acotado (sin particiones parciales, sin duplicados) y mide el
tiempo de volver a verde. Todo funciona sin red, sobre la instantánea de
datos-ejemplo.

Uso:

    uv run python -X utf8 scripts/ensayar_incidentes.py --todos
    uv run python -X utf8 scripts/ensayar_incidentes.py --solo d1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from fx.errores import FuenteNoDisponibleError
from fx.ingest import loader
from fx.ingest.fx_policy import leer_politica
from fx.ingest.loader import ConfigCarga, ejecutar_carga
from fx.ops import configurar_logs, leer_salud

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLO = RAIZ / "datos-ejemplo"
FECHA = date(2026, 8, 14)


def _descargador_ejemplo(url: str):
    from urllib.parse import parse_qs, urlparse

    proveedor = parse_qs(urlparse(url).query).get("providers", [""])[0].lower()
    candidato = sorted(EJEMPLO.glob(f"{proveedor}_*.json"))[0]
    return json.loads(candidato.read_text(encoding="utf-8"))


def _huellas(raiz_datos: Path) -> dict[str, str]:
    huellas = {}
    for manifiesto in (raiz_datos / "bronze").rglob("_manifiesto.json"):
        contenido = json.loads(manifiesto.read_text(encoding="utf-8"))
        huellas[str(manifiesto.parent)] = contenido["huella_logica"]
    return huellas


def _conteo_filas(raiz_datos: Path) -> int:
    import polars as pl

    parquet = list((raiz_datos / "bronze").rglob("data.parquet"))
    if not parquet:
        return 0
    return pl.read_parquet(parquet).height


def d1_fuente_caida(raiz_datos: Path) -> dict:
    """D1: la fuente no responde (red caída / timeout / 5xx)."""
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    config = ConfigCarga(raiz_datos=raiz_datos)
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    huellas_antes = _huellas(raiz_datos)
    filas_antes = _conteo_filas(raiz_datos)

    def _fuente_muerta(url: str):
        raise FuenteNoDisponibleError("Simulacro D1: red caída.")

    inicio = time.monotonic()
    metricas = ejecutar_carga(politica, config, FECHA, descargador=_fuente_muerta)
    salud = leer_salud(raiz_datos)
    # Recuperación: la fuente vuelve; reejecutar devuelve a verde.
    inicio_rec = time.monotonic()
    metricas_ok = ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    tiempo_rec_s = round(time.monotonic() - inicio_rec, 2)
    tiempo_total_s = round(time.monotonic() - inicio, 2)

    comprobaciones = {
        "salud_degradado_durante_caida": salud["estado"] == "degradado",
        "todos_los_grupos_reportan_fallo": len(metricas.fallos) == 3,
        "bronze_intacto_durante_caida": _huellas(raiz_datos) == huellas_antes
        and _conteo_filas(raiz_datos) == filas_antes,
        "recupera_a_verde": leer_salud(raiz_datos)["estado"] == "ok" and metricas_ok.fallos == [],
        "sin_duplicados_tras_recuperar": _conteo_filas(raiz_datos) == filas_antes,
    }
    return {
        "escenario": "D1",
        "titulo": "Fuente caída",
        "tiempo_total_s": tiempo_total_s,
        "tiempo_recuperacion_s": tiempo_rec_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


def d2_respuesta_corrupta(raiz_datos: Path) -> dict:
    """D2: la fuente responde 200 pero omite una divisa (fallo silencioso)."""
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    config = ConfigCarga(raiz_datos=raiz_datos)
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    huellas_antes = _huellas(raiz_datos)
    filas_antes = _conteo_filas(raiz_datos)
    particiones_antes = set(huellas_antes)

    def _respuesta_manca(url: str):
        # 200 con una divisa menos: el contrato exige fallo ruidoso.
        payload = _descargador_ejemplo(url)
        return [fila for fila in payload if fila["quote"] != "USD"]

    inicio = time.monotonic()
    metricas = ejecutar_carga(politica, config, FECHA, descargador=_respuesta_manca)
    salud = leer_salud(raiz_datos)
    particiones_despues = set(_huellas(raiz_datos))
    inicio_rec = time.monotonic()
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    tiempo_rec_s = round(time.monotonic() - inicio_rec, 2)

    comprobaciones = {
        "grupo_ecb_reporta_fallo": "ECB" in metricas.fallos,
        "otros_grupos_no_afectados": "BAM" not in metricas.fallos and "CBE" not in metricas.fallos,
        "sin_particion_parcial": particiones_despues == particiones_antes
        and _huellas(raiz_datos) == huellas_antes,
        "salud_no_ok_con_dato_cojo": salud["estado"] != "ok",
        "recupera_9_filas": _conteo_filas(raiz_datos) == filas_antes == 9,
    }
    return {
        "escenario": "D2",
        "titulo": "Respuesta 200 con divisa ausente",
        "tiempo_total_s": round(time.monotonic() - inicio, 2),
        "tiempo_recuperacion_s": tiempo_rec_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


def _descargador_revision(url: str):
    """La fuente republica con una tasa ligeramente distinta (huella nueva)."""
    payload = _descargador_ejemplo(url)
    revision = []
    for fila in payload:
        copia = dict(fila)
        copia["rate"] = fila["rate"] + 0.0001
        copia["providers"] = [
            {**fila["providers"][0], "rate": fila["providers"][0]["rate"] + 0.0001}
        ]
        revision.append(copia)
    return revision


def d3_corte_escritura(raiz_datos: Path) -> dict:
    """D3: el proceso muere a mitad de la escritura de una partición."""
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    config = ConfigCarga(raiz_datos=raiz_datos)
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    bam_particion = (
        raiz_datos
        / "bronze"
        / "tipos_cambio"
        / "provider=BAM"
        / "fecha_efectiva=2026-08-13"
        / "data.parquet"
    )
    bytes_antes = bam_particion.read_bytes()
    original = loader.escribir_archivo_atomico
    llamadas = {"n": 0}

    def _muere_a_mitad(destino, escritor):
        llamadas["n"] += 1
        if llamadas["n"] == 1 and destino.name == "data.parquet":
            raise OSError("Simulacro D3: kill -9 durante la escritura.")
        return original(destino, escritor)

    inicio = time.monotonic()
    loader.escribir_archivo_atomico = _muere_a_mitad  # type: ignore[method-assign]
    try:
        metricas = ejecutar_carga(politica, config, FECHA, descargador=_descargador_revision)
    finally:
        loader.escribir_archivo_atomico = original  # type: ignore[method-assign]
    # La partición a medio escribir no debe verse a medias: el fichero
    # anterior sigue intacto y no quedan temporales.
    bytes_durante = bam_particion.read_bytes()
    temporales = list((raiz_datos / "bronze").rglob("*.tmp"))
    salud_rota = leer_salud(raiz_datos)
    inicio_rec = time.monotonic()
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    tiempo_rec_s = round(time.monotonic() - inicio_rec, 2)

    comprobaciones = {
        "fallo_registrado_en_metrica": len(metricas.fallos) >= 1,
        "particion_interrumpida_intacta": bytes_durante == bytes_antes,
        "sin_temporales_abandonados": temporales == [],
        "salud_degradado_tras_corte": salud_rota["estado"] == "degradado",
        "recupera_sin_intervencion_manual": leer_salud(raiz_datos)["estado"] == "ok"
        and _conteo_filas(raiz_datos) == 9,
    }
    return {
        "escenario": "D3",
        "titulo": "Proceso muerto a mitad de escritura",
        "tiempo_total_s": round(time.monotonic() - inicio, 2),
        "tiempo_recuperacion_s": tiempo_rec_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


ESCENARIOS = {"d1": d1_fuente_caida, "d2": d2_respuesta_corrupta, "d3": d3_corte_escritura}


def main(argv: list[str] | None = None) -> int:
    configurar_logs()
    parser = argparse.ArgumentParser(description="Ensaya incidentes de OP-01.")
    parser.add_argument("--solo", choices=sorted(ESCENARIOS), default=None)
    parser.add_argument("--todos", action="store_true")
    parser.add_argument("--raiz", default=None, help="Directorio de datos (defecto: temporal).")
    args = parser.parse_args(argv)

    seleccionados = [args.solo] if args.solo else sorted(ESCENARIOS) if args.todos else []
    if not seleccionados:
        parser.error("Indica --solo d1|d2|d3 o --todos.")

    resultados = []
    with tempfile.TemporaryDirectory(prefix="fx-drill-") as temporal:
        raiz_datos = Path(args.raiz) if args.raiz else Path(temporal) / "data"
        for clave in seleccionados:
            resultados.append(ESCENARIOS[clave](raiz_datos))
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    # Huella del informe para el runbook.
    digest = hashlib.sha256(
        json.dumps(resultados, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()[:12]
    print(f"digest={digest}", file=sys.stderr)
    return 0 if all(r["pasa"] for r in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
