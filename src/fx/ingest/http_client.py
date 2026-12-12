"""Cliente HTTP mínimo para Frankfurter v2 (OP-01).

Solo descarga el payload crudo con timeout y reintentos; no interpreta el
contenido. La interpretación vive en ``frankfurter_normalize`` y la semántica
en ``fx_policy``, así que un cambio de la API se detecta en esas capas con
un error de esquema, nunca con un número silenciosamente distinto.

Se usa la librería estándar a propósito: la descarga no necesita nada más y
así la imagen Docker y el entorno bloqueado no crecen.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from typing import Any

from fx.errores import FuenteNoDisponibleError

LOG = logging.getLogger(__name__)

URL_POR_DEFECTO = "https://api.frankfurter.dev/v2/rates"
TIMEOUT_S_POR_DEFECTO = 30
REINTENTOS_POR_DEFECTO = 3


def construir_url(
    base_url: str,
    *,
    fecha: date,
    base: str,
    divisas: list[str],
    proveedor: str,
) -> str:
    """Construye la petición de un grupo divisa → proveedor único.

    La petición incluye siempre ``expand=providers``: sin atribución
    expandida el normalizador rechaza la respuesta.
    """
    parametros = {
        "date": fecha.isoformat(),
        "base": base.upper(),
        "quotes": ",".join(sorted(d.upper() for d in divisas)),
        "providers": proveedor.upper(),
        "expand": "providers",
    }
    return f"{base_url.rstrip('/')}?{urllib.parse.urlencode(parametros)}"


def descargar_tasas(
    url: str,
    *,
    timeout_s: float = TIMEOUT_S_POR_DEFECTO,
    reintentos: int = REINTENTOS_POR_DEFECTO,
    pausa_s: float = 1.0,
) -> Any:
    """Descarga el JSON de ``url`` con reintento y backoff exponencial.

    Todo fallo de transporte o HTTP (red caída, timeout, 503, ...) se
    reintenta: urllib eleva los estados no-2xx como ``HTTPError``, que es
    subclase de ``URLError``. Un 200 con contenido inesperado NO falla
    aquí: lo detectan el normalizador y la política como error de
    esquema, y eso sí sale sin reintentar.
    """
    ultimo_error: Exception | None = None
    for intento in range(1, reintentos + 1):
        try:
            peticion = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(peticion, timeout=timeout_s) as respuesta:
                estado = respuesta.status
                cuerpo = respuesta.read()
            if not 200 <= estado < 300:
                raise FuenteNoDisponibleError(f"HTTP {estado} en {url}.")
            try:
                return json.loads(cuerpo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise FuenteNoDisponibleError(f"Respuesta no JSON en {url}: {exc}.") from exc
        except FuenteNoDisponibleError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            ultimo_error = exc
            LOG.warning(
                "descarga.intento_fallido",
                extra={"url": url, "intento": intento, "error": str(exc)},
            )
            if intento < reintentos:
                time.sleep(pausa_s * (2 ** (intento - 1)))
    raise FuenteNoDisponibleError(
        f"Sin respuesta tras {reintentos} intentos en {url}: {ultimo_error}."
    ) from ultimo_error
