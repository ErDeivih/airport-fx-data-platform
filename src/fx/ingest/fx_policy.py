"""Política de proveedores FX: guardián semántico de OP-01.

Frankfurter puede responder HTTP 200 con un número plausible y aun así entregar
otra magnitud: una divisa omitida, una mezcla de proveedores, una observación
antigua o un tipo de tasa diferente. Este módulo valida el significado antes de
que la futura ingesta escriba bronze.

La entrada de :func:`validar_respuesta` no es el JSON crudo. Es una fila ya
normalizada con atribución expandida y ``rate_type`` enriquecido desde un
snapshot de ``/v2/providers``. Separar normalización y política permite probar
las reglas sin depender de la red.

DECISIÓN (2026-08-27): la validación tiene **dos modos**, porque OP-01 tiene dos
formas de petición y confundirlas es un fallo silencioso.

- ``INGESTA_DIARIA``: una petición de un día. Se exige exactamente una fila por
  divisa y se comprueba la **frescura**.
- ``BACKFILL``: una petición de rango (``from``/``to``). Cada divisa aparece una
  vez **por cada día publicado**, así que la clave de unicidad es
  ``(fecha_efectiva, divisa)`` y la frescura **no** se comprueba: un dato de 2019
  es antiguo por definición y eso es justamente lo que se quiere cargar.

Antes de esta separación, validar un rango era imposible: cada divisa repetida se
rechazaba como duplicado y toda observación de más de unos días se rechazaba como
rancia. El guardián estaba escrito para el modo que no se usa en el backfill.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from fx.errores import ConfiguracionInvalidaError, EsquemaInvalidoError

ESTADO_APROBADA = "aprobada"
ESTADO_PENDIENTE = "pendiente_verificar"
ESTADOS_CONOCIDOS = {ESTADO_APROBADA, ESTADO_PENDIENTE}

PROVEEDOR_BLENDED_PREDETERMINADO = "BLENDED"

USO_REFERENCIA_INFORMATIVA = "INFORMATIONAL_REFERENCE"
USO_PROXY_RIESGO = "RISK_PROXY"
USO_SOLO_VALORACION = "VALUATION_ONLY"
USOS_CONOCIDOS = {
    USO_REFERENCIA_INFORMATIVA,
    USO_PROXY_RIESGO,
    USO_SOLO_VALORACION,
}

MODO_DIARIO = "INGESTA_DIARIA"
MODO_BACKFILL = "BACKFILL"
MODOS_CONOCIDOS = {MODO_DIARIO, MODO_BACKFILL}

TIPOS_COMERCIALES = {"counter rate"}

# El YAML es un contrato, no un saco de claves: una clave que el código no lee es
# una instrucción que alguien creyó dar y nadie ejecuta. Se rechazan de forma
# explícita en vez de descartarse en silencio.
CLAVES_RAIZ = {"version", "verificado_el", "politica", "divisas"}
CLAVES_POLITICA = {
    "proveedor_blended",
    "blended_implementado",
    "blended_permitido_para",
    "antiguedad_maxima_dias_habiles_por_defecto",
}
CLAVES_DIVISA_APROBADA = {
    "estado",
    "proveedor",
    "proveedor_nombre",
    "rate_type",
    "reference_family",
    "usos_permitidos",
    "antiguedad_maxima_dias_habiles",
    "fin_de_semana",
    "decimales",
    "nota",
}
CLAVES_DIVISA_PENDIENTE = {"estado", "nota"}

FIN_DE_SEMANA_PREDETERMINADO = (5, 6)  # sábado y domingo, en numeración de date.weekday()


@dataclass(frozen=True)
class FuenteDivisa:
    """Contrato inmutable de una divisa aprobada."""

    divisa: str
    proveedor: str
    proveedor_nombre: str
    rate_type: str
    reference_family: str
    usos_permitidos: frozenset[str]
    antiguedad_maxima_dias_habiles: int
    fin_de_semana: frozenset[int]
    decimales: int | None = None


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

    TRAMPA: un ``estado`` mal escrito (``approved``, ``Aprobada``) sacaba antes la
    divisa del backfill sin decir nada. Ahora cualquier estado fuera del
    vocabulario es un error ruidoso.
    """
    if not isinstance(cfg, Mapping):
        raise ConfiguracionInvalidaError("La raíz del YAML debe ser un objeto.")
    _rechazar_claves_desconocidas(cfg, CLAVES_RAIZ, "raíz del YAML")

    version = cfg.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ConfiguracionInvalidaError("version debe ser un entero positivo.")

    politica_cfg = cfg.get("politica")
    divisas_cfg = cfg.get("divisas")
    if not isinstance(politica_cfg, Mapping) or not isinstance(divisas_cfg, Mapping):
        raise ConfiguracionInvalidaError("Faltan los objetos politica o divisas.")
    _rechazar_claves_desconocidas(politica_cfg, CLAVES_POLITICA, "politica")

    blended = str(politica_cfg.get("proveedor_blended", PROVEEDOR_BLENDED_PREDETERMINADO)).upper()
    blended_implementado = politica_cfg.get("blended_implementado", False)
    if not isinstance(blended_implementado, bool):
        raise ConfiguracionInvalidaError("blended_implementado debe ser booleano.")
    usos_blended = _conjunto_texto(
        politica_cfg.get("blended_permitido_para", []), "blended_permitido_para"
    )
    _validar_usos_conocidos(usos_blended, "blended_permitido_para")
    max_default = politica_cfg.get("antiguedad_maxima_dias_habiles_por_defecto")
    _validar_entero_no_negativo(max_default, "antiguedad máxima por defecto")

    fuentes: dict[str, FuenteDivisa] = {}
    pendientes: set[str] = set()
    for codigo_crudo, detalle in divisas_cfg.items():
        codigo = str(codigo_crudo)
        if len(codigo) != 3 or not codigo.isalpha() or codigo != codigo.upper():
            raise ConfiguracionInvalidaError(f"Código de divisa inválido: {codigo!r}.")
        if not isinstance(detalle, Mapping):
            raise ConfiguracionInvalidaError(f"{codigo}: la configuración debe ser un objeto.")

        estado = detalle.get("estado")
        if estado not in ESTADOS_CONOCIDOS:
            raise ConfiguracionInvalidaError(
                f"{codigo}: estado {estado!r} desconocido; "
                f"permitidos={sorted(ESTADOS_CONOCIDOS)}. Un estado mal escrito excluiría "
                f"la divisa del backfill sin avisar."
            )
        if estado == ESTADO_PENDIENTE:
            _rechazar_claves_desconocidas(detalle, CLAVES_DIVISA_PENDIENTE, f"{codigo}")
            pendientes.add(codigo)
            continue

        _rechazar_claves_desconocidas(detalle, CLAVES_DIVISA_APROBADA, f"{codigo}")
        proveedor = _texto_obligatorio(detalle.get("proveedor"), f"{codigo}.proveedor")
        proveedor_nombre = _texto_obligatorio(
            detalle.get("proveedor_nombre"), f"{codigo}.proveedor_nombre"
        )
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
        max_dias = detalle.get("antiguedad_maxima_dias_habiles", max_default)
        _validar_entero_no_negativo(max_dias, f"{codigo}.antiguedad_maxima_dias_habiles")
        fuentes[codigo] = FuenteDivisa(
            divisa=codigo,
            proveedor=proveedor,
            proveedor_nombre=proveedor_nombre,
            rate_type=rate_type,
            reference_family=familia,
            usos_permitidos=frozenset(usos),
            antiguedad_maxima_dias_habiles=max_dias,
            fin_de_semana=_fin_de_semana(detalle.get("fin_de_semana"), codigo),
            decimales=_decimales(detalle.get("decimales"), codigo),
        )

    if not fuentes:
        raise ConfiguracionInvalidaError("No hay ninguna divisa aprobada.")
    _validar_calendario_unico_por_proveedor(fuentes)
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


