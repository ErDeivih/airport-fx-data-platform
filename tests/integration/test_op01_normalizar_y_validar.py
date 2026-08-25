"""Integración de OP-01: respuesta cruda → normalizador → política.

Los módulos tienen pruebas unitarias propias, pero este archivo fija el contrato
que comparten. Un cambio de nombre o metadato en la salida del normalizador debe
romper aquí antes de llegar al futuro cliente HTTP o a bronze.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from fx.errores import EsquemaInvalidoError
from fx.ingest.frankfurter_normalize import normalizar_respuesta_filtrada
from fx.ingest.fx_policy import PoliticaFx, leer_politica, validar_respuesta

RAIZ = Path(__file__).resolve().parents[2]
FIXTURES = RAIZ / "tests" / "fixtures" / "frankfurter"


def _fixture(nombre: str):
    return json.loads((FIXTURES / f"{nombre}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def politica() -> PoliticaFx:
    return leer_politica(RAIZ / "config" / "fx_sources.yml")


def _rate_types_por_proveedor(politica: PoliticaFx) -> dict[str, str]:
    """Deriva el catálogo mínimo y rechaza significados dobles por proveedor."""
    resultado: dict[str, str] = {}
    for fuente in politica.fuentes.values():
        anterior = resultado.setdefault(fuente.proveedor, fuente.rate_type)
        if anterior != fuente.rate_type:
            raise AssertionError(
                f"{fuente.proveedor} tiene rate_type incompatibles: {anterior!r} y "
                f"{fuente.rate_type!r}."
            )
    return resultado


def _cadena(
    nombre_fixture: str,
    *,
    fecha_solicitada: date,
    proveedor: str,
    divisas: list[str],
    politica: PoliticaFx,
    uso: str = "INFORMATIONAL_REFERENCE",
):
    filas = normalizar_respuesta_filtrada(
        _fixture(nombre_fixture),
        fecha_solicitada=fecha_solicitada,
        proveedor_esperado=proveedor,
        rate_type_por_proveedor=_rate_types_por_proveedor(politica),
        policy_version=politica.version,
    )
    validar_respuesta(
        filas,
        proveedor_esperado=proveedor,
        divisas_pedidas=divisas,
        fecha_solicitada=fecha_solicitada,
        politica=politica,
        uso=uso,
    )
    return filas


def test_salida_del_normalizador_aceptada_por_la_politica(politica):
    [fila] = _cadena(
        "ecb_domingo_expandido",
        fecha_solicitada=date(2026, 8, 16),
        proveedor="ECB",
        divisas=["GBP"],
        politica=politica,
    )
    assert fila["fecha_solicitada"] == "2026-08-16"
    assert fila["fecha_efectiva"] == "2026-08-14"
    assert fila["antiguedad_dias_naturales"] == 2
    assert fila["provider_key"] == "ECB"
    assert fila["es_blended"] is False


def test_blended_del_domingo_no_llega_a_la_politica(politica):
    with pytest.raises(EsquemaInvalidoError, match="exactamente un proveedor"):
        _cadena(
            "blended_domingo_expandido",
            fecha_solicitada=date(2026, 8, 16),
            proveedor="ECB",
            divisas=["GBP"],
            politica=politica,
        )


def test_sin_expand_providers_la_cadena_se_detiene(politica):
    with pytest.raises(EsquemaInvalidoError, match="expand=providers"):
        _cadena(
            "ecb_sin_expandir",
            fecha_solicitada=date(2026, 8, 14),
            proveedor="ECB",
            divisas=["GBP"],
            politica=politica,
        )


def test_mad_conserva_desfase_y_significado(politica):
    [fila] = _cadena(
        "bam_fecha_anterior_expandido",
        fecha_solicitada=date(2026, 8, 14),
        proveedor="BAM",
        divisas=["MAD"],
        politica=politica,
    )
    assert fila["fecha_efectiva"] == "2026-08-13"
    assert fila["antiguedad_dias_naturales"] == 1
    assert fila["provider_rate_type"] == "transfer rate"
