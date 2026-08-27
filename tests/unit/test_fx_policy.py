"""Tests sin red del contrato semántico previo a la ingesta Frankfurter."""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest
import yaml

from fx.errores import ConfiguracionInvalidaError, EsquemaInvalidoError
from fx.ingest.fx_policy import (
    MODO_BACKFILL,
    MODO_DIARIO,
    agrupar_por_proveedor,
    cargar_politica,
    dias_habiles_entre,
    leer_politica,
    validar_respuesta,
)

RAIZ = Path(__file__).resolve().parents[2]
RUTA_CONFIG = RAIZ / "config" / "fx_sources.yml"
HOY = date(2026, 8, 14)


@pytest.fixture(scope="module")
def politica():
    return leer_politica(RUTA_CONFIG)


def fila(
    quote: str = "GBP",
    *,
    provider_key: str = "ECB",
    provider_rate_type: str | None = "reference rate",
    fecha_efectiva: str | None = "2026-08-14",
    fecha_proveedor: str | None = "2026-08-14",
    rate: object = "0.8545",
    fecha_solicitada: date = HOY,
) -> dict:
    return {
        "quote": quote,
        "rate": rate,
        "provider_key": provider_key,
        "provider_rate_type": provider_rate_type,
        "policy_version": 1,
        "fecha_solicitada": fecha_solicitada.isoformat(),
        "fecha_efectiva": fecha_efectiva,
        "fecha_proveedor": fecha_proveedor,
        "antiguedad_dias_naturales": (
            (fecha_solicitada - date.fromisoformat(fecha_efectiva)).days if fecha_efectiva else None
        ),
        "es_blended": False,
    }


def dia(fecha: str, quote: str = "GBP", *, solicitada: date = HOY) -> dict:
    """Fila de una divisa para un día concreto del rango, como la devuelve un backfill."""
    return fila(
        quote,
        fecha_efectiva=fecha,
        fecha_proveedor=fecha,
        fecha_solicitada=solicitada,
    )


def validar(
    filas,
    politica,
    *,
    proveedor="ECB",
    pedidas=("GBP",),
    uso="INFORMATIONAL_REFERENCE",
    modo=MODO_DIARIO,
    rango=None,
    fecha_solicitada=HOY,
):
    validar_respuesta(
        filas,
        proveedor_esperado=proveedor,
        divisas_pedidas=pedidas,
        fecha_solicitada=fecha_solicitada,
        politica=politica,
        uso=uso,
        modo=modo,
        rango=rango,
    )


def cargar_yaml() -> dict:
    return yaml.safe_load(RUTA_CONFIG.read_text(encoding="utf-8"))


def test_config_real_tiene_nueve_aprobadas_y_dos_pendientes(politica):
    assert len(politica.fuentes) == 9
    assert politica.pendientes == {"AED", "PEN"}


def test_agrupa_nueve_divisas_en_tres_proveedores(politica):
    grupos = agrupar_por_proveedor(politica)
    assert set(grupos) == {"ECB", "BAM", "CBE"}
    assert grupos["BAM"] == ["MAD"]
    assert grupos["CBE"] == ["EGP"]


def test_rate_type_null_se_rechaza_en_configuracion():
    cfg = cargar_yaml()
    cfg["divisas"]["GBP"]["rate_type"] = None
    with pytest.raises(ConfiguracionInvalidaError, match="null se rechaza"):
        cargar_politica(cfg)


def test_counter_rate_no_se_aprueba_para_referencia():
    cfg = cargar_yaml()
    cfg["divisas"]["GBP"]["rate_type"] = "counter rate"
    with pytest.raises(ConfiguracionInvalidaError, match="metodología comercial"):
        cargar_politica(cfg)


def test_falla_si_falta_una_divisa(politica):
    with pytest.raises(EsquemaInvalidoError, match="faltan=.*USD"):
        validar([fila()], politica, pedidas=("GBP", "USD"))


