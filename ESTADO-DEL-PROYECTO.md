# Estado del proyecto

**Actualizado:** 11 de diciembre de 2026 (rama `recuperacion-devops`)

**Fase:** Fase 1, OP-01 cerrable como plataforma operable: ingesta real,
idempotente y observable, con incidentes ensayados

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
| Roadmap, runbook y convenciones | ✅ Documentado | `docs/11`–`15` |
| Itinerario profesional y arnés de IA | ✅ Documentado | `docs/18`–`19` |
| Prueba de concepto del diseño | ✅ Existe | `scripts/validar_diseno.py` |
| Validador de documentación | ✅ Existe | `scripts/validar_documentacion.py` |
| Paquete Python `src/fx/` | ✅ Operable | Cliente HTTP + carga idempotente Parquet + CLI + logs JSON + salud |
| Arranque reproducible | ✅ Docker + ejemplo | `docker compose up --build`; instantánea real 2026-08-14 en `datos-ejemplo/` |
| Incidentes ensayados | ✅ D1–D3 con runbooks | 503/timeouts contra servidor local, dato corrupto, kill real a mitad; tiempos en `docs/runbooks/` |
| CI | ✅ 5 trabajos | Puertas + contrato vivo + build Docker + `pip-audit` + vigilancia diaria |
| Proyecto dbt `transform/` | ❌ No existe todavía | Fase 2 |
| Tests de producto `tests/` | ✅ 76 tests + 1 contrato vivo | Unitarios + integración OP-01 + idempotencia + incidentes + E/S atómica + alertas de salud |
| Power BI/PBIP | ❌ No existe todavía | Fase 4 |
| Configuración y entorno bloqueado | ✅ Mínimo | `pyproject.toml`, `uv.lock`, `.python-version`, `config/fx_sources.yml` |
| CI | ✅ GitHub Actions | Mismas puertas locales, lock congelado y control de artefactos |
| Repositorio Git | ✅ Público y sincronizado | `davidperezvelasco/airport-fx-data-platform`, rama `main` |

El ZIP externo completo sigue sin aplicarse. Se revisaron sus tres piezas de
OP-01 y se incorporó una versión corregida: exige `expand=providers`, no infiere
proveedor, separa fecha solicitada/efectiva, exige `rate_type`, rechaza blended y
valida cobertura exacta. IPF de producto,
dbt y el resto del esqueleto externo no se dan por entregados.

## 2. Decisiones cerradas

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

## 3. Supuestos que deben permanecer visibles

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

## 4. Pendientes antes de completar OP-01

El entorno ya arranca y OP-01 carga de verdad. Queda:

- guardar un snapshot versionado de `/v2/providers` para enriquecer
  `rate_type` (el contrato vivo y el modo ejemplo ya funcionan);
- obtener un XLS real de AENA y verificar su estructura;
- descubrir y congelar los ids, variables y unidades reales de
  FRONTUR/EGATUR y ETR/FAMILITUR;
- confirmar si las 9 divisas aprobadas son el catálogo final del MVP;
- verificar los códigos autonómicos de `holidays` contra fuente oficial.

Dataestur, OpenSky, Ollama, DeepSeek, AWS y el dataset AML no bloquean el MVP.

## 5. Primera secuencia de trabajo

1. Ejecutar `uv sync --group dev` y las puertas del README.
2. Guardar y validar un snapshot pequeño de `/v2/providers`.
3. Añadir cliente HTTP con timeout/reintentos, sin escritura todavía.
4. Conectar salida Parquet con la E/S atómica y probar un rango pequeño.
5. Ejecutar una prueba de contrato de red separada de los tests unitarios.
6. Solo entonces iniciar backfill por proveedor y rango.

## 6. Definición de “hecho” para OP-01

- Catálogo explícito y versionado; no inferido automáticamente del endpoint.
- Respuesta con todas las divisas solicitadas o fallo ruidoso.
- Política versionada: ECB cuando cubre; proveedor único aprobado por cada
  exótica. El proveedor, su fecha y `rate_type` quedan en el linaje.
- Blended prohibido para volatilidad y margen; solo fallback `VALUATION_ONLY`
  explícito si no existe una fuente única adecuada.
- `rate_type: null` se rechaza. Los spreads solo se comparan dentro de una misma
  `reference_family`; una referencia informativa no es margen contable real.
- Una reejecución produce el mismo estado lógico y no duplica filas.
- Una interrupción no deja una partición parcialmente visible.
- Tests unitarios sin red y una prueba de contrato de red separada.
- Explicación en código/bitácora de v1 frente a v2, mezcla de proveedores,
  calendario de observaciones y por qué no se calcula volatilidad sobre una
  serie rellenada a días naturales.

## 7. Qué podría estar mal sin dar error

- La API responde 200 pero omite una divisa.
- Un tipo blended cambia de proveedor y crea una falsa variación.
- Un blended contiene proveedores con fechas y tipos de tasa distintos, pero se
  guarda como si fuera una observación homogénea del día consultado.
- Una petición filtrada omite `expand=providers` y el código infiere la fuente.
- Una tasa del viernes se particiona como domingo porque se usa la fecha pedida.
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
- Un RAG cita un artículo existente que no respalda la respuesta.

Estas posibilidades deben transformarse en tests, métricas o controles de
reconciliación a medida que se implemente cada fase.

## 8. Verificación de esta instantánea

Entorno reproducido con Python 3.12 y `uv.lock`. Resultado actual: **76 tests
de producto** (+1 contrato vivo con red), `ruff` limpio, documentación
válida y prueba numérica de diseño **23/23**. HTTP, persistencia Parquet,
CLI, salud y drills implementados y verificados el 2026-12-12, con
backfill vivo de 365 días (738 particiones, 2268 filas) y RTO/RPO
medidos por escenario en `docs/runbooks/`.
