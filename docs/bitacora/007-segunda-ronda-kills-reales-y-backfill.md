# 007 — Segunda ronda: kills reales, servidor local de fallos y backfill de 365 días

**Fecha:** 2026-12-12

**Fase:** 1 (cierre de OP-01 como plataforma operable)

**Operaciones tocadas:** OP-01 y puertas transversales

## 1. Objetivo

Cerrar los puntos P0 y P1 de la revisión (Ember, commit `9fc1004`):
D3 con kill de verdad, D1 contra un servidor HTTP local que falle de
verdad, backfill vivo de 365 días con RTO/RPO medidos, y salud que avise
cuando la última carga no terminó o es antigua.

## 2. Qué cambió

- **D3 real:** el drill lanza una carga lenta en un subproceso
  (`scripts/carga_para_matar.py`: temporales `.*.tmp` y `os.replace`
  reales), espera a ver un temporal abierto y lo mata con `kill`
  inmediato, sin `finally`. La siguiente carga barre los huérfanos al
  arrancar (`barrer_temporales_huerfanos` en `fx/io.py`) y avisa de la
  anterior sin terminar.
- **Salud que avisa:** `ejecutar_carga` escribe `estado/carga_en_curso.json`
  al arrancar y lo retira al terminar; `fx salud` devuelve 1 si el
  marcador existe, y `--max-antiguedad-h N` falla si la salud supera N
  horas. Fallo total = `error`, parcial = `degradado`.
- **D1 real:** `scripts/servidor_fallo.py` (stdlib, localhost) con modos
  503, espera mayor que el timeout y respuesta lenta; el descargador real
  va contra él y el drill cuenta las peticiones que llegan.
- **Backfill vivo:** 365 días (2025-12-12 → 2026-12-11), 738 particiones,
  2268 filas, 3,91 MB en 298,1 s (~3,7 peticiones/s).
- **Vigilancia diaria:** `.github/workflows/vigilancia.yml` (cron 06:10
  UTC) reingiere ayer y exige salud fresca.

## 3. Hallazgos (medidos, no supuestos)

- Un 503 **sí se reintenta**: urllib lo eleva como `HTTPError`, que es
  `URLError`. El drill contó 9 peticiones en el caso 503 (no 3): el
  diseño anterior de "fallo rápido ante 5xx" no existía en el código.
  Se documentó el comportamiento real en vez de implementarlo a ciegas.
- Reanudar un backfill matado a mitad cuesta casi lo mismo que rehacerlo
  (~5 min): la idempotencia ahorra escritura, no descarga. RPO 0 en
  todos los escenarios (huellas idénticas a la carga sin interrumpir).
- La fuente también falla determinista: el 2026-05-31 (domingo), CBE
  devolvió EGP con 6 días de antigüedad (máximo 5) y la política lo
  rechazó mientras BAM y ECB publicaban. El backfill quedó en 364/365
  fechas `ok` + 1 fecha `degradado` por causa de la fuente.

## 4. Cifras para la ficha

- Tests: 76 + 1 contrato vivo aparte; `ruff` limpio; `pip-audit` limpio.
- D1: degrada en ~9 s, recupera en ~0,02 s. D2: ~0,02 s. D3: kill→`ok`
  ~0,05 s (mediana ~0,06 s en 3 corridas; 1 huérfano barrido cada vez).
- Backfill 365 d: 298,1 s frío; 285,7 s reanudando tras kill a las 44
  fechas; RPO 0 verificado por huellas.
- RTO peor caso (disco perdido): ~5 min. RPO: 0 particiones.