def test_falla_si_sobra_una_divisa(politica):
    with pytest.raises(EsquemaInvalidoError, match="sobran=.*USD"):
        validar([fila(), fila("USD")], politica)


def test_falla_si_hay_duplicados(politica):
    with pytest.raises(EsquemaInvalidoError, match="duplicadas"):
        validar([fila(), fila()], politica)


def test_falla_si_falta_provider_key_en_vez_de_inferirlo(politica):
    respuesta = fila()
    respuesta.pop("provider_key")
    with pytest.raises(EsquemaInvalidoError, match="no se infiere"):
        validar([respuesta], politica)


def test_falla_ante_cambio_silencioso_a_blended(politica):
    with pytest.raises(EsquemaInvalidoError, match="se esperaba ECB"):
        validar([fila(provider_key="BLENDED")], politica)


def test_blended_sigue_cerrado_hasta_tener_validador_propio(politica):
    with pytest.raises(EsquemaInvalidoError, match="aún no está implementado"):
        validar([fila(provider_key="BLENDED")], politica, proveedor="BLENDED", uso="VALUATION_ONLY")


def test_falla_si_rate_type_no_coincide(politica):
    with pytest.raises(EsquemaInvalidoError, match="rate_type esperado"):
        validar([fila(provider_rate_type="counter rate")], politica)


def test_falla_si_rate_type_falta_en_respuesta(politica):
    with pytest.raises(EsquemaInvalidoError, match="falta provider_rate_type"):
        validar([fila(provider_rate_type=None)], politica)


def test_falla_si_fecha_efectiva_falta(politica):
    with pytest.raises(EsquemaInvalidoError, match="fecha_efectiva inválida"):
        validar([fila(fecha_efectiva=None)], politica)


def test_falla_si_fecha_proveedor_no_coincide_con_efectiva(politica):
    with pytest.raises(EsquemaInvalidoError, match="no coincide"):
        validar([fila(fecha_proveedor="2026-08-13")], politica)


def test_falla_ante_dato_rancio(politica):
    respuesta = fila(
        "MAD",
        provider_key="BAM",
        provider_rate_type="transfer rate",
        fecha_efectiva="2026-08-01",
        fecha_proveedor="2026-08-01",
        rate="10.74",
    )
    with pytest.raises(EsquemaInvalidoError, match="dato rancio"):
        validar([respuesta], politica, proveedor="BAM", pedidas=("MAD",))


def test_falla_ante_fecha_de_proveedor_futura(politica):
    with pytest.raises(EsquemaInvalidoError, match="en el futuro"):
        validar([fila(fecha_efectiva="2026-08-15", fecha_proveedor="2026-08-15")], politica)


@pytest.mark.parametrize("rate", [0, -1, "NaN", "Infinity", "no-numero"])
def test_falla_ante_tasa_no_positiva_o_no_finita(politica, rate):
    with pytest.raises(EsquemaInvalidoError, match="rate"):
        validar([fila(rate=rate)], politica)


def test_falla_si_el_uso_no_esta_aprobado_para_la_familia(politica):
    respuesta = fila(
        "MAD",
        provider_key="BAM",
        provider_rate_type="transfer rate",
        fecha_efectiva="2026-08-13",
        fecha_proveedor="2026-08-13",
        rate="10.7472",
    )
    with pytest.raises(EsquemaInvalidoError, match="uso RISK_PROXY no permitido"):
        validar([respuesta], politica, proveedor="BAM", pedidas=("MAD",), uso="RISK_PROXY")


def test_falla_con_uso_fuera_del_vocabulario(politica):
    with pytest.raises(EsquemaInvalidoError, match="Uso desconocido.*OPERATIVO"):
        validar([fila()], politica, uso="OPERATIVO")


def test_configuracion_falla_con_uso_fuera_del_vocabulario():
    cfg = cargar_yaml()
    cfg["divisas"]["GBP"]["usos_permitidos"] = ["OPERATIVO"]
    with pytest.raises(ConfiguracionInvalidaError, match="usos desconocidos"):
        cargar_politica(cfg)


