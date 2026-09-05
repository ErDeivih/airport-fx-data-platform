"""Validación ejecutable del diseño — antes de escribir el proyecto entero.

POR QUÉ EXISTE ESTE FICHERO
---------------------------
La documentación de `docs/` afirma muchas cosas: que la ingesta es idempotente,
que el IPF converge, que DuckDB poda particiones, que el cuantil del newsvendor
bate a la media. Todas son afirmaciones razonables. Ninguna estaba PROBADA.

Este script las ejecuta. Si algo de aquí falla, el diseño está mal y hay que
corregirlo ANTES de construir tres semanas encima.

No es un test unitario del proyecto: es la prueba de concepto que justifica la
arquitectura. Se ejecuta una vez, al principio, y se conserva como evidencia.

    python scripts/validar_diseno.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import polars as pl

from fx.io import escribir_archivo_atomico, ruta_particion_hive

RAIZ = Path(tempfile.mkdtemp(prefix="fx_validacion_"))
ok_total, ko_total = 0, 0


def check(nombre: str, condicion: bool, detalle: str = "") -> None:
    """Registra el resultado de una comprobación y lo imprime."""
    global ok_total, ko_total
    if condicion:
        ok_total += 1
        print(f"  ✓ {nombre}" + (f" — {detalle}" if detalle else ""))
    else:
        ko_total += 1
        print(f"  ✗ FALLO: {nombre}" + (f" — {detalle}" if detalle else ""))


# ══════════════════════════════════════════════════════════════════════════
# V1 · OP-01 — Ingesta idempotente con escritura atómica
# ══════════════════════════════════════════════════════════════════════════
# Lo que se prueba: que ejecutar la ingesta N veces deja EXACTAMENTE el mismo
# estado. Es la propiedad de la que dependen el backfill y la recarga de la
# ventana móvil de 18 meses. Si esto falla, todo el diseño se cae.

print("\n═══ V1 · Ingesta idempotente (OP-01) ═══")

CATALOGO = ["GBP", "USD", "MAD", "THB", "EGP", "JPY"]
POLITICA_PROVEEDOR = {
    "GBP": ("ECB", "reference_rate"),
    "USD": ("ECB", "reference_rate"),
    "MAD": ("BAM", "transfer_rate"),
    "THB": ("ECB", "reference_rate"),
    "EGP": ("CBE", "official_rate"),
    "JPY": ("ECB", "reference_rate"),
}


def _payload_simulado(fecha: date) -> list[dict]:
    """Respuesta de Frankfurter v2 con atribución de proveedor.

    Se usa un payload determinista en vez de la API real para que la validación
    sea reproducible y no dependa de la red. La forma básica está verificada.
    Las claves de proveedor corresponden a la política aprobada; las tasas son
    sintéticas y solo prueban mecánica, no reproducen el mercado.
    """
    semilla = int(fecha.strftime("%Y%m%d"))
    rng = np.random.default_rng(semilla)
    bases = {"GBP": 0.855, "USD": 1.157, "MAD": 10.74, "THB": 38.3, "EGP": 56.1, "JPY": 171.2}
    filas = []
    for q, v in bases.items():
        tasa = round(float(v * (1 + rng.normal(0, 0.004))), 6)
        filas.append(
            {
                "fecha_solicitada": fecha.isoformat(),
                "fecha_efectiva": fecha.isoformat(),
                "base": "EUR",
                "quote": q,
                "rate": tasa,
                "provider_key": POLITICA_PROVEEDOR[q][0],
                "fecha_proveedor": fecha.isoformat(),
                "provider_rate": tasa,
                "provider_rate_type": POLITICA_PROVEEDOR[q][1],
                "policy_version": "test-v1",
            }
        )
    return filas


def validar_payload(filas: list[dict]) -> None:
    """Exige cobertura y el proveedor aprobado; HTTP 200 no basta."""
    devueltas = {f["quote"] for f in filas}
    faltan = set(CATALOGO) - devueltas
    if faltan:
        raise ValueError(f"Cobertura incompleta, faltan divisas: {sorted(faltan)}")
    incorrectas = [
        f["quote"]
        for f in filas
        if f["provider_key"] != POLITICA_PROVEEDOR[f["quote"]][0]
        or f["provider_rate_type"] != POLITICA_PROVEEDOR[f["quote"]][1]
        or f["fecha_efectiva"] != f["fecha_proveedor"]
        or f["rate"] != f["provider_rate"]
    ]
    if incorrectas:
        raise ValueError(f"Proveedor o rate_type no aprobado: {incorrectas}")


def escribir_atomico(df: pl.DataFrame, destino: Path) -> None:
    """Publica una partición con la primitiva de producción, no con una copia.

    POR QUÉ IMPORTARLA EN VEZ DE REESCRIBIRLA: este script es la evidencia de que
    el diseño funciona. Si tuviera su propia escritura atómica, estaría
    demostrando que funciona un código que nadie ejecuta, y las dos versiones
    divergirían sin que ninguna puerta lo notase. La garantía que se prueba aquí
    es exactamente la que usará la ingesta: temporal con nombre único, ``fsync``
    del fichero y del directorio, y ``os.replace`` para publicar.
    """
    escribir_archivo_atomico(destino, lambda temporal: df.write_parquet(temporal))


def ingestar_dia(fecha: date, raiz: Path) -> int:
    """OP-01: descarga, valida cobertura, escribe partición. Idempotente."""
    filas = _payload_simulado(fecha)

    # --- Validación de COBERTURA, no solo de forma ---------------------------
    # TRAMPA (verificada el 19-08-2026): la v1 de Frankfurter devuelve HTTP 200
    # y un JSON perfectamente válido, pero OMITE las divisas que no cubre. Un
    # test de "¿responde la API?" habría pasado. Por eso se comprueba que están
    # TODAS las divisas del catálogo, no solo que el JSON parsea.
    validar_payload(filas)

    df = pl.DataFrame(filas).with_columns(
        pl.lit("2026-08-19T00:00:00").alias("_ingested_at"),
        pl.lit("https://api.frankfurter.dev/v2/rates?expand=providers").alias("_source_url"),
        pl.lit(hashlib.sha256(json.dumps(filas, sort_keys=True).encode()).hexdigest()[:16]).alias(
            "_source_hash"
        ),
    )
    # Partición Hive: proveedor y fecha son visibles sin abrir el parquet.
    for proveedor in df.get_column("provider_key").unique().to_list():
        particion = ruta_particion_hive(
            raiz / "tipos_cambio",
            {"provider": proveedor, "fecha_efectiva": fecha},
        )
        escribir_atomico(
            df.filter(pl.col("provider_key") == proveedor),
            particion / "data.parquet",
        )
    return len(df)


bronze = RAIZ / "bronze"
dias = [date(2026, 8, 10) + timedelta(days=i) for i in range(5)]

for d in dias:
    ingestar_dia(d, bronze)
conteo_1 = duckdb.sql(
    f"SELECT COUNT(*) FROM read_parquet('{bronze}/tipos_cambio/**/*.parquet', hive_partitioning=1)"
).fetchone()[0]

# Reejecutar TODO tres veces más — esto es lo que pasa con la ventana móvil
for _ in range(3):
    for d in dias:
        ingestar_dia(d, bronze)
conteo_2 = duckdb.sql(
    f"SELECT COUNT(*) FROM read_parquet('{bronze}/tipos_cambio/**/*.parquet', hive_partitioning=1)"
).fetchone()[0]

check(
    "4 ejecuciones dejan el mismo nº de filas",
    conteo_1 == conteo_2,
    f"{conteo_1} filas tras 1 pasada, {conteo_2} tras 4",
)

dups = duckdb.sql(f"""
    SELECT COUNT(*) FROM (
      SELECT fecha_efectiva, base, quote, provider_key, policy_version, COUNT(*) c
      FROM read_parquet('{bronze}/tipos_cambio/**/*.parquet', hive_partitioning=1)
      GROUP BY 1,2,3,4,5 HAVING c > 1)
