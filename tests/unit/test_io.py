"""Pruebas de publicación atómica y construcción segura de particiones."""

from __future__ import annotations

from datetime import date

import pytest

from fx.errores import EscrituraAtomicaError
from fx.io import escribir_archivo_atomico, ruta_particion_hive


def test_escribe_archivo_completo(tmp_path):
    destino = tmp_path / "provider=ECB" / "data.parquet"
    escribir_archivo_atomico(destino, lambda temporal: temporal.write_bytes(b"nuevo"))
    assert destino.read_bytes() == b"nuevo"
    assert not list(destino.parent.glob("*.tmp"))


def test_reemplaza_el_anterior_solo_al_final(tmp_path):
    destino = tmp_path / "data.parquet"
    destino.write_bytes(b"anterior")
    observado_durante_escritura = []

    def escribir(temporal):
        temporal.write_bytes(b"nuevo")
        observado_durante_escritura.append(destino.read_bytes())

    escribir_archivo_atomico(destino, escribir)
    assert observado_durante_escritura == [b"anterior"]
    assert destino.read_bytes() == b"nuevo"


def test_un_fallo_conserva_anterior_y_limpia_temporal(tmp_path):
    destino = tmp_path / "data.parquet"
    destino.write_bytes(b"anterior")

    def fallar(temporal):
        temporal.write_bytes(b"parcial")
        raise RuntimeError("corte simulado")

    with pytest.raises(EscrituraAtomicaError, match="corte simulado"):
        escribir_archivo_atomico(destino, fallar)
    assert destino.read_bytes() == b"anterior"
    assert not list(tmp_path.glob("*.tmp"))


def test_falla_si_el_escritor_no_crea_el_temporal(tmp_path):
    with pytest.raises(EscrituraAtomicaError, match="sin crear el temporal"):
        escribir_archivo_atomico(tmp_path / "data.parquet", lambda _temporal: None)


def test_temporal_esta_en_el_mismo_directorio(tmp_path):
    destino = tmp_path / "particion" / "data.parquet"
    padres = []

    def escribir(temporal):
        padres.append(temporal.parent)
        temporal.write_bytes(b"ok")

    escribir_archivo_atomico(destino, escribir)
    assert padres == [destino.parent]


def test_construye_particion_hive_en_orden(tmp_path):
    ruta = ruta_particion_hive(
        tmp_path,
        {"provider": "ECB", "fecha_efectiva": date(2026, 8, 14)},
    )
    assert ruta == tmp_path / "provider=ECB" / "fecha_efectiva=2026-08-14"


@pytest.mark.parametrize(
    ("clave", "valor"),
    [("Provider", "ECB"), ("provider", "../fuera"), ("provider", "A/B")],
)
def test_rechaza_particiones_inseguras(tmp_path, clave, valor):
    with pytest.raises(ValueError):
        ruta_particion_hive(tmp_path, {clave: valor})
