"""Contrato sin red para la respuesta cruda de Frankfurter v2."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from fx.errores import EsquemaInvalidoError
from fx.ingest.frankfurter_normalize import (
    normalizar_respuesta_filtrada,
    recortar_filas_al_rango,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "frankfurter"
RATE_TYPES = {"ECB": "reference rate", "BAM": "transfer rate"}


def cargar(nombre: str):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


def normalizar(nombre: str, *, fecha: date, proveedor: str):
    return normalizar_respuesta_filtrada(
        cargar(nombre),
        fecha_solicitada=fecha,
        proveedor_esperado=proveedor,
        rate_type_por_proveedor=RATE_TYPES,
        policy_version=1,
    )


def test_domingo_ecb_conserva_fecha_solicitada_y_fecha_efectiva():
    [fila] = normalizar("ecb_domingo_expandido.json", fecha=date(2026, 8, 16), proveedor="ECB")
    assert fila["fecha_solicitada"] == "2026-08-16"
    assert fila["fecha_efectiva"] == "2026-08-14"
    assert fila["fecha_proveedor"] == "2026-08-14"
    assert fila["antiguedad_dias_naturales"] == 2
    assert fila["provider_key"] == "ECB"


def test_falla_sin_expand_providers_en_vez_de_inferir_ecb():
    with pytest.raises(EsquemaInvalidoError, match="expand=providers"):
        normalizar("ecb_sin_expandir.json", fecha=date(2026, 8, 14), proveedor="ECB")


def test_falla_ante_blended_del_domingo_aunque_el_numero_sea_plausible():
    with pytest.raises(EsquemaInvalidoError, match="exactamente un proveedor"):
        normalizar("blended_domingo_expandido.json", fecha=date(2026, 8, 16), proveedor="ECB")


def test_bam_no_se_archiva_como_si_fuera_del_dia_solicitado():
    [fila] = normalizar(
        "bam_fecha_anterior_expandido.json", fecha=date(2026, 8, 14), proveedor="BAM"
    )
    assert fila["fecha_solicitada"] == "2026-08-14"
    assert fila["fecha_efectiva"] == "2026-08-13"
    assert fila["rate"] == "10.7272"


def test_falla_si_fecha_superior_y_fecha_atribuida_no_coinciden():
    payload = cargar("ecb_domingo_expandido.json")
    payload[0]["providers"][0]["date"] = "2026-08-13"
    with pytest.raises(EsquemaInvalidoError, match="no coincide"):
        normalizar_respuesta_filtrada(
            payload,
            fecha_solicitada=date(2026, 8, 16),
            proveedor_esperado="ECB",
            rate_type_por_proveedor=RATE_TYPES,
            policy_version=1,
        )


def test_falla_si_el_catalogo_no_aporta_rate_type():
    with pytest.raises(EsquemaInvalidoError, match="falta rate_type"):
        normalizar_respuesta_filtrada(
            cargar("ecb_domingo_expandido.json"),
            fecha_solicitada=date(2026, 8, 16),
            proveedor_esperado="ECB",
            rate_type_por_proveedor={},
            policy_version=1,
        )


def test_backfill_retira_la_observacion_de_contexto_anterior():
    filas = [
        {"fecha_efectiva": "2018-12-31", "quote": "GBP"},
        {"fecha_efectiva": "2019-01-02", "quote": "GBP"},
    ]
    assert recortar_filas_al_rango(filas, desde=date(2019, 1, 1), hasta=date(2019, 1, 10)) == [
        {"fecha_efectiva": "2019-01-02", "quote": "GBP"}
    ]


def test_backfill_rechaza_una_fila_posterior_al_rango():
    with pytest.raises(EsquemaInvalidoError, match="posterior al final"):
        recortar_filas_al_rango(
            [{"fecha_efectiva": "2019-01-11"}],
            desde=date(2019, 1, 1),
            hasta=date(2019, 1, 10),
        )


def test_backfill_rechaza_varias_fechas_de_contexto():
    with pytest.raises(EsquemaInvalidoError, match="varias fechas"):
        recortar_filas_al_rango(
            [
                {"fecha_efectiva": "2018-12-30"},
                {"fecha_efectiva": "2018-12-31"},
                {"fecha_efectiva": "2019-01-02"},
            ],
            desde=date(2019, 1, 1),
            hasta=date(2019, 1, 10),
        )
