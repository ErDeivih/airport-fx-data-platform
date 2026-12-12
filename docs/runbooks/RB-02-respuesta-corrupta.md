# RB-02 · Respuesta 200 con divisa ausente o esquema cambiado

## Síntomas

- `fx salud` en `degradado` (un grupo) o `error` (todos) con fallos tipo
  `"error": "EsquemaInvalidoError: Cobertura distinta de la solicitada..."`.
- La fuente responde HTTP 200, así que **no es un problema de red**:
  es la política haciendo su trabajo (fallo ruidoso en vez de dato cojo).
  Este caso no se reintenta: reintentar un esquema malo no lo arregla.

## Diagnóstico (5 min)

1. Identifica el grupo en `metricas.fallos` y lee el error completo en logs.
2. Casos típicos:
   - `faltan=[USD]` → la API omitió una divisa (revisión del proveedor
     o cambio de cobertura).
   - `exactamente un proveedor` → llegó blended o sin `expand=providers`;
     revisa que la URL lleve `providers=<clave>&expand=providers`.
   - `rate_type` distinto → el proveedor cambió la magnitud que publica.
   - `dato rancio (N días; máximo M)` → el proveedor publica con retraso
     y la fecha efectiva supera la antigüedad máxima de la política.
     Medido en el backfill de 365 días (2026-12-12): la fecha 2026-05-31
     (domingo) devolvió EGP con 6 días de antigüedad (máximo 5) y CBE se
     rechazó mientras BAM y ECB publicaban con normalidad. Fallo
     determinista de la fuente, reproducible día a día.
3. Descarga el crudo a mano y compáralo con
   `docs/04-fuentes-de-datos.md`: ¿cambio legítimo o puntual?

## Recuperación

- **Puntual** (la fuente vuelve a responder completo): reejecuta la fecha.
- **Legítimo** (nuevo `rate_type`, divisa retirada): actualiza
  `config/fx_sources.yml` **y** la doc de la fuente en el mismo commit,
  sube `version` de la política y reejecuta. Nunca edites solo el código
  para que pase.

```powershell
uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data
uv run fx salud --raiz-datos data
```

## Drill

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --solo d2
```

Ensaya un 200 sin USD: ECB falla, BAM/CBE siguen bien, no se publica
ninguna partición parcial y la salud nunca queda en `ok` con dato cojo.
Recuperación medida sobre 9 filas: centésimas de segundo; con atraso
real, súmese la descarga del backfill (~3,7 peticiones/s medidas el
2026-12-12).
