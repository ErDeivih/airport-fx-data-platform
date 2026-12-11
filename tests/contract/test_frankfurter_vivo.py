"""Prueba de contrato contra Frankfurter en vivo (con red).

Solo se ejecuta con FX_CONTRACT_VIVO=1 para que la batería normal siga
siendo hermética. En CI corre como trabajo separado `contrato`: si falla,
la causa está en la fuente, no en el código.
"""

from __future__ import annotations

import os
from datetime import date

import pytest

from fx.ingest import http_client
from fx.ingest.frankfurter_normalize import normalizar_respuesta_filtrada
from fx.ingest.fx_policy import leer_politica, validar_respuesta

REQUIERE_RED = pytest.mark.skipif(
    os.environ.get("FX_CONTRACT_VIVO") != "1",
    reason="Solo con red: exporta FX_CONTRACT_VIVO=1.",
)

RAIZ_CONFIG = os.path.join(os.path.dirname(__file__), "..", "..", "config")


@REQUIERE_RED
def test_cadena_viva_ecb_gbp():
    politica = leer_politica(os.path.join(RAIZ_CONFIG, "fx_sources.yml"))
    fecha = date(2026, 8, 14)
    url = http_client.construir_url(
        http_client.URL_POR_DEFECTO,
        fecha=fecha,
        base="EUR",
        divisas=["GBP"],
        proveedor="ECB",
    )
    payload = http_client.descargar_tasas(url, reintentos=3)
    rate_types = {
        fuente.proveedor: fuente.rate_type for fuente in politica.fuentes.values()
    }
    filas = normalizar_respuesta_filtrada(
        payload,
        fecha_solicitada=fecha,
        proveedor_esperado="ECB",
        rate_type_por_proveedor=rate_types,
        policy_version=politica.version,
    )
    validar_respuesta(
        filas,
        proveedor_esperado="ECB",
        divisas_pedidas=["GBP"],
        fecha_solicitada=fecha,
        politica=politica,
        uso="INFORMATIONAL_REFERENCE",
    )
    assert filas[0]["fecha_efectiva"] == "2026-08-14"
