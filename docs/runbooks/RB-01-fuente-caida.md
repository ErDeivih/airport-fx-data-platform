# RB-01 · Fuente caída o lenta (Frankfurter no responde)

## Síntomas

- `fx ingesta --vivo` termina con estado `error` (todos los grupos
  caídos) o `degradado` (caída parcial).
- En los logs JSON: `"mensaje": "carga.grupo_error"` con
  `"error": "FuenteNoDisponibleError: ..."` (timeout, red, HTTP 5xx).
- `fx salud` lista los grupos afectados en `metricas.fallos`.

## Diagnóstico (2 min)

1. `uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data` y
   `uv run fx salud --raiz-datos data` → anota `fallos` y
   `fecha_solicitada`.
2. Comprueba si es la fuente o eres tú:
   `curl "https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=GBP&providers=ECB&expand=providers"`.
   - Si responde: problema local (red, DNS, proxy). Revisa `timeout-s`.
   - Si no responde: incidente del proveedor. No toques el código.
3. Verifica que bronze sigue intacto: las huellas de
   `data/bronze/**/_manifiesto.json` no cambian solas; una carga fallida
   **nunca** sobrescribe particiones. Para contrastar de verdad, lee los
   parquet y compara filas y huellas con sus manifiestos (el drill D1 lo
   hace solo).

## Reintentos (comportamiento real, no configurado a ciegas)

Todo fallo de transporte o HTTP se reintenta con backoff: urllib eleva
los estados no-2xx como `HTTPError` (subclase de `URLError`), así que un
503 se reintenta igual que un timeout. Solo el 200 con contenido malo
sale sin reintentar: eso es error de esquema, no técnico. Medido en el
drill D1 contra servidor local:

- 503 sostenido: 3 grupos × 3 intentos (9 peticiones), `error` en ~9 s.
- Timeout (servidor que duerme 10 s, cliente con 1 s): 3 grupos ×
  2 intentos (6 peticiones), `error` en ~9 s.
- Respuesta lenta pero válida (1,5 s): `ok` en ~4,5 s.

## Recuperación

```powershell
# Reintentar la misma fecha cuando la fuente vuelva (idempotente: si alguna
# partición ya estaba bien, se reutiliza sin duplicar; la descarga se repite,
# así que el coste de reanudar es el de descargar, no el de escribir)
uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data
uv run fx salud --raiz-datos data   # debe decir "ok"
uv run fx salud --raiz-datos data --max-antiguedad-h 26  # debe salir 0
```

RPO: con carga diaria, el peor caso pierde el día en curso (las fechas
anteriores ya están publicadas y verificadas por huella: RPO 0
particiones). La vigilancia diaria grita si la salud supera las 26 h sin
carga `ok` (ver `.github/workflows/vigilancia.yml`).

## Drill

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --solo d1
```

Levanta un mini servidor HTTP en localhost (`scripts/servidor_fallo.py`)
con tres modos —503, espera más larga que el timeout y respuesta
lenta— y apunta el descargador real ahí: se ejercitan timeouts,
reintentos con backoff y degradación de verdad, contando las peticiones
que llegan al servidor. Comprueba salud `error`, bronze intacto por
lectura completa y vuelta a `ok` al reejecutar. Tiempos medidos el
2026-12-12 en esta máquina: 503 ~9,1 s, timeout ~9,1 s, lento ~4,5 s,
recuperación ~0,02 s (9 filas reutilizadas; con atraso real, súmese la
descarga del backfill a ~3,7 peticiones/s).
