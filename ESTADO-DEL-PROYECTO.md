# Estado del proyecto

**Actualizado:** 27 de agosto de 2026

**Fase:** Fase 1. Normalizador, guardián semántico con dos modos y E/S atómica
ejecutables. Sin red y sin bronze todavía.

Este archivo es la instantánea única del estado real. Los documentos de `docs/`
describen tanto decisiones cerradas como artefactos futuros. Si una ruta figura
en una arquitectura pero no aparece en el inventario de abajo, todavía no está
implementada.

## 1. Qué existe realmente

| Artefacto | Estado | Evidencia |
|---|---|---|
| Visión, conceptos, arquitectura y fuentes | ✅ Documentado | `docs/00`–`04` |
| Contratos de datos, simulador y operaciones | ✅ Especificado | `docs/05`, `06`, `16` |
| Power BI, forecasting, AML y RAG | ✅ Diseñado; ❌ no implementado | `docs/07`–`10` |
| Roadmap, runbook, convenciones y verificación | ✅ Documentado | `docs/11`–`15`, `docs/17` |
| Itinerario profesional y arnés de IA | ✅ Documentado | `docs/18`–`19` |
| Prueba de concepto del diseño | ✅ Existe, y usa la primitiva de producción | `scripts/validar_diseno.py` importa `fx.io` |
| Validador de documentación | ✅ Existe, con puertas doc ↔ código | `scripts/validar_documentacion.py` |
| Paquete Python `src/fx/` | ✅ Mínimo ejecutable | Normalizador + política FX (2 modos) + E/S atómica independiente del formato |
| Tipos comprobados | ✅ `mypy --strict` sobre `src/` | Puerta local y de CI |
| Proyecto dbt `transform/` | ❌ No existe todavía | Fase 2 |
| Tests | ✅ 65 tests unitarios y de integración **de lo que existe** | Ver el alcance real en §2 |
| Power BI/PBIP | ❌ No existe todavía | Fase 4 |
| Configuración y entorno bloqueado | ✅ Mínimo | `pyproject.toml`, `uv.lock`, `.python-version`, `config/fx_sources.yml` |
| CI | ✅ GitHub Actions | Mismas puertas locales, lock congelado y control de artefactos |
| Repositorio | ✅ Público y sincronizado | `ErDeivih/airport-fx-data-platform`, rama `main` |

## 2. Qué cubren de verdad los 65 tests

Conviene ser exacto, porque «integración completa de OP-01» era un sobreclaim:

| Cubierto | No cubierto |
|---|---|
| Normalización estricta del JSON con atribución expandida | Cualquier petición HTTP |
| Política: cobertura, procedencia, `rate_type`, uso, frescura | Validación Pandera del esquema bronze |
| Los dos modos de validación: diario y backfill | Escritura real de Parquet |
| Frescura medida en días hábiles del proveedor | Idempotencia sobre particiones reales de bronze |
| Vocabulario cerrado de estados y claves del YAML | El snapshot de `/v2/providers` |
| Escritura atómica y construcción de rutas Hive | El backfill de verdad |

La integración que existe es `normalizador → política` con cuatro fixtures. Tres
son respuestas capturadas y una está construida a mano; su procedencia está
declarada en `tests/fixtures/frankfurter/README.md`.

## 3. Decisiones cerradas

- Prioridad profesional: Data Engineer → Analytics/BI → Data Science → AI.
- Arquitectura local: Python + Polars + Parquet + DuckDB + dbt + Dagster.
- Procesamiento batch, parametrizado por fecha e idempotente.
- Datos transaccionales sintéticos, identificados y reconciliados con agregados
  oficiales; nunca presentados como observados.
- Inventario bidireccional: `COMPRA_DIVISA` aumenta stock extranjero y se ancla
  en FRONTUR/EGATUR; `VENTA_DIVISA` lo reduce y se ancla en ETR/FAMILITUR. Los
  flujos se modelan por separado y solo después se reconcilia el saldo.