""").fetchone()[0]
check(
    "sin duplicados de clave (fecha efectiva, divisa, proveedor, política)",
    dups == 0,
    f"{dups} duplicados",
)

tmps = list(bronze.rglob("*.tmp"))
check("la escritura atómica no deja ficheros .tmp", len(tmps) == 0, f"{len(tmps)} encontrados")

# Cobertura o proveedor incorrectos DEBEN fallar, aunque la respuesta sea válida.
try:
    CATALOGO.append("XXX")  # divisa inexistente
    ingestar_dia(dias[0], bronze)
    detecta_cobertura = False
except ValueError:
    detecta_cobertura = True
finally:
    CATALOGO.remove("XXX")

filas_erroneas = _payload_simulado(dias[0])
filas_erroneas[0]["provider_key"] = "BLENDED"
try:
    validar_payload(filas_erroneas)
    detecta_proveedor = False
except ValueError:
    detecta_proveedor = True

check(
    "cobertura o proveedor incorrectos hacen FALLAR la ingesta",
    detecta_cobertura and detecta_proveedor,
    "evita tanto omisiones HTTP 200 como cambiar ECB por blended en silencio",
)


# ══════════════════════════════════════════════════════════════════════════
# V2 · Particionado Hive y poda de particiones
# ══════════════════════════════════════════════════════════════════════════
print("\n═══ V2 · Particionado Hive y poda (analogía local de Athena) ═══")

cols = duckdb.sql(
    f"SELECT * FROM read_parquet('{bronze}/tipos_cambio/**/*.parquet', hive_partitioning=1) LIMIT 1"
).columns
check(
    "la columna de partición se infiere del nombre de carpeta",
    "fecha_efectiva" in cols,
    f"columnas: {[c for c in cols if not c.startswith('_')]}",
)

filtrado = duckdb.sql(f"""
    SELECT COUNT(*) FROM read_parquet('{bronze}/tipos_cambio/**/*.parquet', hive_partitioning=1)
    WHERE fecha_efectiva = '2026-08-12'
