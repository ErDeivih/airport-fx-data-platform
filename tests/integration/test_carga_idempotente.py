"""Idempotencia de OP-01: reejecutar la misma carga no duplica ni corrompe.

Usa la instantánea local de datos-ejemplo (sin red): el descargador sirve
los mismos payloads que la API devolvió el 2026-08-14.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import polars as pl

from fx.ingest.fx_policy import leer_politica
from fx.ingest.loader import ConfigCarga, ejecutar_carga, huella_logica

RAIZ = Path(__file__).resolve().parents[2]
EJEMPLO = RAIZ / "datos-ejemplo"


def descargador_ejemplo(url: str):
    proveedor = parse_qs(urlparse(url).query).get("providers", [""])[0].lower()
    candidato = sorted(EJEMPLO.glob(f"{proveedor}_*.json"))[0]
    return json.loads(candidato.read_text(encoding="utf-8"))


def _config(tmp_path) -> ConfigCarga:
    return ConfigCarga(raiz_datos=tmp_path / "data")


def test_reejecutar_deja_el_mismo_estado_logico(tmp_path):
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    fecha = date(2026, 8, 14)
    primera = ejecutar_carga(politica, _config(tmp_path), fecha, descargador=descargador_ejemplo)
    huellas_antes = {
        p.parent.name: json.loads((p.parent / "_manifiesto.json").read_text("utf-8"))[
            "huella_logica"
        ]
        for p in (tmp_path / "data" / "bronze" / "tipos_cambio").rglob("data.parquet")
    }
    filas_antes = {
        p.parent.name: pl.read_parquet(p).height
        for p in (tmp_path / "data" / "bronze" / "tipos_cambio").rglob("data.parquet")
    }
    assert primera.filas_totales == 9
    assert primera.fallos == []

    segunda = ejecutar_carga(politica, _config(tmp_path), fecha, descargador=descargador_ejemplo)
    huellas_despues = {
        p.parent.name: json.loads((p.parent / "_manifiesto.json").read_text("utf-8"))[
            "huella_logica"
        ]
        for p in (tmp_path / "data" / "bronze" / "tipos_cambio").rglob("data.parquet")
    }
    filas_despues = {
        p.parent.name: pl.read_parquet(p).height
        for p in (tmp_path / "data" / "bronze" / "tipos_cambio").rglob("data.parquet")
    }
    assert huellas_despues == huellas_antes
    assert filas_despues == filas_antes
    assert all(g.reutilizada for g in segunda.grupos)
    assert segunda.filas_totales == 9


def test_no_hay_duplicados_ni_filas_fantasma(tmp_path):
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    ejecutar_carga(
        politica,
        _config(tmp_path),
        date(2026, 8, 14),
        descargador=descargador_ejemplo,
    )
    ejecutar_carga(
        politica,
        _config(tmp_path),
        date(2026, 8, 14),
        descargador=descargador_ejemplo,
    )
    filas = pl.read_parquet(
        list((tmp_path / "data" / "bronze" / "tipos_cambio").rglob("data.parquet"))
    )
    assert filas.height == 9
    assert filas["quote"].n_unique() == 9


def _parquet_ecb(tmp_path) -> Path:
    return (
        tmp_path
        / "data"
        / "bronze"
        / "tipos_cambio"
        / "provider=ECB"
        / "fecha_efectiva=2026-08-14"
        / "data.parquet"
    )


def test_reejecutar_restaura_un_parquet_borrado(tmp_path):
    """La huella sola no basta: sin parquet en disco no hay reutilización."""
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    ejecutar_carga(politica, _config(tmp_path), date(2026, 8, 14), descargador=descargador_ejemplo)
    _parquet_ecb(tmp_path).unlink()

    segunda = ejecutar_carga(
        politica, _config(tmp_path), date(2026, 8, 14), descargador=descargador_ejemplo
    )

    assert segunda.fallos == []
    assert pl.read_parquet(_parquet_ecb(tmp_path)).height == 7


def test_reejecutar_restaura_un_parquet_truncado(tmp_path):
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    ejecutar_carga(politica, _config(tmp_path), date(2026, 8, 14), descargador=descargador_ejemplo)
    parquet = _parquet_ecb(tmp_path)
    parquet.write_bytes(parquet.read_bytes()[:20])

    segunda = ejecutar_carga(
        politica, _config(tmp_path), date(2026, 8, 14), descargador=descargador_ejemplo
    )

    assert segunda.fallos == []
    assert pl.read_parquet(parquet).height == 7


def test_la_huella_cambia_si_cambia_el_dato():
    filas_a = [
        {"quote": "GBP", "fecha_efectiva": "2026-08-14", "rate": "0.85"},
        {"quote": "USD", "fecha_efectiva": "2026-08-14", "rate": "1.15"},
    ]
    filas_b = [
        {"quote": "GBP", "fecha_efectiva": "2026-08-14", "rate": "0.86"},
        {"quote": "USD", "fecha_efectiva": "2026-08-14", "rate": "1.15"},
    ]
    assert huella_logica(filas_a) != huella_logica(filas_b)
    assert huella_logica(list(reversed(filas_a))) == huella_logica(filas_a)
