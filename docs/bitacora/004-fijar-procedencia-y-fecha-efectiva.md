# 004 — Fijar procedencia y fecha efectiva de OP-01

**Fecha:** 2026-08-25

**Fase:** 1

**Operaciones tocadas:** OP-01

## 1. Objetivo

Comprobar con respuestas reales si el guardián podía demostrar el proveedor y
si la fecha pedida equivalía a la fecha observada. Ambas suposiciones resultaron
falsas y se convirtieron en contrato ejecutable antes de crear el cliente HTTP.

## 2. Evidencia mínima

| Petición | Resultado | Lección |
|---|---|---|
| BAM/MAD del 14, sin expansión | Fecha 13 y ningún campo de proveedor | Filtrar selecciona, pero no deja atribución en el JSON |
| La misma con `expand=providers` | Un elemento BAM, también fechado el 13 | La expansión es la evidencia que debe validar el parser |
| ECB/GBP del domingo 16 | Fecha efectiva viernes 14, tasa 0.8545 | La fecha solicitada no es la fecha observada |
| GBP blended del domingo 16 | Fecha 16, tasa 0.85511 y proveedores con fechas distintas | Es un agregado sintético heterogéneo, no una observación comparable |

Las fixtures conservan solo los campos necesarios para probar el contrato; la
fixture blended reduce el gran array real a dos proveedores con fechas distintas.
No pretende reproducir el algoritmo interno de Frankfurter.

## 3. Decisiones

- Toda petición operativa incluye `providers=<key>&expand=providers`.
- El normalizador exige exactamente un elemento en `providers`, con clave,
  fecha y tasa presentes; nunca infiere valores ausentes.
- `fecha_solicitada` conserva la intención y `fecha_efectiva` identifica la
  observación. La partición y la clave lógica usan la efectiva.
- `fecha_proveedor` y `provider_rate` deben coincidir con los campos superiores.
- La frescura se mide en días naturales entre solicitud y fecha efectiva.
- No existe un calendario BCE universal: cada fuente publica en sus propios
  días. Se deduplica por fecha efectiva y proveedor.

## 4. Qué se implementó

- Normalizador puro en `fx.ingest.frankfurter_normalize`.
- Cuatro fixtures: sin expansión, ECB en domingo, BAM con fecha anterior y
  blended en domingo.
- Siete pruebas nuevas, incluida la coherencia entre nivel superior y atribución.
- Guardián y modelo de datos renombrados a fechas explícitas.

## 5. Lo que salió mal ⭐

Un HTTP 200, una tasa positiva y hasta un filtro correcto no bastan para afirmar
qué dato tenemos. La procedencia debe venir en la respuesta y la fecha debe ser
la de la observación. Si el pipeline completa cualquiera de las dos por defecto,
convierte incertidumbre en una certeza falsa sin producir error técnico.

## 6. Estado y siguiente paso

**Hecho:** normalización sin red y política semántica; 30 tests verdes.

**Pendiente:** snapshot versionado de `/v2/providers`, cliente HTTP, escritura
atómica, contrato de red y backfill pequeño.

## 7. Para la entrevista 🎯

> «Antes del cliente HTTP fijé el contrato con respuestas reales. Descubrí que
> filtrar por proveedor no devuelve la atribución salvo que se expanda y que el
> día pedido puede no ser el observado. Separé ambas fechas, exigí procedencia
> demostrable y convertí los cuatro casos silenciosos en fixtures de regresión.»