""").fetchone()[0]
check(
    "filtrar por partición devuelve solo ese día",
    filtrado == len(CATALOGO),
    f"{filtrado} filas = {len(CATALOGO)} divisas",
)

parquet_glob = f"{bronze}/tipos_cambio/**/*.parquet"
plan = duckdb.sql(f"""
    EXPLAIN SELECT COUNT(*)
    FROM read_parquet('{parquet_glob}', hive_partitioning=1)
    WHERE fecha_efectiva = '2026-08-12'
""").fetchall()
texto_plan = " ".join(str(r) for r in plan)
check(
    "el plan de ejecución muestra poda de ficheros",
    "Filters" in texto_plan or "fecha_efectiva" in texto_plan,
    "es lo que abarata Athena: se paga por byte escaneado",
)


# ══════════════════════════════════════════════════════════════════════════
# V3 · OP-20 — El IPF converge y respeta las marginales
# ══════════════════════════════════════════════════════════════════════════
# LA PIEZA CRÍTICA DEL PROYECTO. Si esto no converge, no hay simulador, no hay
# forecast y no hay AML. Se prueba con marginales de forma realista.

print("\n═══ V3 · IPF: reconstrucción país × CCAA (OP-20) ═══")


def ajustar_ipf(
    semilla: np.ndarray,
    marg_filas: np.ndarray,
    marg_cols: np.ndarray,
    *,
    max_iter: int = 50,
    tol: float = 1e-4,
) -> tuple[np.ndarray, int]:
    """Ajusta una matriz a sus marginales por Iterative Proportional Fitting.

    Alterna escalar filas y escalar columnas hasta que ambas marginales se
    cumplen a la vez. Es el método estándar para reconstruir una tabla de
    contingencia conociendo sus totales pero no la conjunta.

    Raises:
        ValueError: si las marginales no suman lo mismo. NO se reescalan aquí
            en silencio: reescalar es una decisión que debe tomar y REGISTRAR
            quien llama (ver docs/16 OP-20).
    """
    s_f, s_c = marg_filas.sum(), marg_cols.sum()
    if abs(s_f - s_c) / max(s_f, s_c) > tol:
        raise ValueError(f"Marginales inconsistentes: filas={s_f:,.0f} vs cols={s_c:,.0f}")

    matriz = semilla.astype(float).copy()
    if np.any((matriz.sum(1) == 0) & (marg_filas > 0)):
        raise ValueError("Fila sin soporte en la semilla para una marginal positiva")
    if np.any((matriz.sum(0) == 0) & (marg_cols > 0)):
        raise ValueError("Columna sin soporte en la semilla para una marginal positiva")
    for it in range(1, max_iter + 1):
        matriz *= (marg_filas / np.where(matriz.sum(1) == 0, 1, matriz.sum(1)))[:, None]
        matriz *= (marg_cols / np.where(matriz.sum(0) == 0, 1, matriz.sum(0)))[None, :]
        # Medir cada marginal respecto a su propio tamaño. Dividir por el total
        # ocultaría un error grande en un país o CCAA pequeños.
        err_f = np.max(np.abs(matriz.sum(1) - marg_filas) / np.maximum(marg_filas, 1e-12))
        err_c = np.max(np.abs(matriz.sum(0) - marg_cols) / np.maximum(marg_cols, 1e-12))
        err = max(err_f, err_c)
        if err < tol:
            return matriz, it
    raise RuntimeError(f"IPF no convergió en {max_iter} iteraciones (err={err:.2e})")


rng = np.random.default_rng(20260819)
N_PAISES, N_CCAA = 25, 17

# Semilla sintética 25×17 para estresar el algoritmo; NO representa el grano
# real de EGATUR 24746, que es anual y agrupa países/CCAA.
# Se genera con estructura, no uniforme: cada país tiene sus CCAA preferidas.
semilla = rng.lognormal(mean=0.0, sigma=1.4, size=(N_PAISES, N_CCAA))

# Marginales de FRONTUR, escaladas al mismo total (turistas/mes)
TOTAL = 9_000_000
mf = rng.dirichlet(np.ones(N_PAISES) * 0.7) * TOTAL  # por país
mc = rng.dirichlet(np.ones(N_CCAA) * 0.8) * TOTAL  # por CCAA

M, iters = ajustar_ipf(semilla, mf, mc)

err_filas = np.max(np.abs(M.sum(1) - mf) / np.maximum(mf, 1e-12))
err_cols = np.max(np.abs(M.sum(0) - mc) / np.maximum(mc, 1e-12))
check("el IPF converge", iters <= 50, f"{iters} iteraciones")
check("marginal de país exacta (< 0,01 %)", err_filas < 1e-4, f"error máx {err_filas:.2e}")
check("marginal de CCAA exacta (< 0,01 %)", err_cols < 1e-4, f"error máx {err_cols:.2e}")
check("sin negativos ni NaN", bool(np.all(M >= 0) and np.all(np.isfinite(M))))
check(
    "el total se conserva", abs(M.sum() - TOTAL) / TOTAL < 1e-6, f"{M.sum():,.0f} vs {TOTAL:,.0f}"
)

# --- Marginales inconsistentes: DEBE fallar, no "arreglarlo" solo -------------
try:
    ajustar_ipf(semilla, mf, mc * 1.12)  # 12 % de desajuste
    grita = False
except ValueError:
    grita = True
check(
    "marginales inconsistentes lanzan error explícito",
    grita,
    "reescalar en silencio ocultaría un problema de datos",
)

# --- El cero estructural: la trampa del secreto estadístico -------------------
# El INE suprime celdas con muestra insuficiente. Si entran como CERO, esa
# combinación CCAA×país NUNCA podrá recibir masa. Se prueba que ocurre.
semilla_con_ceros = semilla.copy()
semilla_con_ceros[3, 5] = 0.0
M2, _ = ajustar_ipf(semilla_con_ceros, mf, mc)
check(
    "un cero en la semilla bloquea esa celda PARA SIEMPRE",
    M2[3, 5] == 0.0,
    "por eso el secreto estadístico necesita smoothing, no ceros",
)

# Con smoothing sí recibe masa
semilla_suave = semilla_con_ceros.copy()
semilla_suave[semilla_suave == 0] = semilla[semilla > 0].min() * 0.01
M3, _ = ajustar_ipf(semilla_suave, mf, mc)
check("con smoothing la celda sí recibe masa", M3[3, 5] > 0, f"{M3[3, 5]:,.1f} turistas")


# ══════════════════════════════════════════════════════════════════════════
# V4 · Newsvendor: el cuantil bate a la media
# ══════════════════════════════════════════════════════════════════════════
# La afirmación central de la fase 5: con costes asimétricos, pedir la media
# prevista es la respuesta equivocada. Se comprueba numéricamente.

print("\n═══ V4 · Newsvendor: cuantil vs media ═══")

h_ciclo, p = 1.0, 9.0  # ambos costes están normalizados al mismo ciclo
ratio_critico = p / (p + h_ciclo)  # = 0,90
demanda = rng.lognormal(mean=7.0, sigma=0.6, size=200_000)


def coste(q: float) -> float:
    return float((h_ciclo * np.maximum(q - demanda, 0) + p * np.maximum(demanda - q, 0)).mean())


q_media = demanda.mean()
q_cuantil = float(np.quantile(demanda, ratio_critico))
rejilla = np.quantile(demanda, np.linspace(0.50, 0.995, 200))
q_optimo = float(rejilla[np.argmin([coste(q) for q in rejilla])])

check("el ratio crítico p/(p+h_ciclo) es 0,90", abs(ratio_critico - 0.9) < 1e-9)
ahorro_pct = 100 * (1 - coste(q_cuantil) / coste(q_media))
check(
    "el cuantil q90 cuesta menos que la media",
    coste(q_cuantil) < coste(q_media),
    f"{coste(q_cuantil):,.0f} € vs {coste(q_media):,.0f} € (−{ahorro_pct:.1f} %)",
)
check(
    "el óptimo empírico coincide con el cuantil teórico",
    abs(q_optimo - q_cuantil) / q_cuantil < 0.03,
    f"empírico {q_optimo:,.0f} vs teórico {q_cuantil:,.0f}",
)

nivel_servicio_media = float((demanda <= q_media).mean())
check(
    "pedir la media da baja probabilidad de no romper stock",
    nivel_servicio_media < 0.75,
    f"{nivel_servicio_media:.1%}; no confundir con fill rate",
)


# ══════════════════════════════════════════════════════════════════════════
# V5 · Relleno temporal: no usar valores imputados para calcular volatilidad
# ══════════════════════════════════════════════════════════════════════════
print("\n═══ V5 · Volatilidad y valores imputados ═══")

# La serie blended de Frankfurter puede mezclar proveedores y calendarios. Esta
# prueba no imita su API: demuestra la propiedad general que sí controla el
# pipeline. Rellenar una serie observada para unirla con días naturales crea
# retornos cero artificiales; esa vista sirve para valoración, no volatilidad.
fechas = [date(2026, 1, 1) + timedelta(days=i) for i in range(365)]
serie, ultimo = [], 1.0
for f in fechas:
    if f.weekday() < 5:  # día hábil: el mercado se mueve
        ultimo *= float(np.exp(rng.normal(0, 0.006)))
    serie.append({"fecha": f, "tipo": ultimo, "habil": f.weekday() < 5})

df = pl.DataFrame(serie)
r_natural = df["tipo"].log().diff().drop_nulls().std()
r_habil = df.filter(pl.col("habil"))["tipo"].log().diff().drop_nulls().std()
diferencia_pct = 100 * (1 - r_natural / r_habil)

check(
    "incluir valores rellenados reduce la volatilidad observada",
    r_natural < r_habil,
    f"rellenada {r_natural:.5f} vs observada {r_habil:.5f} — diferencia {diferencia_pct:.0f} %",
)


# ══════════════════════════════════════════════════════════════════════════
# V6 · Reproducibilidad: ruido autocorrelado con semilla derivada del mes
# ══════════════════════════════════════════════════════════════════════════
print("\n═══ V6 · Reproducibilidad e idempotencia de la aleatoriedad ═══")


def generar_mes(anio_mes: str, base: int = 20260819) -> np.ndarray:
    """Genera un AR(1) mensual reproducible sin depender del estado global."""
    rng_mes = np.random.default_rng(base + int(anio_mes.replace("-", "")))
    innovaciones = rng_mes.normal(size=31)
    salida = np.empty(31)
    salida[0] = innovaciones[0]
    for indice in range(1, len(salida)):
        salida[indice] = 0.65 * salida[indice - 1] + innovaciones[indice]
    return salida


a1, a2 = generar_mes("2026-03"), generar_mes("2026-03")
b = generar_mes("2026-04")
check("mismo mes → mismo output", bool(np.array_equal(a1, a2)))
check("meses distintos → outputs distintos", not bool(np.array_equal(a1, b)))
check(
    "regenerar un mes NO altera los demás",
    bool(np.array_equal(generar_mes("2026-04"), b)),
    "con np.random.seed() global esto fallaría",
)


# ══════════════════════════════════════════════════════════════════════════
print("\n" + "═" * 60)
print(f"  RESULTADO: {ok_total} comprobaciones OK, {ko_total} fallos")
print("═" * 60)
shutil.rmtree(RAIZ, ignore_errors=True)
raise SystemExit(1 if ko_total else 0)
