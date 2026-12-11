"""Los tres drills de incidentes pasan sin red (instantánea de ejemplo)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from ensayar_incidentes import (  # noqa: E402
    d1_fuente_caida,
    d2_respuesta_corrupta,
    d3_corte_escritura,
)


def test_d1_fuente_caida_recupera_sin_perdida(tmp_path):
    resultado = d1_fuente_caida(tmp_path / "d1")
    assert resultado["pasa"], resultado["comprobaciones"]


def test_d2_respuesta_corrupta_no_publica_parcial(tmp_path):
    resultado = d2_respuesta_corrupta(tmp_path / "d2")
    assert resultado["pasa"], resultado["comprobaciones"]


def test_d3_corte_escritura_conserva_anterior(tmp_path):
    resultado = d3_corte_escritura(tmp_path / "d3")
    assert resultado["pasa"], resultado["comprobaciones"]
