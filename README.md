# fx-aeropuertos — Flujos y tesorería de divisa en aeropuertos españoles

Plataforma de datos end-to-end que reconstruye, con fuentes públicas, el problema
central de una operadora de cambio de divisa en aeropuertos: **cuánto efectivo de
cada moneda debe haber mañana en cada oficina**.

El inventario es bidireccional: `VENTA_DIVISA` es la venta de moneda extranjera
por la oficina a quien sale de España y reduce ese stock; `COMPRA_DIVISA` es la
compra de moneda extranjera a quien llega y lo repone mientras consume euros.
Ambos flujos se modelan, pronostican y validan por separado.

---

## El titular

> Una política de inventario basada en el **cuantil elegido por costes y nivel
> de servicio** reduce el efectivo inmovilizado un **X %** manteniendo una tasa
> de demanda atendida del **Y %**, frente a la política heurística de "3 semanas
> de demanda media".

*(X, Y y el cuantil se rellenan al terminar la extensión de forecasting. `p90`
es un escenario de diseño, no un resultado decidido de antemano.)*

---

## Qué hay aquí

| Capa | Qué demuestra | Estado |
|---|---|---|
| **Ingesta + pipeline** | Data engineering: idempotencia, particionado, backfill, tests de calidad, orquestación | 🟨 Normalización, política, E/S atómica y CI; HTTP/bronze pendientes |
| **IPF + simulador calibrado** | Criterio: reconstruir una conjunta desde marginales y generar datos transaccionales válidos | ⬜ |
| **Modelo dimensional + Power BI** | Analytics: esquema en estrella, DAX, comunicación | ⬜ |
| **Forecast por cuantiles + newsvendor** | Data science: decisión bajo incertidumbre asimétrica, backtesting honesto | ⬜ |
| **Detección AML** | Dominio regulado: desbalanceo extremo, grafos, explicabilidad | ⬜ |
| **RAG normativo** | AI engineering: recuperación evaluada con métricas, no una demo | ⬜ |

La guía de competencias y el orden recomendado para aprenderlas está en
[`docs/18-itinerario-profesional-datos-e-ia.md`](docs/18-itinerario-profesional-datos-e-ia.md).

---

## ⚠️ Honestidad sobre los datos (léelo antes que nada)

Este proyecto combina **datos reales** y **datos sintéticos**, y la separación es
explícita:

- **Reales**: tipos de cambio institucionales obtenidos con Frankfurter v2
  (**ECB cuando cubre; proveedor único aprobado por divisa exótica**), turistas por país de
  residencia y por CCAA de destino (INE / FRONTUR), gasto por CCAA × país
  (INE / EGATUR), viajes de residentes al extranjero (INE / ETR/FAMILITUR),
  pasajeros por aeropuerto (AENA), calendario de festivos.
- **Estimados**: la distribución de turistas por **país × aeropuerto** no existe
  publicada. Se reconstruye con **IPF** anclando en las marginales oficiales.
  Las marginales cuadran dentro de una tolerancia comprobada; la estructura interna es estimada y
  sus tres supuestos están declarados en
  [`docs/06-simulador.md §3.0`](docs/06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf).
- **Sintéticos**: las **transacciones individuales**. No existe ninguna fuente
  pública de transacciones de cambio de divisa. Se generan con un simulador
  calibrado contra los agregados oficiales anteriores y **validado**: al
  reagregar las transacciones sintéticas a nivel mensual, deben reproducir las
  cifras reales del INE dentro de una tolerancia declarada.
  → Ver [`docs/06-simulador.md`](docs/06-simulador.md) y el notebook de validación.

Ningún dato procede de ninguna empresa concreta. El proyecto modela el **problema
genérico del sector** de cambio de divisa en aeropuertos.

---

## Arranque real, hoy

Lee primero [`ESTADO-DEL-PROYECTO.md`](ESTADO-DEL-PROYECTO.md). El entorno mínimo
de OP-01 ya existe y se reproduce con:

```powershell
uv sync --group dev --group design
uv run ruff format --check .
uv run ruff check .
uv run pytest -q
uv run python -X utf8 scripts/validar_documentacion.py
```

La prueba numérica usa un grupo pequeño y bloqueado, separado de las
dependencias del paquete:

```powershell
uv run --group design python -X utf8 scripts/validar_diseno.py
```

## Arranque previsto tras crear el entorno de la Fase 1

```bash
# 1. Entorno
uv venv && source .venv/bin/activate     # o python -m venv .venv
uv pip install -e ".[dev]"

# 2. Backfill histórico (una vez; empieza con un alcance reducido)
dagster asset materialize --select "bronze_*" -f src/fx/definitions.py \
  --partition-range 2019-01-01...2026-08-19

# 3. Transformaciones + tests
cd transform && dbt build

# 4. Simulador
python -m fx.sim.generate --desde 2019-01-01 --hasta 2026-08-19

# 5. Abrir el dashboard
# powerbi/fx_aeropuertos.pbix → Actualizar
```

Detalle completo en [`docs/03-stack-y-entorno.md`](docs/03-stack-y-entorno.md) y
[`docs/12-runbook.md`](docs/12-runbook.md).

---

## Estado de verificación

Antes de escribir código se auditaron las fuentes y afirmaciones del diseño. El
detalle fechado, incluidos los errores corregidos y los supuestos que no pueden
verificarse, está en
[`docs/17-estado-de-verificacion.md`](docs/17-estado-de-verificacion.md).

## Documentación

Toda la doc vive en [`docs/`](docs/). Empieza por
[`docs/README.md`](docs/README.md), que es el índice comentado.

**Si solo vas a leer tres:** [`01-conceptos-fundamentales`](docs/01-conceptos-fundamentales.md)
(el vocabulario), [`02-arquitectura`](docs/02-arquitectura.md) (el porqué de cada
pieza) y [`11-roadmap`](docs/11-roadmap.md) (qué hacer el lunes por la mañana).

---

## Estado real

El repositorio está en **Fase 1, OP-01**. Ya contiene paquete Python mínimo,
política versionada, fixtures reales mínimas y un normalizador estricto que
separa fecha solicitada y efectiva y exige atribución expandida. Incluye una
primitiva de escritura atómica y CI reproducible. Aún no
realiza peticiones HTTP ni escribe bronze; tampoco existen dbt o Power BI. El
siguiente incremento es guardar el snapshot del catálogo y construir el cliente
HTTP sobre este contrato antes de persistir o hacer backfill.

## Coste

**0 € para el núcleo local.** La equivalencia con el stack cloud (S3, Glue,
Athena, Redshift) está documentada pieza por pieza en
[`docs/02-arquitectura.md`](docs/02-arquitectura.md#8-equivalencia-con-aws) sin
necesidad de desplegar nada de pago. DeepSeek, APIs comerciales o una prueba en
cloud son opcionales y requieren presupuesto y aprobación explícitos.

## Licencia

MIT para el código. Los datos de origen conservan la licencia de sus fuentes
(INE, AENA, SEGITTUR/Dataestur y los proveedores institucionales de
Frankfurter) — ver [`docs/04-fuentes-de-datos.md`](docs/04-fuentes-de-datos.md).