def dias_habiles_entre(desde: date, hasta: date, fin_de_semana: frozenset[int]) -> int:
    """Días hábiles estrictamente entre dos fechas, según el calendario del proveedor.

    POR QUÉ días hábiles y no naturales: el BCE no publica fines de semana. Medir
    la frescura en días naturales convierte cualquier lunes en un dato de 3 días y
    cualquier puente en un falso "dato rancio". La antigüedad que importa es
    cuántas publicaciones se han perdido, no cuántas veces ha amanecido.

    LIMITACIÓN DECLARADA: los festivos del proveedor (TARGET para el BCE, Eid para
    BAM y CBE) no están modelados todavía. Por eso los límites del catálogo llevan
    margen: con 3 días hábiles, un puente de Semana Santa o de Navidad sigue
    dentro del contrato sin necesidad de un calendario de festivos.
    """
    if hasta <= desde:
        return 0
    habiles = 0
    dia = desde + timedelta(days=1)
    while dia < hasta:
        if dia.weekday() not in fin_de_semana:
            habiles += 1
        dia += timedelta(days=1)
    return habiles


def validar_respuesta(
    filas: Sequence[Mapping[str, Any]],
    *,
    proveedor_esperado: str,
    divisas_pedidas: Sequence[str],
    fecha_solicitada: date,
    politica: PoliticaFx,
    uso: str,
    modo: str = MODO_DIARIO,
    rango: tuple[date, date] | None = None,
) -> None:
    """Valida cobertura, procedencia, magnitud, uso y —en modo diario— frescura.

    ``fecha_solicitada`` es siempre la fecha de la ejecución, también en backfill:
    es lo que permite reconstruir después qué se pidió y cuándo.

    El camino blended queda cerrado mientras ``blended_implementado`` sea
    ``false``. Declarar que podría existir en el futuro no equivale a tener una
    validación segura hoy.
    """
    if modo not in MODOS_CONOCIDOS:
        raise EsquemaInvalidoError(
            f"Modo desconocido {modo!r}; permitidos={sorted(MODOS_CONOCIDOS)}."
        )
    if uso not in USOS_CONOCIDOS:
        raise EsquemaInvalidoError(f"Uso desconocido {uso!r}; permitidos={sorted(USOS_CONOCIDOS)}.")

    pedidas = list(divisas_pedidas)
    if not pedidas or len(pedidas) != len(set(pedidas)):
        raise EsquemaInvalidoError("divisas_pedidas debe ser una lista no vacía y única.")
    no_aprobadas = sorted(set(pedidas) - set(politica.fuentes))
    if no_aprobadas:
        raise EsquemaInvalidoError(f"Divisas no aprobadas: {no_aprobadas}.")

    if modo == MODO_BACKFILL:
        rango = _validar_rango(rango)
    elif rango is not None:
        raise EsquemaInvalidoError(f"El modo {MODO_DIARIO} no admite rango; usa {MODO_BACKFILL}.")

    proveedor_esperado = proveedor_esperado.upper()
    if proveedor_esperado == politica.proveedor_blended:
        if not politica.blended_implementado:
            raise EsquemaInvalidoError(
                "El fallback blended está declarado, pero su validador aún no está implementado."
            )
        if uso not in politica.usos_blended_permitidos:
            raise EsquemaInvalidoError(f"Blended no está permitido para el uso {uso}.")

    _validar_cobertura(filas, pedidas=pedidas, modo=modo, rango=rango)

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
        if fila.get("antiguedad_dias_naturales") != antiguedad:
            raise EsquemaInvalidoError(
                f"{divisa}: antiguedad_dias_naturales no coincide con las fechas."
            )
        if modo == MODO_DIARIO:
            habiles = dias_habiles_entre(fecha_efectiva, fecha_solicitada, fuente.fin_de_semana)
            if habiles > fuente.antiguedad_maxima_dias_habiles:
                raise EsquemaInvalidoError(
                    f"{divisa}: dato rancio ({habiles} días hábiles; máximo "
                    f"{fuente.antiguedad_maxima_dias_habiles})."
                )
        if fila.get("es_blended") is not False:
            raise EsquemaInvalidoError(
                f"{divisa}: la serie ordinaria exige es_blended=false explícito."
            )


