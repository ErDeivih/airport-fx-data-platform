"""Contrato del snapshot de proveedores utilizado por OP-01.

El catálogo remoto cambia con el tiempo. La ingesta no debe adoptar esos cambios
automáticamente: compara el snapshot revisado con la política versionada y falla
si un proveedor desaparece, cambia de nombre/tipo o deja de cubrir una divisa.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from fx.errores import ConfiguracionInvalidaError
from fx.ingest.fx_policy import PoliticaFx

_URL_CATALOGO = "https://api.frankfurter.dev/v2/providers"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CLAVES_RAIZ = {
    "schema_version",
    "source_url",
    "retrieved_at",
    "source_sha256",
    "scope",
    "providers",
}
_CLAVES_PROVEEDOR = {
    "key",
    "name",
    "country_code",
    "rate_type",
    "pivot_currency",
    "data_url",
    "terms_url",
    "start_date",
    "end_date",
    "publish_cadence",
    "currencies",
}


def leer_y_validar_catalogo(ruta: str | Path, politica: PoliticaFx) -> dict[str, str]:
    """Carga el snapshot y devuelve ``provider_key -> rate_type`` ya contrastado."""
    ruta = Path(ruta)
    try:
        catalogo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfiguracionInvalidaError(f"No se pudo leer {ruta}: {exc}") from exc
    return validar_catalogo(catalogo, politica)


def validar_catalogo(catalogo: Any, politica: PoliticaFx) -> dict[str, str]:
    """Valida forma, trazabilidad y coherencia del catálogo con ``fx_sources.yml``."""
    if not isinstance(catalogo, Mapping):
        raise ConfiguracionInvalidaError("El catálogo de proveedores debe ser un objeto JSON.")
    _claves_exactas(catalogo, _CLAVES_RAIZ, "catálogo")
    if catalogo.get("schema_version") != 1:
        raise ConfiguracionInvalidaError("schema_version del catálogo debe ser 1.")
    if catalogo.get("source_url") != _URL_CATALOGO:
        raise ConfiguracionInvalidaError(f"source_url debe ser {_URL_CATALOGO}.")
    _instante_utc(catalogo.get("retrieved_at"))
    sha = catalogo.get("source_sha256")
    if not isinstance(sha, str) or not _SHA256.fullmatch(sha):
        raise ConfiguracionInvalidaError("source_sha256 debe ser un SHA-256 hexadecimal.")
    if catalogo.get("scope") != "providers_approved_or_under_review":
        raise ConfiguracionInvalidaError("scope del catálogo no es el esperado.")

    elementos = catalogo.get("providers")
    if isinstance(elementos, (str, bytes)) or not isinstance(elementos, Sequence):
        raise ConfiguracionInvalidaError("providers debe ser una lista.")
    proveedores: dict[str, Mapping[str, Any]] = {}
    for posicion, proveedor in enumerate(elementos):
        if not isinstance(proveedor, Mapping):
            raise ConfiguracionInvalidaError(f"providers[{posicion}] debe ser un objeto.")
        _claves_exactas(proveedor, _CLAVES_PROVEEDOR, f"providers[{posicion}]")
        clave = _texto(proveedor.get("key"), f"providers[{posicion}].key").upper()
        if clave in proveedores:
            raise ConfiguracionInvalidaError(f"Proveedor duplicado en snapshot: {clave}.")
        _texto(proveedor.get("name"), f"{clave}.name")
        _texto(proveedor.get("rate_type"), f"{clave}.rate_type")
        _texto(proveedor.get("pivot_currency"), f"{clave}.pivot_currency")
        _fecha(proveedor.get("start_date"), f"{clave}.start_date")
        _fecha(proveedor.get("end_date"), f"{clave}.end_date")
        _divisas(proveedor.get("currencies"), clave)
        proveedores[clave] = proveedor

    requeridos: dict[str, set[str]] = {}
    for fuente in politica.fuentes.values():
        requeridos.setdefault(fuente.proveedor, set()).add(fuente.divisa)
    faltan = sorted(set(requeridos) - set(proveedores))
    if faltan:
        raise ConfiguracionInvalidaError(f"Proveedores aprobados ausentes del snapshot: {faltan}.")

    rate_types: dict[str, str] = {}
    for clave, divisas in requeridos.items():
        proveedor = proveedores[clave]
        nombres_esperados = {
            fuente.proveedor_nombre
            for fuente in politica.fuentes.values()
            if fuente.proveedor == clave
        }
        nombre = str(proveedor["name"])
        if nombres_esperados != {nombre}:
            raise ConfiguracionInvalidaError(
                f"{clave}: nombre remoto {nombre!r} no coincide con {sorted(nombres_esperados)}."
            )
        tipos_esperados = {
            fuente.rate_type for fuente in politica.fuentes.values() if fuente.proveedor == clave
        }
        rate_type = str(proveedor["rate_type"])
        if tipos_esperados != {rate_type}:
            raise ConfiguracionInvalidaError(
                f"{clave}: rate_type remoto {rate_type!r} no coincide con "
                f"{sorted(tipos_esperados)}."
            )
        cobertura = set(_divisas(proveedor["currencies"], clave))
        sin_cobertura = sorted(divisas - cobertura)
        if sin_cobertura:
            raise ConfiguracionInvalidaError(
                f"{clave}: el snapshot no declara cobertura para {sin_cobertura}."
            )
        rate_types[clave] = rate_type
    return rate_types


def _claves_exactas(objeto: Mapping[str, Any], esperadas: set[str], contexto: str) -> None:
    reales = {str(clave) for clave in objeto}
    faltan = sorted(esperadas - reales)
    sobran = sorted(reales - esperadas)
    if faltan or sobran:
        raise ConfiguracionInvalidaError(
            f"{contexto}: contrato de claves distinto; faltan={faltan}, sobran={sobran}."
        )


def _texto(valor: Any, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ConfiguracionInvalidaError(f"{campo} debe ser texto no vacío.")
    return valor.strip()


def _fecha(valor: Any, campo: str) -> None:
    try:
        datetime.strptime(str(valor), "%Y-%m-%d")
    except ValueError as exc:
        raise ConfiguracionInvalidaError(f"{campo} debe tener formato YYYY-MM-DD.") from exc


def _instante_utc(valor: Any) -> None:
    texto = _texto(valor, "retrieved_at")
    try:
        instante = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ConfiguracionInvalidaError("retrieved_at debe ser ISO-8601.") from exc
    desplazamiento = instante.utcoffset()
    if instante.tzinfo is None or desplazamiento is None or desplazamiento.total_seconds():
        raise ConfiguracionInvalidaError("retrieved_at debe usar zona horaria UTC.")


def _divisas(valor: Any, proveedor: str) -> list[str]:
    if isinstance(valor, (str, bytes)) or not isinstance(valor, Sequence):
        raise ConfiguracionInvalidaError(f"{proveedor}.currencies debe ser una lista.")
    divisas = [str(item) for item in valor]
    if not divisas or len(divisas) != len(set(divisas)):
        raise ConfiguracionInvalidaError(f"{proveedor}.currencies debe ser no vacía y única.")
    if any(len(item) != 3 or not item.isalpha() or item != item.upper() for item in divisas):
        raise ConfiguracionInvalidaError(f"{proveedor}.currencies contiene códigos inválidos.")
    return divisas
