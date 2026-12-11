# RB-03 · Proceso muerto a mitad de carga

## Síntomas

- `fx salud` en `degradado` tras un corte (kill, OOM, caída del contenedor).
- Puede haber `data.parquet` nuevo con `crudo.json` o `_manifiesto.json`
  de la versión anterior, o faltar los tres.

## Diagnóstico (3 min)

1. `uv run fx salud --raiz-datos data` → grupo y fecha del corte.
2. Compara la partición con su manifiesto: si `_manifiesto.json` existe,
   su `huella_logica` debe coincidir con el contenido de `data.parquet`.
   Una partición sin manifiesto completo **no es válida**.
3. Gracias a la escritura atómica (`os.replace`), un corte nunca deja un
   fichero a medias visible: o está la versión anterior completa o la
   nueva completa. No hay que "limpiar a mano".

## Recuperación

Reejecuta la misma fecha. La partición válida anterior sigue sirviendo
hasta que la nueva se publica de golpe; las particiones ya correctas se
reutilizan por huella sin reescribirse:

```powershell
uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data
uv run fx salud --raiz-datos data   # debe decir "ok"
```

## Drill

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --solo d3
```

Mata el proceso durante la escritura del primer `data.parquet` con una
revisión de la fuente pendiente: comprueba bytes idénticos al anterior,
cero `*.tmp` abandonados, salud `degradado` y vuelta a `ok` reejecutando.
Recuperación medida en laboratorio: **0,06 s**.