- Reconstrucción país × CCAA mediante IPF y reparto CCAA × aeropuerto mediante
  una aproximación explícita basada en AENA.
- Power BI en Import sobre gold; PBIP se usa si la versión instalada lo soporta
  y se conserva una vía de recuperación mientras siga en vista previa.
- El forecast optimiza una decisión y se evalúa en euros; el cuantil final no se
  fija antes de calibrar costes y servicio.
- AML y RAG son extensiones posteriores al MVP y mantienen control humano.
- Cloud y agentes se documentan, pero no bloquean el núcleo local.
- **OP-01 valida en dos modos** (ADR-014) y **la frescura se mide en días hábiles
  del proveedor**, no naturales.
- **Una partición es un solo fichero** (ADR-012), que es lo que permite publicar
  con un renombrado y prescindir de un formato de tabla.
- **Todos los modelos dbt son `table`** (ADR-013), con un incremental de ejercicio.
- El MVP son los ciclos 0.5–4 del roadmap, ~30 semanas. Antes decía 12–16 y no
  era cierto.

## 4. Supuestos que deben permanecer visibles

1. El gasto CCAA × país aproxima la estructura de turistas CCAA × país.
2. El destino principal aproxima el territorio de entrada.
3. El tráfico internacional de AENA aproxima el reparto entre aeropuertos; sus
   pasajeros no equivalen a turistas y pueden incluir salidas, conexiones y
   tráfico doméstico según la tabla usada.
4. La propensión a cambiar efectivo y su evolución temporal son simuladas.
5. Los importes y perfiles temporales siguen distribuciones parametrizadas.
6. El cociente entre coste de ruptura y mantenimiento es incierto y requiere
   sensibilidad; `p/h = 9` es un escenario, no un hecho.
7. FRONTUR, EGATUR y ETR/FAMILITUR miden turismo o gasto, no operaciones reales
   de cambio; las propensiones que conectan ambos dominios son supuestos.
8. ETR ofrece varias periodicidades: se usa el grano oficial más fino del cruce
   elegido. Solo si hace falta desagregar se marca como estimado, se conserva el
   agregado y se traza el reparto a aeropuertos.
9. **La dispersión diaria de la demanda la fija el simulador**, no ninguna fuente
   pública: no existe ninguna que la observe. El ahorro de la política de
   inventario depende directamente de ella, así que se publica como función de esa
   dispersión y no como un número suelto.
10. Los festivos de los proveedores FX (TARGET, Eid) **no están modelados**. Por
    eso los límites de frescura llevan margen en días hábiles.

## 5. Pendientes antes de completar OP-01

El contrato ya está cerrado y sin ambigüedad. Queda construir:

- guardar el snapshot de `/v2/providers` en `config/frankfurter_providers.json`;
- implementar el cliente HTTP sobre el normalizador y el guardián ya probados;
- añadir la prueba de contrato de red, marcada y fuera de la suite ordinaria;
- conectar la escritura Parquet con la primitiva atómica ya probada;
- añadir el esquema Pandera `TiposCambioBronze` y sus dependencias;
- volver a capturar las fixtures con su URL y su hash;
- obtener un XLS real de AENA y verificar su estructura;
- descubrir y congelar los ids, variables y unidades reales de FRONTUR y EGATUR;
- confirmar si las 9 divisas aprobadas son el catálogo final del MVP;
- verificar los códigos autonómicos de `holidays` contra fuente oficial;
- perfilar el calendario de EGP/CBE antes de subir su uso por encima de
  `INFORMATIONAL_REFERENCE`.

ETR/FAMILITUR y Dataestur salen del camino crítico del MVP; OpenSky, Ollama,
DeepSeek, AWS y el dataset AML tampoco lo bloquean.

## 6. Primera secuencia de trabajo

