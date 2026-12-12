"""Cliente HTTP: reintentos, errores técnicos y contrato de petición."""

from __future__ import annotations

import json
import urllib.error
from datetime import date

import pytest

from fx.errores import FuenteNoDisponibleError
from fx.ingest import http_client


def test_la_url_exige_expand_providers():
    url = http_client.construir_url(
        "https://api.frankfurter.dev/v2/rates",
        fecha=date(2026, 8, 14),
        base="EUR",
        divisas=["USD", "GBP"],
        proveedor="ECB",
    )
    assert "expand=providers" in url
    assert "providers=ECB" in url
    assert "quotes=GBP%2CUSD" in url or "quotes=GBP,USD" in url


class _Respuesta:
    def __init__(self, estado: int, cuerpo: bytes):
        self.status = estado
        self._cuerpo = cuerpo

    def read(self) -> bytes:
        return self._cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _parche_urlopen(monkeypatch, efectos):
    llamadas = {"n": 0}

    def _falsa(peticion, timeout=None):
        llamadas["n"] += 1
        efecto = efectos[min(llamadas["n"] - 1, len(efectos) - 1)]
        if isinstance(efecto, Exception):
            raise efecto
        return efecto

    monkeypatch.setattr(http_client.urllib.request, "urlopen", _falsa)
    monkeypatch.setattr(http_client.time, "sleep", lambda s: None)
    return llamadas


def test_reintenta_y_recupera(monkeypatch):
    cuerpo = json.dumps([{"date": "2026-08-14"}]).encode()
    llamadas = _parche_urlopen(
        monkeypatch,
        [
            urllib.error.URLError("caída 1"),
            urllib.error.URLError("caída 2"),
            _Respuesta(200, cuerpo),
        ],
    )
    assert http_client.descargar_tasas("https://x", reintentos=3) == [{"date": "2026-08-14"}]
    assert llamadas["n"] == 3


def test_agota_reintentos_y_falla_como_error_tecnico(monkeypatch):
    _parche_urlopen(monkeypatch, [urllib.error.URLError("siempre cae")])
    with pytest.raises(FuenteNoDisponibleError, match="tras 2 intentos"):
        http_client.descargar_tasas("https://x", reintentos=2)


def test_http_no_2xx_es_error_tecnico_no_de_esquema(monkeypatch):
    _parche_urlopen(monkeypatch, [_Respuesta(503, b"fuera de servicio")])
    with pytest.raises(FuenteNoDisponibleError, match="HTTP 503"):
        http_client.descargar_tasas("https://x", reintentos=1)


def test_un_503_real_se_reintenta_como_fallo_tecnico(monkeypatch):
    # urllib no devuelve el 503: lo eleva como HTTPError, que es URLError,
    # así que el cliente lo reintenta igual que una red caída (medido en D1).
    import io as _io

    error_503 = urllib.error.HTTPError(
        "https://x", 503, "fuera de servicio", {}, _io.BytesIO(b"fuera")
    )
    cuerpo = json.dumps([{"date": "2026-08-14"}]).encode()
    llamadas = _parche_urlopen(monkeypatch, [error_503, error_503, _Respuesta(200, cuerpo)])
    assert http_client.descargar_tasas("https://x", reintentos=3) == [{"date": "2026-08-14"}]
    assert llamadas["n"] == 3


def test_respuesta_no_json_es_error_tecnico(monkeypatch):
    _parche_urlopen(monkeypatch, [_Respuesta(200, b"<html>no soy json")])
    with pytest.raises(FuenteNoDisponibleError, match="no JSON"):
        http_client.descargar_tasas("https://x", reintentos=1)


def test_error_tecnico_no_es_error_de_esquema():
    # La distinción importa: lo técnico se reintenta, lo de esquema no.
    assert issubclass(FuenteNoDisponibleError, ConnectionError)
    assert not issubclass(FuenteNoDisponibleError, ValueError)
