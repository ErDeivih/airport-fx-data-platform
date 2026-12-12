"""Drills de incidentes de OP-01: ensayar la rotura y medir la recuperación.

Cada escenario deja el sistema en un estado roto controlado, comprueba que
el daño está acotado (sin particiones parciales, sin duplicados) y mide el
tiempo de volver a verde. Todo funciona sin red, sobre la instantánea de
datos-ejemplo.

Uso:

    uv run python -X utf8 scripts/ensayar_incidentes.py --todos
    uv run python -X utf8 scripts/ensayar_incidentes.py --solo d1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path

from fx.ingest.fx_policy import leer_politica
from fx.ingest.loader import ConfigCarga, ejecutar_carga
from fx.ops import configurar_logs, leer_salud

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLO = RAIZ / "datos-ejemplo"
FECHA = date(2026, 8, 14)


def _descargador_ejemplo(url: str):
    from urllib.parse import parse_qs, urlparse

    proveedor = parse_qs(urlparse(url).query).get("providers", [""])[0].lower()
    candidato = sorted(EJEMPLO.glob(f"{proveedor}_*.json"))[0]
    return json.loads(candidato.read_text(encoding="utf-8"))


def _huellas(raiz_datos: Path) -> dict[str, str]:
    huellas = {}
    for manifiesto in (raiz_datos / "bronze").rglob("_manifiesto.json"):
        contenido = json.loads(manifiesto.read_text(encoding="utf-8"))
        huellas[str(manifiesto.parent)] = contenido["huella_logica"]
    return huellas


def _parquet_ejemplo(raiz_datos: Path) -> list[Path]:
    return [
        p for p in (raiz_datos / "bronze").rglob("data.parquet") if "provider=KILL" not in str(p)
    ]


def _conteo_filas(raiz_datos: Path) -> int:
    import polars as pl

    parquet = _parquet_ejemplo(raiz_datos)
    if not parquet:
        return 0
    return pl.read_parquet(parquet).height


def _verificar_bronze(raiz_datos: Path) -> dict[str, dict]:
    """Lee TODOS los parquet y contrasta filas y huellas contra manifiestos.

    No se fía del próximo ``ok``: tras un incidente, la prueba de que no
    hay pérdida es leer los datos y compararlos con lo declarado.
    """
    import polars as pl

    estado: dict[str, dict] = {}
    for parquet in sorted((raiz_datos / "bronze").rglob("data.parquet")):
        particion = parquet.parent
        try:
            filas = pl.read_parquet(parquet).height
        except Exception as exc:  # noqa: BLE001 — ilegible cuenta como pérdida
            estado[str(particion)] = {"legible": False, "error": str(exc)[:120]}
            continue
        try:
            manifiesto = json.loads((particion / "_manifiesto.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            estado[str(particion)] = {"legible": True, "filas": filas, "manifiesto_ok": False}
            continue
        estado[str(particion)] = {
            "legible": True,
            "filas": filas,
            "manifiesto_ok": manifiesto.get("filas") == filas,
            "huella": manifiesto.get("huella_logica"),
        }
    return estado


def _iniciar_servidor_fallo() -> tuple[subprocess.Popen, int, str]:
    """Arranca ``servidor_fallo.py`` en un subproceso y devuelve (proc, puerto, base)."""
    proc = subprocess.Popen(
        [sys.executable, str(RAIZ / "scripts" / "servidor_fallo.py"), "--puerto", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    assert proc.stdout is not None
    puerto = int(proc.stdout.readline().split()[1])
    base = f"http://127.0.0.1:{puerto}"
    for _ in range(100):
        try:
            with urllib.request.urlopen(f"{base}/contador", timeout=1):
                return proc, puerto, base
        except OSError:
            time.sleep(0.05)
    proc.kill()
    raise RuntimeError("El servidor de fallos no arrancó.")


def _hits(base: str) -> dict[str, int]:
    with urllib.request.urlopen(f"{base}/contador", timeout=5) as respuesta:
        return json.loads(respuesta.read().decode())


def d1_fuente_caida(raiz_datos: Path) -> dict:
    """D1: la fuente falla de verdad (HTTP 503 y timeouts contra localhost).

    Ya no se simula dentro del código: un mini servidor HTTP local
    devuelve 503 o duerme más que el timeout del cliente, así que se
    ejercitan el timeout, los reintentos con backoff y la degradación
    reales del descargador.
    """
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    ejecutar_carga(
        politica, ConfigCarga(raiz_datos=raiz_datos), FECHA, descargador=_descargador_ejemplo
    )
    huellas_antes = _huellas(raiz_datos)
    filas_antes = _conteo_filas(raiz_datos)

    servidor, _puerto, base = _iniciar_servidor_fallo()
    try:
        # Sub-caso A: 503 explícito. urllib lo eleva como HTTPError (que
        # es URLError) y el cliente lo reintenta con backoff igual que un
        # fallo de red: 3 intentos por grupo. Solo el 200 con contenido
        # malo falla sin reintentar (eso es error de esquema, no técnico).
        inicio_503 = time.monotonic()
        m503 = ejecutar_carga(
            politica,
            ConfigCarga(
                raiz_datos=raiz_datos, base_url=f"{base}/fallo503", timeout_s=5, reintentos=3
            ),
            FECHA,
        )
        t_503_s = round(time.monotonic() - inicio_503, 2)
        salud_503 = leer_salud(raiz_datos)
        hits_503 = _hits(base).get("fallo503", 0)

        # Sub-caso B: timeouts. El cliente agota el timeout y reintenta
        # con backoff: cada grupo debe golpear al servidor `reintentos` veces.
        reintentos = 2
        inicio_exp = time.monotonic()
        m_exp = ejecutar_carga(
            politica,
            ConfigCarga(
                raiz_datos=raiz_datos, base_url=f"{base}/expira", timeout_s=1, reintentos=reintentos
            ),
            FECHA,
        )
        t_exp_s = round(time.monotonic() - inicio_exp, 2)
        salud_exp = leer_salud(raiz_datos)
        hits_exp = _hits(base).get("expira", 0)

        # Sub-caso C: respuesta lenta pero válida (éxito degradado, no fallo).
        inicio_lento = time.monotonic()
        m_lento = ejecutar_carga(
            politica,
            ConfigCarga(
                raiz_datos=raiz_datos, base_url=f"{base}/lento", timeout_s=10, reintentos=2
            ),
            FECHA,
        )
        t_lento_s = round(time.monotonic() - inicio_lento, 2)
        salud_lento = leer_salud(raiz_datos)
    finally:
        servidor.terminate()

    bronze_tras_caida = _verificar_bronze(raiz_datos)

    # Recuperación: la fuente vuelve; reejecutar devuelve a verde.
    inicio_rec = time.monotonic()
    metricas_ok = ejecutar_carga(
        politica,
        ConfigCarga(raiz_datos=raiz_datos),
        FECHA,
        descargador=_descargador_ejemplo,
    )
    tiempo_rec_s = round(time.monotonic() - inicio_rec, 2)
    bronce_final = _verificar_bronze(raiz_datos)

    comprobaciones = {
        "caida_503_estado_error": salud_503["estado"] == "error",
        "todos_los_grupos_reportan_fallo_503": len(m503.fallos) == 3,
        "reintentos_reales_ante_503": hits_503 == 3 * 3,
        "timeout_estado_error": salud_exp["estado"] == "error",
        "timeout_todos_los_grupos_reportan_fallo": len(m_exp.fallos) == 3,
        "reintentos_reales_ante_timeout": hits_exp == 3 * reintentos,
        "lento_sigue_en_ok": salud_lento["estado"] == "ok" and m_lento.fallos == [],
        "bronze_intacto_durante_caida": (
            _huellas(raiz_datos) == huellas_antes
            and all(v.get("legible") and v.get("manifiesto_ok") for v in bronze_tras_caida.values())
        ),
        "recupera_a_verde": leer_salud(raiz_datos)["estado"] == "ok" and metricas_ok.fallos == [],
        "verificacion_post_incidente_ok": bronce_final == bronze_tras_caida
        and _conteo_filas(raiz_datos) == filas_antes,
    }
    return {
        "escenario": "D1",
        "titulo": "Fuente caída (servidor local 503/timeout/lento)",
        "tiempo_503_s": t_503_s,
        "tiempo_timeout_s": t_exp_s,
        "tiempo_lento_s": t_lento_s,
        "peticiones_503": hits_503,
        "peticiones_timeout": hits_exp,
        "tiempo_total_s": round(t_503_s + t_exp_s + t_lento_s, 2),
        "tiempo_recuperacion_s": tiempo_rec_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


def d2_respuesta_corrupta(raiz_datos: Path) -> dict:
    """D2: la fuente responde 200 pero omite una divisa (fallo silencioso)."""
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    config = ConfigCarga(raiz_datos=raiz_datos)
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    huellas_antes = _huellas(raiz_datos)
    filas_antes = _conteo_filas(raiz_datos)
    particiones_antes = set(huellas_antes)

    def _respuesta_manca(url: str):
        # 200 con una divisa menos: el contrato exige fallo ruidoso.
        payload = _descargador_ejemplo(url)
        return [fila for fila in payload if fila["quote"] != "USD"]

    inicio = time.monotonic()
    metricas = ejecutar_carga(politica, config, FECHA, descargador=_respuesta_manca)
    salud = leer_salud(raiz_datos)
    particiones_despues = set(_huellas(raiz_datos))
    inicio_rec = time.monotonic()
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    tiempo_rec_s = round(time.monotonic() - inicio_rec, 2)

    comprobaciones = {
        "grupo_ecb_reporta_fallo": "ECB" in metricas.fallos,
        "otros_grupos_no_afectados": "BAM" not in metricas.fallos and "CBE" not in metricas.fallos,
        "sin_particion_parcial": particiones_despues == particiones_antes
        and _huellas(raiz_datos) == huellas_antes,
        "salud_no_ok_con_dato_cojo": salud["estado"] != "ok",
        "recupera_9_filas": _conteo_filas(raiz_datos) == filas_antes == 9,
    }
    return {
        "escenario": "D2",
        "titulo": "Respuesta 200 con divisa ausente",
        "tiempo_total_s": round(time.monotonic() - inicio, 2),
        "tiempo_recuperacion_s": tiempo_rec_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


def _hay_temporal(raiz_datos: Path) -> Path | None:
    for tmp in (raiz_datos / "bronze").rglob("*.tmp"):
        if tmp.is_file() and tmp.name.startswith("."):
            return tmp
    return None


def d3_corte_escritura(raiz_datos: Path) -> dict:
    """D3: el proceso muere de verdad a mitad de escritura (kill real).

    Se lanza una carga lenta en un subproceso con el código de escritura
    real (temporales ``.*.tmp`` + ``os.replace``), se espera a ver un
    temporal abierto y se mata el proceso sin avisar
    (``Popen.kill()``: en Windows es TerminateProcess, sin ``finally``).
    Después se comprueba que la partición anterior sigue intacta, que el
    marcador de carga sin terminar está presente (señal roja) y que la
    siguiente carga barre los huérfanos y vuelve a ``ok``.
    """
    politica = leer_politica(RAIZ / "config" / "fx_sources.yml")
    config = ConfigCarga(raiz_datos=raiz_datos)
    ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    bam_particion = (
        raiz_datos
        / "bronze"
        / "tipos_cambio"
        / "provider=BAM"
        / "fecha_efectiva=2026-08-13"
        / "data.parquet"
    )
    bytes_antes = bam_particion.read_bytes()
    bronce_antes = _verificar_bronze(raiz_datos)

    hijo = subprocess.Popen(
        [sys.executable, str(RAIZ / "scripts" / "carga_para_matar.py"), "--raiz", str(raiz_datos)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    temporal_visto: str | None = None
    for _ in range(1200):  # hasta 60 s esperando el temporal abierto
        if hijo.poll() is not None:
            raise RuntimeError(f"El hijo murió solo con código {hijo.returncode}.")
        visto = _hay_temporal(raiz_datos)
        if visto is not None:
            temporal_visto = visto.name
            break
        time.sleep(0.05)
    if temporal_visto is None:
        hijo.kill()
        raise RuntimeError("El hijo nunca abrió un temporal para matar.")

    momento_kill = time.monotonic()
    hijo.kill()  # muerte inmediata: no hay finally ni limpieza
    hijo.wait(timeout=30)
    # Ojo: estas lecturas son ANTES de la recuperación; el dict de
    # comprobaciones solo reutiliza valores ya capturados.
    bytes_durante = bam_particion.read_bytes()
    marcador = raiz_datos / "estado" / "carga_en_curso.json"
    marcador_presente_tras_kill = marcador.is_file()
    huerfanos_tras_kill = [
        str(p) for p in (raiz_datos / "bronze").rglob("*.tmp") if p.name.startswith(".")
    ]
    salud_tras_kill = leer_salud(raiz_datos)

    # Recuperación: la siguiente carga barre huérfanos, avisa de la
    # anterior sin terminar y vuelve a verde sin intervención manual.
    metricas_ok = ejecutar_carga(politica, config, FECHA, descargador=_descargador_ejemplo)
    tiempo_rto_s = round(time.monotonic() - momento_kill, 2)
    bronce_despues = {
        k: v for k, v in _verificar_bronze(raiz_datos).items() if "provider=KILL" not in k
    }
    bronce_antes_ejemplo = {k: v for k, v in bronce_antes.items() if "provider=KILL" not in k}
    temporales_tras_rec = [
        str(p) for p in (raiz_datos / "bronze").rglob("*.tmp") if p.name.startswith(".")
    ]

    comprobaciones = {
        "proceso_hijo_realmente_muerto": hijo.returncode is not None,
        "particion_anterior_intacta": bytes_durante == bytes_antes,
        "marcador_sin_terminar_presente_tras_kill": marcador_presente_tras_kill,
        # Limitación conocida y documentada en RB-03: el fichero salud.json
        # conserva el ok anterior (el proceso muerto no pudo reescribirlo);
        # la señal roja es el marcador, que fx salud detecta con exit 1.
        "salud_conserva_verde_anterior_tras_kill": salud_tras_kill["estado"] == "ok",
        "barrido_sin_temporales_tras_recuperar": temporales_tras_rec == [],
        "marcador_retirado_tras_recuperar": not marcador.is_file(),
        "recupera_a_verde_sin_intervencion": leer_salud(raiz_datos)["estado"] == "ok"
        and metricas_ok.fallos == [],
        "verificacion_post_incidente_ok": bronce_despues == bronce_antes_ejemplo
        and _conteo_filas(raiz_datos)
        >= sum(v.get("filas", 0) for v in bronce_antes_ejemplo.values()),
    }
    return {
        "escenario": "D3",
        "titulo": "Proceso muerto a mitad de escritura (kill real)",
        "temporal_visto": temporal_visto,
        "huerfanos_tras_kill": len(huerfanos_tras_kill),
        "tiempo_rto_kill_a_ok_s": tiempo_rto_s,
        "tiempo_recuperacion_s": tiempo_rto_s,
        "comprobaciones": comprobaciones,
        "pasa": all(comprobaciones.values()),
    }


ESCENARIOS = {"d1": d1_fuente_caida, "d2": d2_respuesta_corrupta, "d3": d3_corte_escritura}


def main(argv: list[str] | None = None) -> int:
    configurar_logs()
    parser = argparse.ArgumentParser(description="Ensaya incidentes de OP-01.")
    parser.add_argument("--solo", choices=sorted(ESCENARIOS), default=None)
    parser.add_argument("--todos", action="store_true")
    parser.add_argument("--raiz", default=None, help="Directorio de datos (defecto: temporal).")
    args = parser.parse_args(argv)

    seleccionados = [args.solo] if args.solo else sorted(ESCENARIOS) if args.todos else []
    if not seleccionados:
        parser.error("Indica --solo d1|d2|d3 o --todos.")

    resultados = []
    with tempfile.TemporaryDirectory(prefix="fx-drill-") as temporal:
        raiz_datos = Path(args.raiz) if args.raiz else Path(temporal) / "data"
        for clave in seleccionados:
            resultados.append(ESCENARIOS[clave](raiz_datos))
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    # Huella del informe para el runbook.
    digest = hashlib.sha256(
        json.dumps(resultados, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()[:12]
    print(f"digest={digest}", file=sys.stderr)
    return 0 if all(r["pasa"] for r in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
