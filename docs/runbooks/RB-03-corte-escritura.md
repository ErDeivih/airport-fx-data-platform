# RB-03 · Proceso muerto a mitad de carga

## Síntomas

- `fx salud --max-antiguedad-h 26` falla (exit 1) con el aviso de
  `carga_en_curso.json presente`: la última carga no terminó (kill, OOM,
  caída del contenedor).
- El fichero `estado/salud.json` conserva el `ok` anterior: el proceso
  muerto no pudo reescribirlo. **Ese verde es obsoleto**: la señal roja
  es el marcador, no el fichero de salud.
- Puede haber `data.parquet` nuevo con `crudo.json` o `_manifiesto.json`
  de la versión anterior, o faltar los tres. Y casi seguro hay
  temporales `.*.tmp` huérfanos: un kill entre la creación del temporal
  y el `os.replace` deja el temporal abandonado para siempre.

## Diagnóstico (3 min)

1. `uv run fx salud --raiz-datos data` → grupo y fecha del corte; si hay
   marcador, `fx salud` ya devuelve 1 aunque el estado diga `ok`.
2. Compara la partición con su manifiesto: si `_manifiesto.json` existe,
   su `huella_logica` debe coincidir con el contenido de `data.parquet`.
   Una partición sin manifiesto completo **no es válida**.
3. Gracias a la escritura atómica (`os.replace`), un corte nunca deja un
   fichero a medias visible: o está la versión anterior completa o la
   nueva completa. Los `.*.tmp` huérfanos los barre la siguiente carga
   al arrancar (log `carga.temporales_huerfanos_barridos`); no hay que
   limpiar a mano.
4. Concurrencia: no ejecutes dos cargas sobre la misma raíz a la vez.
   Cada fichero se publica atómico, pero el trío
   parquet+crudo+manifiesto se puede entrelazar entre procesos.

## Recuperación

Reejecuta la misma fecha. La partición válida anterior sigue sirviendo
hasta que la nueva se publica de golpe; las particiones ya correctas se
reutilizan por huella sin reescribirse (la descarga sí se repite: la
reutilización ahorra escritura, no red):

```powershell
uv run fx ingesta --vivo --fecha 2026-08-14 --raiz-datos data
uv run fx salud --raiz-datos data   # debe decir "ok" y el marcador desaparece
```

RPO 0: tras reanudar un backfill de 365 días matado a mitad (44 fechas
hechas), el estado final fue byte a byte idéntico al de la carga sin
interrumpir (738 particiones, 2268 filas, mismas huellas). RTO peor caso
(disco perdido, rehacerlo todo): ~5 min a ~3,7 peticiones/s; reanudar
tras kill cuesta lo mismo porque manda la descarga.

## Drill

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --solo d3
```

Mata de verdad un subproceso en plena escritura (código de escritura
real, temporal abierto a la vista, `kill` inmediato sin `finally`):
comprueba bytes idénticos al anterior, marcador presente tras el kill,
barrido de `*.tmp` al reejecutar y vuelta a `ok` con verificación por
lectura completa de todos los parquet. Medido el 2026-12-12 sobre 9
filas: RTO kill→`ok` 0,03–0,06 s (mediana de 3 corridas: 0,06 s).
