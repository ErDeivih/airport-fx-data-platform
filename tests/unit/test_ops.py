"""Observabilidad: logs JSON, métricas y fichero de salud."""

from __future__ import annotations

import json
import logging

import pytest

from fx.ops import (
    FormateadorJson,
    MetricasEjecucion,
    MetricasGrupo,
    escribir_salud,
    leer_salud,
)


def test_los_logs_salen_en_json_con_la_particion():
    import io as _io

    bufer = _io.StringIO()
    logger = logging.getLogger("fx.test.json")
    logger.setLevel(logging.INFO)
    manejador = logging.StreamHandler(bufer)
    manejador.setFormatter(FormateadorJson())
    logger.addHandler(manejador)
    try:
        logger.info("carga.fin", extra={"particion": "provider=ECB", "filas": 7})
    finally:
        logger.removeHandler(manejador)
    evento = json.loads(bufer.getvalue().strip().splitlines()[-1])
    assert evento["mensaje"] == "carga.fin"
    assert evento["particion"] == "provider=ECB"
    assert evento["filas"] == 7
    assert evento["nivel"] == "info"
    assert "taskName" not in evento


def test_salud_ok_roundtrip(tmp_path):
    metricas = MetricasEjecucion(
        inicio="2026-08-14T00:00:00+00:00",
        fin="2026-08-14T00:00:01+00:00",
        fecha_solicitada="2026-08-14",
        grupos=[
            MetricasGrupo(
                proveedor="ECB",
                fecha_efectiva="2026-08-14",
                divisas=["GBP"],
                filas=1,
                duracion_s=0.1,
            )
        ],
    )
    destino = escribir_salud(tmp_path, estado="ok", metricas=metricas)
    assert destino == tmp_path / "estado" / "salud.json"
    salud = leer_salud(tmp_path)
    assert salud["estado"] == "ok"
    assert salud["metricas"]["filas_totales"] == 1
    assert salud["metricas"]["fallos"] == []


def test_salud_rechaza_estados_desconocidos(tmp_path):
    with pytest.raises(ValueError, match="inválido"):
        escribir_salud(tmp_path, estado="regular", metricas=MetricasEjecucion())


def test_salud_sin_registro_es_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        leer_salud(tmp_path)
