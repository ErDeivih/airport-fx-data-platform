"""Normalización estricta del JSON de Frankfurter v2 para OP-01.

Este módulo no hace red ni escribe ficheros. Convierte una respuesta cruda en
filas con semántica explícita y falla si la API no permite demostrar su
procedencia. Mantener esta función pura permite fijar el contrato con fixtures
antes de implementar el cliente HTTP.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from fx.errores import EsquemaInvalidoError


def normalizar_respuesta_filtrada(
    payload: Any,
    *,
    fecha_solicitada: date,
    proveedor_esperado: str,
    rate_type_por_proveedor: Mapping[str, str],
    policy_version: int,
) -> list[dict[str, Any]]:
    """Normaliza una respuesta solicitada con proveedor y atribución expandidos.

    Contrato de la petición que produjo ``payload``::

        providers=<proveedor_esperado>&expand=providers

    La API no incluye procedencia cuando falta ``expand=providers``. Tampoco se
    acepta una respuesta blended: cada fila debe atribuirse a exactamente un
    proveedor y las fechas/tasas superior e interna deben coincidir.
    """
    if isinstance(payload, (str, bytes)) or not isinstance(payload, Sequence):
        raise EsquemaInvalidoError("Frankfurter debe devolver un array JSON.")
    if (
        not isinstance(policy_version, int)
        or isinstance(policy_version, bool)
        or policy_version < 1
    ):
        raise EsquemaInvalidoError("policy_version debe ser un entero positivo.")

    proveedor_esperado = proveedor_esperado.upper()
    rate_type = rate_type_por_proveedor.get(proveedor_esperado)
    if not isinstance(rate_type, str) or not rate_type.strip():
        raise EsquemaInvalidoError(
            f"{proveedor_esperado}: falta rate_type en el catálogo verificado."
        )

    filas: list[dict[str, Any]] = []
    for posicion, elemento in enumerate(payload):
        if not isinstance(elemento, Mapping):
            raise EsquemaInvalidoError(f"Fila {posicion}: debe ser un objeto JSON.")

        quote = _texto(elemento, "quote", posicion).upper()
        base = _texto(elemento, "base", posicion).upper()
        fecha_efectiva = _fecha(elemento.get("date"), f"Fila {posicion}.date")
        tasa = _decimal_positivo(elemento.get("rate"), f"Fila {posicion}.rate")

        proveedores = elemento.get("providers")
        if isinstance(proveedores, (str, bytes)) or not isinstance(proveedores, Sequence):
            raise EsquemaInvalidoError(
                f"{quote}: falta providers; la petición debe incluir expand=providers."
            )
        if len(proveedores) != 1:
            raise EsquemaInvalidoError(
                f"{quote}: se esperaba exactamente un proveedor y llegaron {len(proveedores)}."
            )
        atribucion = proveedores[0]
        if not isinstance(atribucion, Mapping):
            raise EsquemaInvalidoError(f"{quote}: providers[0] debe ser un objeto.")

        provider_key = _texto(atribucion, "key", posicion).upper()
        if provider_key != proveedor_esperado:
            raise EsquemaInvalidoError(
                f"{quote}: se esperaba {proveedor_esperado} y llegó {provider_key}."
            )
        fecha_proveedor = _fecha(atribucion.get("date"), f"{quote}.providers[0].date")
        tasa_proveedor = _decimal_positivo(atribucion.get("rate"), f"{quote}.providers[0].rate")
        if fecha_proveedor != fecha_efectiva:
            raise EsquemaInvalidoError(
                f"{quote}: date={fecha_efectiva} no coincide con la fecha atribuida "
                f"{fecha_proveedor}."
            )
        if tasa_proveedor != tasa:
            raise EsquemaInvalidoError(
                f"{quote}: rate={tasa} no coincide con la tasa atribuida {tasa_proveedor}."
            )

        antiguedad = (fecha_solicitada - fecha_efectiva).days
        if antiguedad < 0:
            raise EsquemaInvalidoError(
                f"{quote}: fecha efectiva {fecha_efectiva} posterior a la solicitada."
            )
        filas.append(
            {
                "fecha_solicitada": fecha_solicitada.isoformat(),
                "fecha_efectiva": fecha_efectiva.isoformat(),
                "base": base,
                "quote": quote,
                "rate": str(tasa),
                "provider_key": provider_key,
                "fecha_proveedor": fecha_proveedor.isoformat(),
                "provider_rate": str(tasa_proveedor),
                "provider_rate_type": rate_type.strip(),
                "policy_version": policy_version,
                "antiguedad_dias_naturales": antiguedad,
                "es_blended": False,
            }
        )
    return filas


def _texto(objeto: Mapping[str, Any], campo: str, posicion: int) -> str:
    valor = objeto.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise EsquemaInvalidoError(f"Fila {posicion}: falta {campo}.")
    return valor.strip()


def _fecha(valor: Any, campo: str) -> date:
    try:
        return date.fromisoformat(str(valor))
    except (TypeError, ValueError) as exc:
        raise EsquemaInvalidoError(f"{campo} inválida: {valor!r}.") from exc


def _decimal_positivo(valor: Any, campo: str) -> Decimal:
    try:
        resultado = Decimal(str(valor))
    except (InvalidOperation, ValueError) as exc:
        raise EsquemaInvalidoError(f"{campo} no es numérico: {valor!r}.") from exc
    if not resultado.is_finite() or resultado <= 0:
        raise EsquemaInvalidoError(f"{campo} debe ser positivo y finito.")
    return resultado
