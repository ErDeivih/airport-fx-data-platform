# Runbooks de incidentes de OP-01

Guías ejecutables para cuando la ingesta de tipos de cambio falla. Cada
runbook describe síntomas, diagnóstico, recuperación y el drill que lo
ensaya sin red (`uv run python -X utf8 scripts/ensayar_incidentes.py`).

| Runbook | Escenario | Severidad | Recuperación medida* |
|---|---|---|---|
| [RB-01](RB-01-fuente-caida.md) | Fuente caída o lenta | Alta | 0,02 s |
| [RB-02](RB-02-respuesta-corrupta.md) | 200 OK con divisa ausente o esquema cambiado | Alta | 0,02 s |
| [RB-03](RB-03-corte-escritura.md) | Proceso muerto a mitad de carga | Media | 0,06 s |

\* Medida en laboratorio el 2026-12-11 sobre la instantánea de ejemplo
(9 filas, 3 particiones). Es el coste de detectar + reejecutar, no el de
un backfill completo: con N días de atraso, la recuperación tarda lo que
tarde descargar y validar esos N días.

## Reglas comunes

1. **Nunca relajes una validación para que el pipeline pase.** Si la
   política rechaza un lote, el lote es sospechoso hasta demostrar lo
   contrario (ver `docs/12-runbook.md` §2).
2. **Bronze manda.** Ante la duda, compara `crudo.json` con la fuente y
   `_manifiesto.json` con el estado esperado; tienen la huella lógica.
3. **Salud primero:** `fx salud` dice `ok`, `degradado` o `error` y qué
   grupos fallaron. Es lo que mira la CI y Docker tras cada carga.