1. Ejecutar `uv sync --group dev --group design` y las puertas del README.
2. Guardar y validar un snapshot pequeño de `/v2/providers`.
3. Añadir cliente HTTP con timeout/reintentos, sin escritura todavía.
4. Conectar salida Parquet con la E/S atómica y probar un rango pequeño.
5. Ejecutar una prueba de contrato de red separada de los tests unitarios.
6. Solo entonces iniciar backfill por proveedor y rango, con `modo=BACKFILL`.
7. Cerrar el Ciclo 0.5 del roadmap: una fuente mensual, dbt, un asset con
   `schedule`, una página de Power BI y **publicar**.

## 7. Definición de "hecho" para OP-01

- Catálogo explícito y versionado; no inferido automáticamente del endpoint.
- Estados del catálogo con vocabulario cerrado: uno desconocido aborta la carga
  en vez de excluir la divisa en silencio.
- Respuesta con todas las divisas solicitadas o fallo ruidoso. En backfill, la
  cobertura se exige **por cada día publicado**.
- Política versionada: ECB cuando cubre; proveedor único aprobado por cada
  exótica. El proveedor, su fecha y `rate_type` quedan en el linaje.
- Blended prohibido para volatilidad y margen; solo fallback `VALUATION_ONLY`
  explícito si no existe una fuente única adecuada.
- `rate_type: null` se rechaza. Los spreads solo se comparan dentro de una misma
  `reference_family`; una referencia informativa no es margen contable real.
- Frescura en días hábiles del calendario del proveedor, y solo en modo diario.
- Una reejecución produce el mismo estado lógico y no duplica filas.
- Una interrupción no deja una partición parcialmente visible.
- Tests unitarios sin red y una prueba de contrato de red separada.
- Explicación en código/bitácora de v1 frente a v2, mezcla de proveedores,
  calendario de observaciones y por qué no se calcula volatilidad sobre una
  serie rellenada a días naturales.

## 8. Qué podría estar mal sin dar error

- La API responde 200 pero omite una divisa.
- Un día del backfill llega incompleto y pasa desapercibido entre los completos.
- Un tipo blended cambia de proveedor y crea una falsa variación.
- Un blended contiene proveedores con fechas y tipos de tasa distintos, pero se
  guarda como si fuera una observación homogénea del día consultado.
- Una petición filtrada omite `expand=providers` y el código infiere la fuente.
- Una tasa del viernes se particiona como domingo porque se usa la fecha pedida.
- Un `estado` mal escrito en el catálogo excluye una divisa sin decir nada.
- Una clave del YAML que nadie lee parece una instrucción y no lo es.
- La frescura medida en días naturales convierte cualquier puente en un falso
  «dato rancio» y aborta una ingesta sana.
- Se confunde pasajero con turista o llegada con pasajero total.
- Se usa turismo receptor como demanda de venta y se invierte el movimiento de
  inventario sin que falle ninguna consulta.
- Se compensan compras y ventas por día y el neto oculta una ruptura intradiaria.
- Un `JOIN` multiplica hechos porque no se comprobó el grano.
- Una página de API se trunca y el recuento sigue pareciendo razonable.
- Un vacío por secreto estadístico se convierte en cero estructural.
- Una feature mensual usa información que aún no estaba publicada.
- El forecast mejora una métrica pero empeora coste o tasa de cobertura.
- El simulador y el modelo comparten la misma fórmula y el test parece perfecto.
- Una validación pasa **por construcción** y se presenta como prueba de fidelidad.
- Un RAG cita un artículo existente que no respalda la respuesta.

Estas posibilidades deben transformarse en tests, métricas o controles de
reconciliación a medida que se implemente cada fase.

## 9. Verificación de esta instantánea

Entorno reproducido con Python 3.12 y `uv.lock`. Resultado actual: **65 tests**,
`ruff` limpio, `mypy --strict` sin incidencias, documentación válida y prueba
numérica de diseño **23/23**. HTTP y persistencia todavía no están implementados.
