"""Política de proveedores FX: guardián semántico de OP-01.

Frankfurter puede responder HTTP 200 con un número plausible y aun así entregar
otra magnitud: una divisa omitida, una mezcla de proveedores, una observación
antigua o un tipo de tasa diferente. Este módulo valida el significado antes de
que la futura ingesta escriba bronze.

La entrada de :func:`validar_respuesta` no es el JSON crudo. Es una fila ya
normalizada con atribución expandida y ``rate_type`` enriquecido desde un
snapshot de ``/v2/providers``. Separar normalización y política permite probar
las reglas sin depender de la red.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from fx.errores import ConfiguracionInvalidaError, EsquemaInvalidoError

ESTADO_APROBADA = "aprobada"
PROVEEDOR_BLENDED_PREDETERMINADO = "BLENDED"
USO_REFERENCIA_INFORMATIVA = "INFORMATIONAL_REFERENCE"
USO_PROXY_RIESGO = "RISK_PROXY"
USO_SOLO_VALORACION = "VALUATION_ONLY"
USOS_CONOCIDOS = {
    USO_REFERENCIA_INFORMATIVA,
    USO_PROXY_RIESGO,
    USO_SOLO_VALORACION,
}
TIPOS_COMERCIALES = {"counter rate"}


@dataclass(frozen=True)
class FuenteDivisa:
    """Contrato inmutable de una divisa aprobada."""

    divisa: str
    proveedor: str
    rate_type: str
    reference_family: str
    usos_permitidos: frozenset[str]
    antiguedad_maxima_dias_naturales: int


@dataclass(frozen=True)
class PoliticaFx:
    """Política completa y versionada utilizada por una ejecución."""

    version: int
    fuentes: Mapping[str, FuenteDivisa]
    pendientes: frozenset[str]
    proveedor_blended: str
    blended_implementado: bool
    usos_blended_permitidos: frozenset[str]


def leer_politica(ruta: str | Path) -> PoliticaFx:
    """Lee YAML UTF-8 y lo convierte en un contrato validado."""
    ruta = Path(ruta)
    try:
        contenido = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfiguracionInvalidaError(f"No se pudo leer {ruta}: {exc}") from exc
    return cargar_politica(contenido)


def cargar_politica(cfg: Mapping[str, Any]) -> PoliticaFx:
    """Valida configuración y excluye de ejecución las divisas pendientes.

    ``rate_type: null`` se rechaza para una fuente aprobada: conocer el nombre
    del banco no basta si desconocemos qué magnitud publica.
    """
    if not isinstance(cfg, Mapping):
        raise ConfiguracionInvalidaError("La raíz del YAML debe ser un objeto.")
    version = cfg.get("version")
    if not isinstance(version, int) or version < 1:
        raise ConfiguracionInvalidaError("version debe ser un entero positivo.")

    politica_cfg = cfg.get("politica")
    divisas_cfg = cfg.get("divisas")
    if not isinstance(politica_cfg, Mapping) or not isinstance(divisas_cfg, Mapping):
        raise ConfiguracionInvalidaError("Faltan los objetos politica o divisas.")

    blended = str(politica_cfg.get("proveedor_blended", PROVEEDOR_BLENDED_PREDETERMINADO)).upper()
    blended_implementado = politica_cfg.get("blended_implementado", False)
    if not isinstance(blended_implementado, bool):
        raise ConfiguracionInvalidaError("blended_implementado debe ser booleano.")
    usos_blended = _conjunto_texto(
        politica_cfg.get("blended_permitido_para", []), "blended_permitido_para"
    )
    _validar_usos_conocidos(usos_blended, "blended_permitido_para")
    max_default = politica_cfg.get("antiguedad_maxima_dias_naturales_por_defecto")
    _validar_entero_no_negativo(max_default, "antiguedad máxima por defecto")

    fuentes: dict[str, FuenteDivisa] = {}
    pendientes: set[str] = set()
    for codigo_crudo, detalle in divisas_cfg.items():
        codigo = str(codigo_crudo)
        if len(codigo) != 3 or not codigo.isalpha() or codigo != codigo.upper():
            raise ConfiguracionInvalidaError(f"Código de divisa inválido: {codigo!r}.")
        if not isinstance(detalle, Mapping):
            raise ConfiguracionInvalidaError(f"{codigo}: la configuración debe ser un objeto.")
        if detalle.get("estado") != ESTADO_APROBADA:
            pendientes.add(codigo)
            continue

        proveedor = _texto_obligatorio(detalle.get("proveedor"), f"{codigo}.proveedor")
        rate_type = _texto_obligatorio(detalle.get("rate_type"), f"{codigo}.rate_type")
        familia = _texto_obligatorio(detalle.get("reference_family"), f"{codigo}.reference_family")
        usos = _conjunto_texto(detalle.get("usos_permitidos"), f"{codigo}.usos_permitidos")
        if not usos:
            raise ConfiguracionInvalidaError(f"{codigo}: usos_permitidos no puede estar vacío.")
        _validar_usos_conocidos(usos, f"{codigo}.usos_permitidos")
        if proveedor.upper() == blended:
            raise ConfiguracionInvalidaError(
                f"{codigo}: blended no puede ser el proveedor aprobado ordinario."
            )
        if rate_type.casefold() in TIPOS_COMERCIALES and usos != {USO_SOLO_VALORACION}:
            raise ConfiguracionInvalidaError(
                f"{codigo}: {rate_type!r} incorpora una metodología comercial y solo "
                f"puede declararse {USO_SOLO_VALORACION}."
            )
        max_dias = detalle.get("antiguedad_maxima_dias_naturales", max_default)
        _validar_entero_no_negativo(max_dias, f"{codigo}.antiguedad_maxima_dias_naturales")
        fuentes[codigo] = FuenteDivisa(
            divisa=codigo,
            proveedor=proveedor,
            rate_type=rate_type,
            reference_family=familia,
            usos_permitidos=frozenset(usos),
            antiguedad_maxima_dias_naturales=max_dias,
        )

    if not fuentes:
        raise ConfiguracionInvalidaError("No hay ninguna divisa aprobada.")
    return PoliticaFx(
        version=version,
        fuentes=fuentes,
        pendientes=frozenset(pendientes),
        proveedor_blended=blended,
        blended_implementado=blended_implementado,
        usos_blended_permitidos=frozenset(usos_blended),
    )


def agrupar_por_proveedor(politica: PoliticaFx) -> dict[str, list[str]]:
    """Agrupa divisas aprobadas para minimizar llamadas sin mezclar fuentes."""
    grupos: dict[str, list[str]] = {}
    for fuente in politica.fuentes.values():
        grupos.setdefault(fuente.proveedor, []).append(fuente.divisa)
    return {proveedor: sorted(divisas) for proveedor, divisas in sorted(grupos.items())}


def validar_respuesta(
    filas: Sequence[Mapping[str, Any]],
    *,
    proveedor_esperado: str,
    divisas_pedidas: Sequence[str],
    fecha_solicitada: date,
    politica: PoliticaFx,
    uso: str,
) -> None:
    """Valida cobertura exacta, procedencia, magnitud, uso y frescura.

    El camino blended queda cerrado mientras ``blended_implementado`` sea
    ``false``. Declarar que podría existir en el futuro no equivale a tener una
    validación segura hoy.
    """
    pedidas = list(divisas_pedidas)
    if uso not in USOS_CONOCIDOS:
        raise EsquemaInvalidoError(f"Uso desconocido {uso!r}; permitidos={sorted(USOS_CONOCIDOS)}.")
    if not pedidas or len(pedidas) != len(set(pedidas)):
        raise EsquemaInvalidoError("divisas_pedidas debe ser una lista no vacía y única.")
    no_aprobadas = sorted(set(pedidas) - set(politica.fuentes))
    if no_aprobadas:
        raise EsquemaInvalidoError(f"Divisas no aprobadas: {no_aprobadas}.")

    recibidas = [str(fila.get("quote", "")) for fila in filas]
    duplicadas = sorted(codigo for codigo, n in Counter(recibidas).items() if n > 1)
    if duplicadas:
        raise EsquemaInvalidoError(f"Filas duplicadas para: {duplicadas}.")
    faltan = sorted(set(pedidas) - set(recibidas))
    sobran = sorted(set(recibidas) - set(pedidas))
    if faltan or sobran:
        raise EsquemaInvalidoError(
            f"Cobertura distinta de la solicitada; faltan={faltan}, sobran={sobran}."
        )

    proveedor_esperado = proveedor_esperado.upper()
    if proveedor_esperado == politica.proveedor_blended:
        if not politica.blended_implementado:
            raise EsquemaInvalidoError(
                "El fallback blended está declarado, pero su validador aún no está implementado."
            )
        if uso not in politica.usos_blended_permitidos:
            raise EsquemaInvalidoError(f"Blended no está permitido para el uso {uso}.")

    for fila in filas:
        divisa = str(fila["quote"])
        fuente = politica.fuentes[divisa]
        if uso not in fuente.usos_permitidos:
            raise EsquemaInvalidoError(f"{divisa}: uso {uso} no permitido por la política.")

        proveedor = _texto_fila(fila, "provider_key", divisa)
        if proveedor.upper() != proveedor_esperado or proveedor != fuente.proveedor:
            raise EsquemaInvalidoError(
                f"{divisa}: se esperaba {fuente.proveedor} y llegó {proveedor}."
            )
        rate_type = _texto_fila(fila, "provider_rate_type", divisa)
        if rate_type != fuente.rate_type:
            raise EsquemaInvalidoError(
                f"{divisa}: rate_type esperado {fuente.rate_type!r}, recibido {rate_type!r}."
            )

        _validar_tasa(fila.get("rate"), divisa)
        version_fila = fila.get("policy_version")
        if version_fila != politica.version:
            raise EsquemaInvalidoError(
                f"{divisa}: policy_version esperada {politica.version}, recibida {version_fila!r}."
            )
        fecha_solicitada_fila = _fecha_fila(fila, "fecha_solicitada", divisa)
        if fecha_solicitada_fila != fecha_solicitada:
            raise EsquemaInvalidoError(
                f"{divisa}: fecha_solicitada de la fila {fecha_solicitada_fila} no coincide "
                f"con la ejecución {fecha_solicitada}."
            )
        fecha_efectiva = _fecha_fila(fila, "fecha_efectiva", divisa)
        fecha_proveedor = _fecha_fila(fila, "fecha_proveedor", divisa)
        if fecha_proveedor != fecha_efectiva:
            raise EsquemaInvalidoError(
                f"{divisa}: fecha_proveedor {fecha_proveedor} no coincide con "
                f"fecha_efectiva {fecha_efectiva}."
            )
        antiguedad = (fecha_solicitada - fecha_efectiva).days
        if antiguedad < 0:
            raise EsquemaInvalidoError(
                f"{divisa}: fecha_efectiva {fecha_efectiva} está en el futuro."
            )
        if antiguedad > fuente.antiguedad_maxima_dias_naturales:
            raise EsquemaInvalidoError(
                f"{divisa}: dato rancio ({antiguedad} días; máximo "
                f"{fuente.antiguedad_maxima_dias_naturales})."
            )
        if fila.get("antiguedad_dias_naturales") != antiguedad:
            raise EsquemaInvalidoError(
                f"{divisa}: antiguedad_dias_naturales no coincide con las fechas."
            )
        if fila.get("es_blended") is not False:
            raise EsquemaInvalidoError(
                f"{divisa}: la serie ordinaria exige es_blended=false explícito."
            )


def _texto_obligatorio(valor: Any, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ConfiguracionInvalidaError(f"{campo} debe ser texto no vacío; null se rechaza.")
    return valor.strip()


def _conjunto_texto(valor: Any, campo: str) -> set[str]:
    if isinstance(valor, str) or not isinstance(valor, Sequence):
        raise ConfiguracionInvalidaError(f"{campo} debe ser una lista de textos.")
    resultado = {str(item).strip() for item in valor if str(item).strip()}
    if len(resultado) != len(valor):
        raise ConfiguracionInvalidaError(f"{campo} contiene vacíos o duplicados.")
    return resultado


def _validar_entero_no_negativo(valor: Any, campo: str) -> None:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ConfiguracionInvalidaError(f"{campo} debe ser un entero no negativo.")


def _validar_usos_conocidos(usos: set[str], campo: str) -> None:
    desconocidos = sorted(usos - USOS_CONOCIDOS)
    if desconocidos:
        raise ConfiguracionInvalidaError(
            f"{campo} contiene usos desconocidos {desconocidos}; "
            f"permitidos={sorted(USOS_CONOCIDOS)}."
        )


def _texto_fila(fila: Mapping[str, Any], campo: str, divisa: str) -> str:
    valor = fila.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise EsquemaInvalidoError(f"{divisa}: falta {campo}; no se infiere por defecto.")
    return valor.strip()


def _fecha_fila(fila: Mapping[str, Any], campo: str, divisa: str) -> date:
    valor = fila.get(campo)
    try:
        return date.fromisoformat(str(valor))
    except (TypeError, ValueError) as exc:
        raise EsquemaInvalidoError(f"{divisa}: {campo} inválida: {valor!r}.") from exc


def _validar_tasa(valor: Any, divisa: str) -> None:
    try:
        tasa = Decimal(str(valor))
    except (InvalidOperation, ValueError) as exc:
        raise EsquemaInvalidoError(f"{divisa}: rate no es numérico: {valor!r}.") from exc
    if not tasa.is_finite() or tasa <= 0:
        raise EsquemaInvalidoError(f"{divisa}: rate debe ser positivo y finito.")
