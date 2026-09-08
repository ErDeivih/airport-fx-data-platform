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

> Bajo un régimen de demanda simulado y declarado, una política de inventario
> basada en el **cuantil elegido por costes y nivel de servicio** reduce el
> efectivo inmovilizado un **X %** frente al **cuantil empírico rodante**, a
> **igual tasa de demanda atendida**.

*(X y el cuantil se rellenan al terminar la extensión de forecasting. `p90` es un
escenario de diseño, no un resultado decidido de antemano.)*

> ⚠️ **Cómo hay que leer ese número, y por qué está redactado así**
> Tres condiciones, y ninguna es adorno:
> 1. **El rival es el cuantil empírico rodante de 91 días**, no la heurística de
>    "3 semanas de demanda media". Contra esa heurística —mantener 21 días de
>    stock reponiendo cada 3— gana cualquier política razonable sin necesidad de
>    modelo, así que el número mediría lo malo que es el comparador.
> 2. **A igual tasa de demanda atendida.** Comparar capital sin igualar el
>    servicio es comparar dos puntos distintos de la frontera y quedarse con el
>    que conviene. El cuantil se barre hasta igualar el servicio del rival.
> 3. **El ahorro depende de la dispersión diaria de la demanda, y esa dispersión
>    la fija el simulador**, no una fuente pública: no existe ninguna que observe
>    la demanda diaria de efectivo en divisa. Por eso X se publica **como función
>    de esa dispersión** —un rango declarado— y con intervalo de confianza, nunca
>    como un número suelto. Ver [`docs/06 §7`](docs/06-simulador.md) y
>    [`docs/08 §5`](docs/08-forecasting.md).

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
La [guía interactiva](learning-site/README.md) convierte ese itinerario en nueve
módulos navegables con el viaje raw → bronze → silver → gold, decisiones de
herramienta, lectura de código real, fallos silenciosos y checkpoints. Su
actualización es obligatoria en el mismo cambio que el código.

---

## ⚠️ Honestidad sobre los datos (léelo antes que nada)

Este proyecto combina **datos reales** y **datos sintéticos**, y la separación es
explícita:

- **Reales**: tipos de cambio institucionales obtenidos con Frankfurter v2
  (**ECB cuando cubre; proveedor único aprobado por divisa exótica**), turistas
  mensuales por país de residencia y por CCAA de destino (INE / FRONTUR),
  estructura **anual y agrupada** de gasto por CCAA × país (INE / EGATUR 24746),
  viajes mensuales de residentes al extranjero como total agregado (INE /
  ETR/FAMILITUR 12497), mezcla anual de destinos (Eurostat `tour_dem_ttw`) y
  pasajeros **totales** por aeropuerto (AENA). Cada cifra conserva su grano original.
- **Estimados**: la distribución de turistas por **país × aeropuerto** no existe
  publicada. Se reconstruye con **IPF** anclando las marginales mensuales de
  FRONTUR en una semilla anual y agrupada de EGATUR, y usando el tráfico total
  de AENA solo como proxy territorial. También es estimada la distribución
  mensual de viajes emisores por divisa. Las marginales cuadran dentro de una
  tolerancia comprobada; la estructura interna es estimada y sus supuestos están declarados en
  [`docs/06-simulador.md §3.0`](docs/06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf).
- **Sintéticos**: las **transacciones individuales**. No existe ninguna fuente
  pública de transacciones de cambio de divisa. Se generan con un simulador
  calibrado contra los agregados oficiales anteriores. Al reagregar deben
  conservar las cifras del INE dentro de una tolerancia; esa reconciliación es
  una invariante, **no prueba por sí sola que el detalle sintético sea real**.
  La evaluación añade señal retenida y sensibilidad, o declara que no hay ancla.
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
uv run mypy
uv run pytest -q
uv run python -X utf8 scripts/validar_documentacion.py
uv run python -X utf8 scripts/validar_guia.py
uv run python -X utf8 scripts/preflight.py
```

La guía se abre localmente, sin credenciales ni datos privados:

```powershell
cd learning-site
npm ci
npm run dev
```

La prueba numérica usa un grupo pequeño y bloqueado, separado de las
dependencias del paquete:

```powershell
uv run --group design python -X utf8 scripts/validar_diseno.py
```

## Arranque previsto tras crear el entorno de la Fase 1

```bash
# 1. Entorno (los grupos de PEP 735 NO son extras: `pip install -e ".[dev]"` falla)
uv sync --group dev --group design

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

El repositorio está en **Fase 1, OP-01**. Contiene paquete Python mínimo,
política versionada, fixtures mínimas y un normalizador estricto que separa fecha
solicitada y efectiva y exige atribución expandida. El guardián semántico valida
en dos modos —ingesta diaria y backfill— y mide la frescura en días hábiles del
proveedor. Incluye snapshot de proveedores contrastado, configuración operativa,
un preflight local/de red, una primitiva de escritura atómica, tipos comprobados
con `mypy --strict` y CI reproducible.

Aún **no** realiza peticiones HTTP de tasas ni escribe bronze; no existen dbt ni
Power BI. El siguiente incremento es construir el cliente HTTP sobre el snapshot
y [`pipeline.yml`](config/pipeline.yml), persistir raw y probar siete días antes
de cualquier backfill.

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