def _validar_rango(rango: tuple[date, date] | None) -> tuple[date, date]:
    if rango is None:
        raise EsquemaInvalidoError(f"El modo {MODO_BACKFILL} exige el rango pedido (desde, hasta).")
    desde, hasta = rango
    if not isinstance(desde, date) or not isinstance(hasta, date):
        raise EsquemaInvalidoError("El rango debe ser una pareja de fechas.")
    if hasta < desde:
        raise EsquemaInvalidoError(f"Rango invertido: {desde} > {hasta}.")
    return desde, hasta


def _validar_cobertura(
    filas: Sequence[Mapping[str, Any]],
    *,
    pedidas: list[str],
    modo: str,
    rango: tuple[date, date] | None,
) -> None:
    """Comprueba unicidad y cobertura con la clave que corresponde a cada modo."""
    if modo == MODO_DIARIO:
        recibidas = [str(fila.get("quote", "")) for fila in filas]
        duplicadas = sorted(codigo for codigo, n in Counter(recibidas).items() if n > 1)
        if duplicadas:
            raise EsquemaInvalidoError(f"Filas duplicadas para: {duplicadas}.")
        _comparar_conjuntos(set(recibidas), pedidas)
        return

    # Backfill: la clave es (fecha_efectiva, divisa) y la cobertura se comprueba
    # día a día. Un día publicado al que le falta una divisa es exactamente el
    # fallo silencioso que buscamos; un día sin publicar simplemente no trae filas.
    claves = [(str(fila.get("fecha_efectiva", "")), str(fila.get("quote", ""))) for fila in filas]
    duplicadas = sorted(
        f"{divisa}@{fecha}" for (fecha, divisa), n in Counter(claves).items() if n > 1
    )
    if duplicadas:
        raise EsquemaInvalidoError(f"Filas duplicadas para: {duplicadas}.")

    por_dia: dict[str, set[str]] = defaultdict(set)
    for fecha, divisa in claves:
        por_dia[fecha].add(divisa)

    desde, hasta = rango  # type: ignore[misc]
    for fecha in sorted(por_dia):
        try:
            efectiva = date.fromisoformat(fecha)
        except ValueError as exc:
            raise EsquemaInvalidoError(f"fecha_efectiva inválida: {fecha!r}.") from exc
        if not desde <= efectiva <= hasta:
            raise EsquemaInvalidoError(
                f"fecha_efectiva {efectiva} fuera del rango pedido {desde}..{hasta}."
            )
        _comparar_conjuntos(por_dia[fecha], pedidas, contexto=f" el {fecha}")

    _comparar_conjuntos({divisa for _, divisa in claves}, pedidas)


