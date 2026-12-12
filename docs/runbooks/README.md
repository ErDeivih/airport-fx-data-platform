# Runbooks de incidentes de OP-01

Guías ejecutables para cuando la ingesta de tipos de cambio falla. Cada
runbook describe síntomas, diagnóstico, recuperación y el drill que lo
ensaya sin red (`uv run python -X utf8 scripts/ensayar_incidentes.py`).

| Runbook | Escenario | Severidad | Recuperación medida* |
|---|---|---|---|
| [RB-01](RB-01-fuente-caida.md) | Fuente caída o lenta | Alta | 503 ~9 s · timeout ~9 s · lento ~4,5 s · vuelta a `ok` ~0,02 s |
| [RB-02](RB-02-respuesta-corrupta.md) | 200 OK con divisa ausente o esquema cambiado | Alta | centésimas de segundo |
| [RB-03](RB-03-corte-escritura.md) | Proceso muerto a mitad de carga | Media | kill→`ok` ~0,06 s (9 filas); reanudar backfill 365 d ~5 min |

\* Medido el 2026-12-12 en esta máquina. La primera cifra de cada runbook
es el coste de detectar + reejecutar sobre la instantánea de ejemplo (9
filas, 3 particiones); la del backfill es con volumen real (365 días,
738 particiones, 2268 filas, ~3,7 peticiones/s). Con N días de atraso,
la recuperación tarda lo que tarde descargar y validar esos N días: la
reutilización por huella ahorra escritura, no descarga.

## Reglas comunes

1. **Nunca relajes una validación para que el pipeline pase.** Si la
   política rechaza un lote, el lote es sospechoso hasta demostrar lo
   contrario (ver `docs/12-runbook.md` §2).
2. **Bronze manda.** Ante la duda, compara `crudo.json` con la fuente y
   `_manifiesto.json` con el estado esperado; tienen la huella lógica.
3. **Salud primero:** `fx salud` dice `ok`, `degradado` o `error` y qué
   grupos fallaron. Es lo que mira la CI y Docker tras cada carga.
4. **La salud caduca:** `fx salud --max-antiguedad-h 26` falla si la
   última carga tiene más de 26 h, y falla siempre que exista el
   marcador `estado/carga_en_curso.json` (carga anterior sin terminar).
   La vigilancia diaria de CI (`.github/workflows/vigilancia.yml`)
   ejecuta ambas puertas cada mañana.
