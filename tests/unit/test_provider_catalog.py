"""El snapshot remoto nunca modifica la política por sí solo."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from fx.errores import ConfiguracionInvalidaError
from fx.ingest.fx_policy import leer_politica
from fx.ingest.provider_catalog import leer_y_validar_catalogo, validar_catalogo

RAIZ = Path(__file__).parents[2]
RUTA_POLITICA = RAIZ / "config" / "fx_sources.yml"
RUTA_CATALOGO = RAIZ / "config" / "frankfurter_providers.json"


@pytest.fixture
def politica():
    return leer_politica(RUTA_POLITICA)


@pytest.fixture
def catalogo():
    return json.loads(RUTA_CATALOGO.read_text(encoding="utf-8"))


def test_snapshot_versionado_coincide_con_la_politica(politica):
    assert leer_y_validar_catalogo(RUTA_CATALOGO, politica) == {
        "BAM": "transfer rate",
        "ECB": "reference rate",
    }


def test_falla_si_desaparece_un_proveedor_aprobado(politica, catalogo):
    roto = deepcopy(catalogo)
    roto["providers"] = [item for item in roto["providers"] if item["key"] != "BAM"]
    with pytest.raises(ConfiguracionInvalidaError, match="ausentes.*BAM"):
        validar_catalogo(roto, politica)


def test_falla_si_cambia_el_rate_type(politica, catalogo):
    roto = deepcopy(catalogo)
    next(item for item in roto["providers"] if item["key"] == "ECB")["rate_type"] = "counter rate"
    with pytest.raises(ConfiguracionInvalidaError, match="rate_type remoto"):
        validar_catalogo(roto, politica)


def test_falla_si_el_proveedor_deja_de_declarar_una_divisa(politica, catalogo):
    roto = deepcopy(catalogo)
    ecb = next(item for item in roto["providers"] if item["key"] == "ECB")
    ecb["currencies"].remove("GBP")
    with pytest.raises(ConfiguracionInvalidaError, match="GBP"):
        validar_catalogo(roto, politica)


def test_falla_si_el_snapshot_pierde_trazabilidad(politica, catalogo):
    roto = deepcopy(catalogo)
    roto["source_sha256"] = "sin-hash"
    with pytest.raises(ConfiguracionInvalidaError, match="SHA-256"):
        validar_catalogo(roto, politica)


def test_falla_si_aparece_una_clave_que_el_codigo_no_lee(politica, catalogo):
    roto = deepcopy(catalogo)
    roto["providers"][0]["campo_nuevo"] = "parece útil"
    with pytest.raises(ConfiguracionInvalidaError, match="sobran=.*campo_nuevo"):
        validar_catalogo(roto, politica)