def test_falla_si_policy_version_no_coincide(politica):
    respuesta = fila()
    respuesta["policy_version"] = 99
    with pytest.raises(EsquemaInvalidoError, match="policy_version esperada"):
        validar([respuesta], politica)


def test_falla_si_antiguedad_declarada_no_coincide(politica):
    respuesta = fila()
    respuesta["antiguedad_dias_naturales"] = 7
    with pytest.raises(EsquemaInvalidoError, match="no coincide con las fechas"):
        validar([respuesta], politica)


def test_acepta_respuesta_correcta_de_bam(politica):
    respuesta = fila(
        "MAD",
        provider_key="BAM",
        provider_rate_type="transfer rate",
        fecha_efectiva="2026-08-13",
        fecha_proveedor="2026-08-13",
        rate="10.7472",
    )
    validar([respuesta], politica, proveedor="BAM", pedidas=("MAD",))


def test_yaml_con_lista_de_usos_duplicada_falla():
    cfg = deepcopy(cargar_yaml())
    cfg["divisas"]["MAD"]["usos_permitidos"] = [
        "INFORMATIONAL_REFERENCE",
        "INFORMATIONAL_REFERENCE",
    ]
    with pytest.raises(ConfiguracionInvalidaError, match="duplicados"):
        cargar_politica(cfg)


# ── Dos modos de petición ───────────────────────────────────────────────────
# El backfill usa el endpoint de rango: cada divisa aparece una vez por día
# publicado. Antes de separar los modos, esa respuesta era imposible de validar.


def test_backfill_acepta_la_misma_divisa_en_varios_dias(politica):
    filas = [dia("2026-08-12"), dia("2026-08-13"), dia("2026-08-14")]
    validar(filas, politica, modo=MODO_BACKFILL, rango=(date(2026, 8, 12), HOY))


def test_backfill_exige_declarar_el_rango_pedido(politica):
    with pytest.raises(EsquemaInvalidoError, match="exige el rango"):
        validar([dia("2026-08-13")], politica, modo=MODO_BACKFILL)


def test_backfill_rechaza_una_fecha_fuera_del_rango(politica):
    with pytest.raises(EsquemaInvalidoError, match="fuera del rango"):
        validar(
            [dia("2026-08-13"), dia("2026-08-01")],
            politica,
            modo=MODO_BACKFILL,
            rango=(date(2026, 8, 12), HOY),
        )


def test_backfill_detecta_un_dia_al_que_le_falta_una_divisa(politica):
    filas = [
        dia("2026-08-13", "GBP"),
        dia("2026-08-13", "USD"),
        dia("2026-08-14", "GBP"),  # el 14 llegó incompleto: falta USD
    ]
    with pytest.raises(EsquemaInvalidoError, match=r"el 2026-08-14; faltan=\['USD'\]"):
        validar(
            filas,
            politica,
            pedidas=("GBP", "USD"),
            modo=MODO_BACKFILL,
            rango=(date(2026, 8, 13), HOY),
        )


def test_backfill_sigue_detectando_el_mismo_dia_repetido(politica):
    with pytest.raises(EsquemaInvalidoError, match="duplicadas"):
        validar(
            [dia("2026-08-13"), dia("2026-08-13")],
            politica,
            modo=MODO_BACKFILL,
            rango=(date(2026, 8, 12), HOY),
        )


def test_backfill_no_aplica_frescura_porque_su_objeto_es_el_pasado(politica):
    """Un dato de 2019 es antiguo por definición: es justo lo que se quiere cargar."""
    validar(
        [dia("2019-01-03", solicitada=HOY)],
        politica,
        modo=MODO_BACKFILL,
        rango=(date(2019, 1, 1), HOY),
    )


def test_diario_sigue_aplicando_frescura(politica):
    with pytest.raises(EsquemaInvalidoError, match="dato rancio"):
        validar([dia("2019-01-03")], politica)


