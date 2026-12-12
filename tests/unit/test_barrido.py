"""Barrido de temporales huérfanos: lo que un kill -9 deja, la carga lo limpia."""

from __future__ import annotations

from fx.io import barrer_temporales_huerfanos


def test_barre_huerfanos_anidados_y_devuelve_la_lista(tmp_path):
    huerfano1 = tmp_path / "bronze" / ".data.parquet.aaa.tmp"
    huerfano2 = tmp_path / "bronze" / "tipos_cambio" / ".crudo.json.bbb.tmp"
    huerfano1.parent.mkdir(parents=True)
    huerfano2.parent.mkdir(parents=True)
    huerfano1.write_bytes(b"a medias")
    huerfano2.write_bytes(b"a medias")

    eliminados = barrer_temporales_huerfanos(tmp_path)

    assert sorted(eliminados) == sorted([huerfano1, huerfano2])
    assert not huerfano1.exists() and not huerfano2.exists()


def test_no_toca_datos_reales_ni_temporales_sin_punto(tmp_path):
    real = tmp_path / "data.parquet"
    real.write_bytes(b"PAR1datosPAR1")
    raro = tmp_path / "data.parquet.tmp"  # sin punto inicial: no es nuestro temporal
    raro.write_bytes(b"raro")

    assert barrer_temporales_huerfanos(tmp_path) == []
    assert real.read_bytes() == b"PAR1datosPAR1"
    assert raro.exists()


def test_sin_directorio_no_falla(tmp_path):
    assert barrer_temporales_huerfanos(tmp_path / "no-existe") == []
