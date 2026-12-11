# RB-01 · Fuente caída o lenta (Frankfurter no responde)

## Síntomas

- `fx ingesta --vivo` termina con estado `degradado` o `error`.
- En los logs JSON: `"mensaje": "carga.grupo_error"` con
  `"error": "FuenteNoDisponibleError: ..."` (timeout, red, HTTP 5xx).
- `fx salud` lista los grupos afectados en `metricas.fallos`.

## Diagnóstico (2 min)

1. `uv run fx salud --raiz-datos data` → anota `fallos` y
   `fecha_solicitada`.
2. Comprueba si es la fuente o eres tú:
   `curl "https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=GBP&providers=ECB&expand=providers"`.
   - Si responde: problema local (red, DNS, proxy). Revisa `timeout-s`.
   - Si no responde: incidente del proveedor. No toques el código.
3. Verifica que bronze sigue intacto: las huellas de
   `data/bronze/**/_manifiesto.json` no cambian solas; una carga fallida
   **nunca** sobrescribe particiones.

## Recuperación

```powershell
# Reintentar la misma fecha cuando la fuente vuelva (idempotente: si alguna
# partición ya estaba bien, se reutiliza sin duplicar)
uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data
uv run fx salud --raiz-datos data   # debe decir "ok"
```

## Drill

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --solo d1
```

Ensaya caída total de los 3 grupos, comprueba salud `degradado`,
bronze intacto y vuelta a `ok` al reejecutar. Recuperación medida en
laboratorio: **0,02 s** (9 filas; con atraso real, suma el backfill).