def _comparar_conjuntos(recibidas: set[str], pedidas: list[str], contexto: str = "") -> None:
    faltan = sorted(set(pedidas) - recibidas)
    sobran = sorted(recibidas - set(pedidas))
    if faltan or sobran:
        raise EsquemaInvalidoError(
            f"Cobertura distinta de la solicitada{contexto}; faltan={faltan}, sobran={sobran}."
        )


def _rechazar_claves_desconocidas(
    objeto: Mapping[str, Any], permitidas: set[str], contexto: str
) -> None:
    desconocidas = sorted(str(clave) for clave in objeto if str(clave) not in permitidas)
    if desconocidas:
        raise ConfiguracionInvalidaError(
            f"{contexto}: claves desconocidas {desconocidas}; "
            f"permitidas={sorted(permitidas)}. Una clave que nadie lee es una "
            f"instrucción que nunca se ejecuta."
        )


def _fin_de_semana(valor: Any, codigo: str) -> frozenset[int]:
    if valor is None:
        valor = list(FIN_DE_SEMANA_PREDETERMINADO)
    if isinstance(valor, str) or not isinstance(valor, Sequence) or not valor:
        raise ConfiguracionInvalidaError(f"{codigo}.fin_de_semana debe ser una lista no vacía.")
    dias: set[int] = set()
    for item in valor:
        if isinstance(item, bool) or not isinstance(item, int) or not 0 <= item <= 6:
            raise ConfiguracionInvalidaError(
                f"{codigo}.fin_de_semana admite enteros 0..6 (lunes=0); llegó {item!r}."
            )
        dias.add(item)
    if len(dias) == 7:
        raise ConfiguracionInvalidaError(
            f"{codigo}.fin_de_semana no puede cubrir la semana entera."
        )
    return frozenset(dias)


def _decimales(valor: Any, codigo: str) -> int | None:
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor <= 6:
        raise ConfiguracionInvalidaError(f"{codigo}.decimales debe ser un entero entre 0 y 6.")
    return int(valor)


def _validar_calendario_unico_por_proveedor(fuentes: Mapping[str, FuenteDivisa]) -> None:
    """Un proveedor publica con un solo calendario; dos calendarios es un error de datos."""
    calendarios: dict[str, frozenset[int]] = {}
    for fuente in fuentes.values():
        anterior = calendarios.setdefault(fuente.proveedor, fuente.fin_de_semana)
        if anterior != fuente.fin_de_semana:
            raise ConfiguracionInvalidaError(
                f"{fuente.proveedor}: dos calendarios distintos de fin de semana "
                f"({sorted(anterior)} y {sorted(fuente.fin_de_semana)})."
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
