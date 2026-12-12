"""Salud que avisa: carga sin terminar, fallo total y carga antigua.

Cubre lo que el revisor pidió: el marcador ``carga_en_curso.json`` deja
constancia roja cuando la última carga no terminó, el estado ``error``
sale cuando fallan todos los grupos y ``fx salud --max-antiguedad-h``
falla cuando la última carga es demasiado antigua.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fx.cli import comando_salud
from fx.ingest.fx_policy import leer_politica
from fx.ingest.loader import ConfigCarga, ejecutar_carga
from fx.ops import escribir_salud, leer_salud

RAIZ = Path(__file__).resolve().parents[2]
EJEMPLO = RAIZ / "datos-ejemplo"

FECHA = "2026-08-14"


def _descargador_ejemplo(url: str):
    from urllib.parse import parse_qs, urlparse

    proveedor = parse_qs(urlparse(url).query).get("providers", [""])[0].lower()
    candidato = sorted(EJEMPLO.glob(f"{proveedor}_*.json"))[0]
    return json.loads(candidato.read_text(encoding="utf-8"))


def _politica():
    return leer_politica(RAIZ / "config" / "fx_sources.yml")


def _salud_ns(raiz_datos, max_antiguedad_h=None):
    return argparse.Namespace(raiz_datos=str(raiz_datos), max_antiguedad_h=max_antiguedad_h)


def test_la_carga_retira_el_marcador_al_terminar(tmp_path):
    from datetime import date

    ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=tmp_path / "data"),
        date.fromisoformat(FECHA),
        descargador=_descargador_ejemplo,
    )
    assert not (tmp_path / "data" / "estado" / "carga_en_curso.json").exists()


def test_un_marcador_anterior_no_bloquea_la_carga(tmp_path):
    from datetime import date

    raiz = tmp_path / "data"
    (raiz / "estado").mkdir(parents=True)
    (raiz / "estado" / "carga_en_curso.json").write_text(
        '{"pid": 999999, "nota": "proceso muerto"}', encoding="utf-8"
    )
    metricas = ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=raiz),
        date.fromisoformat(FECHA),
        descargador=_descargador_ejemplo,
    )
    assert metricas.fallos == []
    assert not (raiz / "estado" / "carga_en_curso.json").exists()
    assert leer_salud(raiz)["estado"] == "ok"


def test_fallo_total_es_error_no_degradado(tmp_path):
    from datetime import date

    def _todo_caido(url: str):
        from fx.errores import FuenteNoDisponibleError

        raise FuenteNoDisponibleError("todo caído")

    ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=tmp_path / "data"),
        date.fromisoformat(FECHA),
        descargador=_todo_caido,
    )
    assert leer_salud(tmp_path / "data")["estado"] == "error"


def test_fallo_parcial_sigue_siendo_degradado(tmp_path):
    from datetime import date

    def _ecb_caido(url: str):
        from urllib.parse import parse_qs, urlparse

        from fx.errores import FuenteNoDisponibleError

        if parse_qs(urlparse(url).query).get("providers", [""])[0].lower() == "ecb":
            raise FuenteNoDisponibleError("ECB caído")
        return _descargador_ejemplo(url)

    ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=tmp_path / "data"),
        date.fromisoformat(FECHA),
        descargador=_ecb_caido,
    )
    salud = leer_salud(tmp_path / "data")
    assert salud["estado"] == "degradado"
    assert salud["metricas"]["fallos"] == ["ECB"]


def test_salud_falla_si_hay_marcador_sin_terminar(tmp_path):
    from datetime import date

    raiz = tmp_path / "data"
    ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=raiz),
        date.fromisoformat(FECHA),
        descargador=_descargador_ejemplo,
    )
    (raiz / "estado" / "carga_en_curso.json").write_text('{"pid": 1}', encoding="utf-8")
    assert comando_salud(_salud_ns(raiz)) == 1


def test_salud_falla_si_la_carga_es_demasiado_antigua(tmp_path):
    from datetime import date

    raiz = tmp_path / "data"
    ejecutar_carga(
        _politica(),
        ConfigCarga(raiz_datos=raiz),
        date.fromisoformat(FECHA),
        descargador=_descargador_ejemplo,
    )
    destino = raiz / "estado" / "salud.json"
    contenido = json.loads(destino.read_text(encoding="utf-8"))
    contenido["actualizado_el"] = (datetime.now(UTC) - timedelta(hours=30)).isoformat(
        timespec="seconds"
    )
    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")

    assert comando_salud(_salud_ns(raiz)) == 0  # sin límite, el ok vale
    assert comando_salud(_salud_ns(raiz, max_antiguedad_h=26)) == 1  # con límite, grita
    assert comando_salud(_salud_ns(raiz, max_antiguedad_h=48)) == 0


def test_escribir_salud_rechaza_estado_marcador(tmp_path):
    import pytest

    from fx.ops import MetricasEjecucion

    with pytest.raises(ValueError, match="inválido"):
        escribir_salud(tmp_path, estado="en_curso", metricas=MetricasEjecucion())