def test_diario_no_admite_rango(politica):
    with pytest.raises(EsquemaInvalidoError, match="no admite rango"):
        validar([fila()], politica, rango=(date(2026, 8, 12), HOY))


def test_modo_fuera_del_vocabulario(politica):
    with pytest.raises(EsquemaInvalidoError, match="Modo desconocido"):
        validar([fila()], politica, modo="LO_QUE_SEA")


# ── Frescura en días hábiles ────────────────────────────────────────────────


def test_un_puente_ya_no_se_confunde_con_un_dato_rancio(politica):
    """Jueves publicado, martes consultado: 5 días naturales pero 2 hábiles.

    Con la medida en días naturales esto abortaba la ingesta cada Semana Santa y
    cada Navidad sin que nada estuviera roto.
    """
    martes = date(2026, 8, 18)
    validar(
        [fila(fecha_efectiva="2026-08-13", fecha_proveedor="2026-08-13", fecha_solicitada=martes)],
        politica,
        fecha_solicitada=martes,
    )


def test_una_semana_de_silencio_si_es_dato_rancio(politica):
    lunes = date(2026, 8, 10)
    with pytest.raises(EsquemaInvalidoError, match="4 días hábiles"):
        validar(
            [
                fila(
                    fecha_efectiva="2026-08-03",
                    fecha_proveedor="2026-08-03",
                    fecha_solicitada=lunes,
                )
            ],
            politica,
            fecha_solicitada=lunes,
        )


def test_dias_habiles_ignoran_el_fin_de_semana_del_proveedor():
    viernes, lunes = date(2026, 8, 14), date(2026, 8, 17)
    assert dias_habiles_entre(viernes, lunes, frozenset({5, 6})) == 0
    # Semana laboral egipcia: el domingo sí es hábil y el viernes no.
    assert dias_habiles_entre(viernes, lunes, frozenset({4, 5})) == 1
    # Lunes a viernes de la misma semana: martes, miércoles y jueves.
    assert dias_habiles_entre(date(2026, 8, 10), viernes, frozenset({5, 6})) == 3
    # Intervalo invertido o vacío: cero, sin excepción.
    assert dias_habiles_entre(lunes, viernes, frozenset({5, 6})) == 0


# ── El YAML es un contrato, no un saco de claves ────────────────────────────


def test_estado_mal_escrito_falla_en_vez_de_excluir_la_divisa_en_silencio():
    cfg = cargar_yaml()
    cfg["divisas"]["GBP"]["estado"] = "approved"
    with pytest.raises(ConfiguracionInvalidaError, match="estado 'approved' desconocido"):
        cargar_politica(cfg)


def test_clave_desconocida_en_una_divisa_se_rechaza():
    cfg = cargar_yaml()
    cfg["divisas"]["GBP"]["max_staleness_business_days"] = 2
    with pytest.raises(ConfiguracionInvalidaError, match="claves desconocidas"):
        cargar_politica(cfg)


def test_clave_desconocida_en_la_raiz_se_rechaza():
    cfg = cargar_yaml()
    cfg["divisa"] = {}
    with pytest.raises(ConfiguracionInvalidaError, match="raíz del YAML: claves desconocidas"):
        cargar_politica(cfg)


def test_los_decimales_de_jpy_llegan_a_la_politica(politica):
    assert politica.fuentes["JPY"].decimales == 0
    assert politica.fuentes["GBP"].decimales is None


def test_el_calendario_del_proveedor_llega_a_la_politica(politica):
    assert politica.fuentes["EGP"].fin_de_semana == frozenset({4, 5})
    assert politica.fuentes["GBP"].fin_de_semana == frozenset({5, 6})


def test_un_proveedor_no_puede_tener_dos_calendarios():
    cfg = cargar_yaml()
    cfg["divisas"]["USD"] = dict(cfg["divisas"]["USD"], fin_de_semana=[4, 5])
    with pytest.raises(ConfiguracionInvalidaError, match="dos calendarios distintos"):
        cargar_politica(cfg)
