# 02 — Arquitectura

## 1. Vista general

```
┌─────────────────────────────────────────────────────────────────────┐
│  FUENTES EXTERNAS                                                   │
│  Frankfurter v2 (ECB o proveedor único) · INE FRONTUR/EGATUR (entrada)│
│  ETR mensual + Eurostat anual (emisor) · AENA (pasajeros totales, xls)│
│  Festivos (holidays + semillas)   Dataestur (gasto, clima)           │
│  BOE/EUR-Lex (normativa)   [Eurostat avia_paoc · OpenSky, opcional]  │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  descarga + hash
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  📦 RAW      data/raw/<fuente>/ingested_at=<UTC>/<sha>.<json|xlsx>   │
│  Bytes exactos e inmutables: permite replay sin volver a la fuente   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  Python + validación de contrato
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  🥉 BRONZE   datos fuente normalizados + metadatos, Parquet tipado   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  dbt-core sobre DuckDB
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  🥈 SILVER   una tabla por fuente. Tipada, deduplicada,             │
│              códigos ISO, revisiones resueltas.                      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  🧩 RECONSTRUCCIÓN — IPF  (OP-20)                                    │
│  FRONTUR mensual + semilla EGATUR anual agrupada                      │
│  → conjunta estimada → aeropuerto con tráfico total AENA como proxy   │
│  Las marginales oficiales se cumplen dentro de tolerancia registrada │
└───────────────────────────────┬─────────────────────────────────────┘
                    ┌───────────┴────────────┐
                    ▼                        ▼
     ┌──────────────────────────┐   ┌─────────────────────────┐
     │  🎲 SIMULADOR (Python)   │   │  Calibración: perfiles  │
     │  agregados → transacc.   │◀──│  diarios, horarios,     │
     │  reproducible (seed)     │   │  importes, propensión   │
     └───────────┬──────────────┘   └─────────────────────────┘
                 │  validación: reagregado ≈ INE (tolerancia declarada)
                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│  🥇 GOLD     esquema en estrella                                     │
│  fct_transacciones · fct_flujos_diarios · fct_saldo_diario           │
│  dim_fecha · dim_oficina · dim_divisa · dim_pais · dim_cliente        │
└──────┬───────────────────┬───────────────────┬──────────────────────┘
       │                   │                   │
       ▼                   ▼                   ▼
┌─────────────┐   ┌─────────────────┐   ┌──────────────────────────┐
│  Power BI   │   │  Forecast +     │   │  AML: reglas + IF + grafo│
│  (Import)   │   │  newsvendor     │   │  + SHAP                  │
└─────────────┘   └─────────────────┘   └──────────────────────────┘

           ┌──────────────────────────────────────┐
           │  RAG normativo (pipeline aparte)     │
           │  BOE/EUR-Lex → chunks → híbrido      │
           │  → LLM local → evals (RAGAS)         │
           └──────────────────────────────────────┘

  Todo orquestado por Dagster (assets particionados, checks, schedules)
  Todo versionado en git · CI diaria en GitHub Actions
```

## 2. Principios de diseño

Cinco reglas que resuelven la mayoría de las discusiones de diseño antes de que
ocurran:

1. **El dato crudo es sagrado.** Raw no se toca. Todo lo demás es
   reconstruible.
2. **Una transformación, un sitio.** Toda la lógica de negocio vive en dbt.
   Ni en Power Query, ni en el notebook, ni en el script de ingesta.
3. **Todo proceso es una función de una fecha.** Sin excepciones. Es lo que hace
   el backfill trivial.
4. **Fallar ruidosamente.** Un pipeline rojo es barato; un dato silenciosamente
   erróneo, no.
5. **Local primero, cloud documentado.** Cero coste, con la traducción a AWS
   escrita y defendible.

## 3. Decisiones de arquitectura (ADR)

Formato corto: contexto → decisión → alternativas descartadas → consecuencias.

Las secciones aparecen en el orden en que se tomaron las decisiones, no en orden
numérico. Un ADR **no se reordena ni se reescribe**: si una decisión cambia, se
añade uno nuevo que reemplaza al anterior y el viejo queda marcado.

| # | Decisión | Fecha | Estado |
|---|---|---|---|
| 001 | DuckDB como motor analítico | 2026-08-19 | Aceptado |
| 002 | dbt-core para las transformaciones | 2026-08-19 | Aceptado |
| 003 | Dagster como orquestador | 2026-08-19 | Aceptado |
| 004 | Polars para la ingesta | 2026-08-19 | Aceptado |
| 005 | Datos transaccionales sintéticos, calibrados y validados | 2026-08-19 | Aceptado |
| 006 | Power BI en modo Import sobre gold | 2026-08-19 | Aceptado |
| 007 | Local primero, AWS documentado | 2026-08-19 | Aceptado |
| 008 | Reconstruir la conjunta país × aeropuerto con IPF | 2026-08-19 | Aceptado |
| 009 | AENA como fuente de tráfico aéreo, no Dataestur | 2026-08-19 | Aceptado |
| 010 | Inventario bidireccional: compra y venta de divisa | 2026-08-24 | Aceptado |
| 011 | Una serie de referencia homogénea por divisa | 2026-08-24 | Aceptado |
| 012 | Parquet sin formato de tabla: una partición, un fichero | 2026-08-27 | Aceptado |
| 013 | Todos los modelos dbt son `table` | 2026-08-27 | Aceptado |
| 014 | OP-01 valida en dos modos: diario y backfill | 2026-08-27 | Aceptado |
| 015 | Granos reales de EGATUR, ETR y AENA | 2026-09-05 | Aceptado; precisa 008–010 |
| 016 | Landing raw inmutable antes de bronze | 2026-09-05 | Aceptado |

**Cuándo se escribe uno nuevo:** cuando una decisión aparece dos veces en la
bitácora, se promueve a ADR y se añade **al final**, sin tocar los anteriores.

---

### ADR-001 · DuckDB como motor analítico

**Contexto.** Necesitamos ejecutar SQL sobre parquet, con volúmenes de decenas de
millones de filas, sin coste y sin servidor.

**Decisión.** **DuckDB**, con los parquet en disco como almacenamiento y un
fichero `.duckdb` para las tablas materializadas.

**Alternativas descartadas.**
- *PostgreSQL*: excelente base transaccional, pero orientada a filas. Para
  agregaciones sobre millones de filas es un orden de magnitud más lenta y hay
  que gestionar el servidor.
- *Spark local*: la JVM y la complejidad de configuración no se justifican por
  debajo de ~100 GB. Añadirlo aquí sería *resume-driven development*.
- *pandas en memoria*: no escala, y sobre todo **no te hace escribir SQL**, que
  es la habilidad que se evalúa.

**Consecuencias.**
- ✅ Es un buen análogo conceptual de **Athena**: SQL analítico sobre parquet y
  poda por particiones. Cambian dialecto, catálogo, concurrencia, seguridad y
  coste; esas diferencias se prueban antes de una migración.
- ✅ Se integra con dbt (`dbt-duckdb`), con Polars y con Power BI (ODBC).
- ⚠️ Un solo proceso escritor a la vez. Irrelevante aquí; conviene saberlo.

---

### ADR-002 · dbt-core para las transformaciones

**Contexto.** Hay que transformar bronze → silver → gold de forma versionable,
testeable y con dependencias explícitas.

**Decisión.** **dbt-core** (la versión open source, gratis) sobre DuckDB.

**Alternativas descartadas.**
- *Scripts Python con SQL en strings*: sin linaje, sin tests, sin documentación,
  orden de ejecución a mano.
- *SQLMesh*: técnicamente superior en algunos aspectos (gestión de estado, plan
  de cambios), pero dbt es **el estándar del mercado** y lo que sale en las
  ofertas de empleo. Aquí eso pesa más que la elegancia.

**Consecuencias.**
- ✅ Linaje automático, tests declarativos, documentación navegable gratis.
- ✅ La habilidad se transfiere íntegra a dbt sobre Redshift/Snowflake/BigQuery.
- ⚠️ Obliga a la disciplina de `ref()`. Es una consecuencia buena.

---

### ADR-003 · Dagster como orquestador

**Contexto.** Necesitamos ejecución programada, particiones diarias/mensuales,
backfill sobre rangos, reintentos y visibilidad del estado.

**Decisión.** **Dagster**, modelando el pipeline como **activos particionados**.

**Alternativas descartadas.**
- *cron + scripts*: sin estado, sin backfill, sin reintentos, sin visibilidad.
  Vale para empezar el día 1; no para el proyecto final.
- *Airflow*: es lo más demandado en ofertas. Su modelo de particiones es menos
  directo (hay que razonar en `data_interval` y `catchup`) y el desarrollo local
  es más pesado. **Cuidado con el argumento caducado:** `execution_date` está
  deprecado desde Airflow 2.2 en favor de `logical_date` / `data_interval_start`,
  y Airflow 3 trae el backfill como operación de primera clase. Criticar a
  Airflow por `execution_date` en 2026 delata que no se ha mirado desde hace años. **Mitigación:** documentar la traducción a Airflow en este mismo
  documento (sección 7).
- *Prefect*: buena herramienta, menos tracción en ofertas de empleo españolas.

**Consecuencias.**
- ✅ Backfill por rango con un botón, y estado por partición.
- ✅ *Asset checks* → los tests de calidad viven junto al dato.
- ⚠️ Vocabulario propio (assets, resources, IO managers) que hay que aprender.

---

### ADR-004 · Polars para la ingesta

**Contexto.** Leer respuestas de API y ficheros xlsx, normalizarlos ligeramente y
escribir parquet.

**Decisión.** **Polars**.

**Alternativas descartadas.**
- *pandas*: perfectamente válido y más conocido. **A esta escala —unos MB de
  JSON y unos xlsx— la diferencia de rendimiento es irrelevante, y decir lo
  contrario sería un argumento falso.** Se elige Polars por dos razones honestas:
  su API **obliga a ser explícito** con los tipos y las transformaciones, lo que
  evita la clase de bugs sutiles de inferencia de pandas, y es la herramienta que
  se quiere aprender. Querer aprender algo es una razón legítima cuando se declara.

**Consecuencias.**
- ✅ Lectura/escritura de parquet nativa y rápida.
- ✅ Se integra con Pandera (`pandera.polars`).
- ⚠️ Para xlsx usa `calamine`, con `fastexcel`. Pero **AENA publica `.xls`
  antiguo**, que ese camino no cubre: hace falta `xlrd`, y es ahí donde va a doler.
- ⚠️ Menos respuestas en StackOverflow que pandas. Su documentación es buena.

---

### ADR-005 · Datos transaccionales sintéticos, calibrados y validados

**Contexto — el problema real del proyecto.** Lo público es agregado y mezcla
periodicidades: FRONTUR y AENA son mensuales; EGATUR 24746 y la mezcla de país
de destino de Eurostat son anuales. Incluso la serie mensual más larga tiene ~130
observaciones por serie. **Con eso no se entrena un forecast diario ni se hace
detección de anomalías transaccional.** Y no existe —ni existirá— ninguna fuente
pública de transacciones individuales de cambio de divisa.

**Decisión.** Construir un **simulador de transacciones** que desagrega los
agregados oficiales reales a nivel de transacción individual, y **validarlo**
demostrando que al reagregar reproduce las cifras oficiales dentro de una
tolerancia declarada.

**Alternativas descartadas.**
- *Quedarse en mensual*: elimina el forecast diario, el análisis horario y todo
  el proyecto de AML. Reduce el alcance a un dashboard descriptivo.
- *Usar un dataset de Kaggle sin relación con el dominio*: rompe la coherencia
  del proyecto, que es su mayor virtud.
- *Datos puramente aleatorios*: no reproducen la estacionalidad ni las
  correlaciones, así que el forecast no tendría nada que aprender y los
  resultados no significarían nada.

**Consecuencias.**
- ✅ Datos diarios y transaccionales → habilita las fases 4 a 6.
- ✅ Una sola base alimenta forecasting **y** AML.
- ✅ Construir y validar un simulador es en sí una habilidad seria: es lo que
  hicieron los autores de los datasets académicos de AML, precisamente porque los
  datos reales no son accesibles.
- ⚠️ **Riesgo de circularidad**: si el simulador genera la demanda con la misma
  fórmula que el modelo intenta aprender, el forecast acierta por construcción y
  el resultado no vale nada. **Mitigación obligatoria**, detallada en
  [`06-simulador.md`](06-simulador.md#7-evitar-la-circularidad): ruido con
  estructura no trivial, efectos que el modelo no ve, y régimen de datos de test
  fuera de la calibración.
- ⚠️ **Obligación de honestidad**: declarado en la primera pantalla del README y
  en el propio dashboard.

---

### ADR-010 · Inventario bidireccional: compra y venta de divisa

**Contexto.** Para la oficina, un turista extranjero que entrega GBP y recibe
EUR es una **compra de divisa**: sube el stock de GBP. Un residente que viaja al
Reino Unido y compra GBP es una **venta de divisa**: baja el stock de GBP. Si se
mezclan ambos movimientos bajo la palabra «demanda», el sistema puede recomendar
inventario en la dirección contraria sin lanzar ningún error.

**Decisión.** Modelar y validar por separado:

- `COMPRA_DIVISA`: entradas orgánicas de divisa, aproximadas con
  FRONTUR/EGATUR;
- `VENTA_DIVISA`: salidas de stock, aproximadas con ETR/FAMILITUR;
- reposiciones y retiradas de tesorería, como movimientos distintos;
- saldo, como ecuación que reconcilia las cuatro clases de movimiento.

El modelo cerrado de *newsvendor* será un **baseline didáctico**. La política
final se evaluará con simulación temporal, porque las entradas orgánicas, las
salidas, los plazos de reposición y los límites de caja interactúan.

**Alternativas descartadas.** Usar solo FRONTUR confunde oferta orgánica con
demanda de venta; usar solo ETR ignora que las compras a turistas también
reponen stock; compensar ambos agregados antes de simular oculta el orden
intradiario y puede ocultar rupturas.

**Consecuencias.** Hay dos calibraciones y dos incertidumbres. El dashboard debe
mostrar ambos flujos y el neto, pero nunca usar solo el neto para medir servicio.
La tabla exacta de ETR/FAMILITUR se descubre y congela antes del backfill.

---

### ADR-011 · Una serie de referencia homogénea por divisa

**Contexto.** El valor blended de Frankfurter puede combinar decenas de bancos,
fechas de observación antiguas y tipos de tasa económicamente distintos. Guardar
la lista de proveedores aporta linaje, pero no convierte la mezcla en una serie
válida para volatilidad o comparación de margen.

**Decisión.** Frankfurter v2 es la interfaz, no la fuente económica única. Se
usa ECB para las divisas que cubre y un proveedor único, aprobado y versionado
por cada exótica. El blended queda fuera de cálculos de riesgo y margen; solo
puede entrar como fallback de valoración marcado.

**Consecuencias.** El catálogo operativo contiene proveedor, `rate_type`,
vigencia y antigüedad máxima por divisa. Cambiar de proveedor es una migración de
serie con análisis de solapamiento, no un fallback automático.

La petición exige simultáneamente `providers=<key>` y `expand=providers`: el
filtro selecciona la fuente, mientras que la expansión aporta la evidencia para
demostrarlo. Se guardan `fecha_solicitada` y `fecha_efectiva`; esta última define
el grano. Cada proveedor conserva su calendario real y las observaciones se
deduplican por fecha efectiva, no mediante un flag global de días hábiles BCE.

---

### ADR-008 · Reconstruir la conjunta país × aeropuerto con IPF

**Contexto.** El simulador necesita saber cuántos turistas de cada país entran
por cada aeropuerto. **Ninguna fuente pública lo publica** (verificado el
19-08-2026): FRONTUR agrupa todo el transporte aéreo en un único valor de «vía de
acceso». Lo que sí existe son las marginales (turistas por país, turistas por
CCAA), la conjunta parcial de **gasto** por CCAA × país (EGATUR 24746) y los
pasajeros por aeropuerto de AENA.

**Decisión.** Reconstruir la conjunta con **IPF (Iterative Proportional
Fitting)**, usando EGATUR como semilla y las marginales de FRONTUR como
restricciones, y repartir después CCAA → aeropuerto con la cuota de AENA.

**Alternativas descartadas.**
- *Reparto proporcional simple* (cada país se reparte entre aeropuertos según el
  peso del aeropuerto): ignora que cada nacionalidad tiene su patrón territorial
  —los británicos no se distribuyen como los franceses— y desperdicia la tabla
  EGATUR, que es un dato oficial.
- *Reducir el alcance a nivel CCAA*: elimina el problema de tesorería por oficina,
  que es el núcleo del proyecto.
- *Inventar la distribución*: descartado por razones obvias.

**Consecuencias.**
- ✅ Las marginales oficiales se cumplen dentro de la tolerancia definida; solo se estima la
  estructura interna.
- ✅ Aporta una técnica poco frecuente en portfolios y muy defendible en
  entrevista.
- ⚠️ **Es el cuello de botella del proyecto**: depende de tres fuentes y todo lo
  posterior cuelga de él.
- ⚠️ Introduce **tres supuestos** que hay que declarar en el README. Detallados en
  [`06-simulador §3.0`](06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf).
- ⚠️ Las marginales oficiales rara vez cuadran entre sí (encuestas distintas). El
  reescalado es necesario y **la magnitud del ajuste debe registrarse**.

---

### ADR-009 · AENA como fuente de tráfico aéreo, no Dataestur

**Contexto.** Hacen falta pasajeros por aeropuerto y mes para repartir la CCAA
entre sus aeropuertos.

**Decisión.** **AENA**, informes mensuales en **XLS**, sin registro.

**Alternativas descartadas.**
- *Dataestur*: sus informes de transporte aéreo son **PDF**, proceden de
  **ForwardKeys** y son una **muestra**, no el tráfico total. Usar una muestra de
  un proveedor privado como si fuera el universo sería un error de fondo.
- *Eurostat `avia_par_es`*: sería la mejor fuente (da la ruta), pero dio *timeout*
  en dos intentos independientes con la API de consulta. Queda como opcional por
  descarga masiva.

**Consecuencias.**
- ✅ Fuente oficial, abierta, con serie histórica.
- ⚠️ **El parseo del XLS es trabajo real**: cabeceras en dos niveles, totales
  intercalados, notas al pie. Medio día presupuestado.
- ✅ **Control cruzado gratis**: Eurostat `avia_paoc` (✅ verificado, rápido) da
  el total nacional. Si la suma de AENA se desvía, hay un bug de parseo.

---

### ADR-006 · Power BI en modo Import sobre gold

**Contexto.** Hay que construir la capa de visualización y el usuario está
aprendiendo Power BI.

**Decisión.** **Power BI Desktop en modo Import**, leyendo los parquet de `gold/`
desde carpeta, con **cero transformación en Power Query**.

**Alternativas descartadas.**
- *DirectQuery sobre DuckDB*: **no existe.** Power BI solo admite DirectQuery
  sobre conectores certificados, y DuckDB se conecta por ODBC genérico, que es
  **solo Import**. No había decisión que tomar; se deja escrito para no volver a
  plantearla.
- *Streamlit*: útil como complemento para exponer el modelo, pero no sustituye a
  Power BI, que es el estándar en la empresa española y lo que aparece en las
  ofertas.

**Consecuencias.**
- ✅ Rendimiento excelente (VertiPaq en memoria).
- ✅ Toda la lógica queda en dbt: versionada, testeada, reutilizable desde Python.
- ⚠️ Requiere refresco explícito. Aceptable en batch diario.

---

### ADR-007 · Local primero, AWS documentado

**Contexto.** El objetivo profesional apunta a un stack AWS (S3, Redshift, EMR,
Athena, Glue), pero el presupuesto es **0 €**.

**Decisión.** Construir todo en local **con la forma de AWS**, y documentar la
equivalencia pieza por pieza (sección 8). Opcionalmente, validar con
**LocalStack** en Docker.

**Alternativas descartadas.**
- *Desplegar en AWS de verdad*: riesgo de factura sorpresa (Redshift no tiene
  capa gratuita real; un clúster olvidado son cientos de euros).
- *Ignorar AWS*: desperdicia la alineación con el objetivo.

**Consecuencias.**
- ✅ Coste cero, y **el fichero es el mismo**: parquet particionado es parquet
  particionado, esté en `data/` o en `s3://`. El **sistema de escritura no lo
  es**, y esa diferencia es justo lo que hay que aprender antes de migrar: S3 no
  tiene directorios ni renombrado, así que "sobrescribir la partición" son varias
  operaciones y un lector puede verla a medias. Aquí se sostiene porque **una
  partición es un solo fichero** (ADR-012) y un `PutObject` basta.
- ✅ En entrevista se defiende mejor «entiendo el modelo de coste de Athena y por
  eso particiono así» que una demo desplegada sin criterio.
- ⚠️ No tendrás experiencia con la consola de AWS. Se compensa con LocalStack y,
  si acaso, con una certificación teórica.

---

### ADR-012 · Parquet sin formato de tabla: una partición, un fichero

**Contexto.** El almacenamiento son parquet particionados en carpetas
`clave=valor`. Publicar una partición de forma segura exige que la sustitución
sea atómica, y el sistema de ficheros solo garantiza atomicidad al renombrar
**un fichero**, nunca un directorio ni un conjunto.

**Decisión.** **Cada partición contiene exactamente un parquet** (`data.parquet`),
y se publica con temporal único + `fsync` + `os.replace`. No se adopta Iceberg,
Delta ni Hudi.

**Alternativas descartadas.**
- *Varios ficheros por partición*: es lo que hace cualquier motor distribuido, y
  entonces la publicación deja de ser atómica: un lector puede ver la partición a
  medias. Requeriría un formato de tabla.
- *Delta Lake o Iceberg*: resuelven exactamente ese problema con un manifiesto
  transaccional, y además dan viaje en el tiempo y evolución de esquema. A este
  volumen añaden dependencias y conceptos sin resolver ningún problema que
  tengamos, **pero hay que saber decir por qué no se usan**, que es distinto de
  no conocerlos.

**Consecuencias.**
- ✅ La publicación es atómica con la primitiva más simple que existe.
- ✅ Cuando esto viva en S3, un solo `PutObject` sigue siendo la publicación, pese
  a que S3 no tenga renombrado.
- ⚠️ Es una restricción real: si una partición dejara de caber en un fichero
  razonable, esta decisión se reemplaza por un formato de tabla, no se parchea.
- ⚠️ No se cubre la evolución retroactiva de esquema: si el esquema cambia a
  mitad del histórico, las particiones viejas conservan el suyo y hay que
  reprocesar. Es justo el problema que Iceberg resuelve.

---

### ADR-013 · Todos los modelos dbt son `table`

**Contexto.** dbt ofrece `view`, `table`, `ephemeral`, `incremental` y
`snapshot`. `incremental` es la materialización que más aparece en ofertas y
también la primera causa de pérdida de idempotencia.

**Decisión.** **Todos los modelos son `table`**, salvo justificación escrita en
el propio modelo. Recalcular todo tarda segundos en DuckDB.

**Alternativas descartadas.**
- *`incremental`*: sin `unique_key`, o con un `is_incremental()` mal filtrado,
  duplica en silencio. El volumen no justifica asumir ese riesgo.

**Consecuencias.**
- ✅ Idempotencia gratis: `CREATE OR REPLACE` en cada ejecución.
- ⚠️ La repregunta obligada en entrevista es «¿y con 500 millones de filas?».
  Hay que poder responderla, así que el roadmap incluye **un** modelo incremental
  como ejercicio deliberado, con su trampa reproducida y arreglada.

---

### ADR-014 · OP-01 valida en dos modos: diario y backfill

**Contexto.** OP-01 tiene dos formas de petición: un día (ingesta diaria) y un
rango (`from`/`to`, obligatorio para el backfill de ~2.500 días). El guardián
semántico se escribió solo para la primera, y por eso rechazaba cualquier
respuesta de rango: cada divisa aparecía repetida —una vez por día— y se
descartaba como duplicado, y toda observación de más de unos días se rechazaba
como «dato rancio».

**Decisión.** `validar_respuesta` recibe un **modo explícito**:

| | `INGESTA_DIARIA` | `BACKFILL` |
|---|---|---|
| Clave de unicidad | `divisa` | `(fecha_efectiva, divisa)` |
| Cobertura | el conjunto pedido, exacto | el conjunto pedido **en cada día publicado** |
| Rango | no admitido | obligatorio; toda `fecha_efectiva` debe caer dentro |
| Frescura | se comprueba | **no** se comprueba |

**Alternativas descartadas.**
- *Un solo modo de rango, y el día como rango de un día*: menos código, pero se
  pierde la comprobación de frescura como caso propio, que es la que detecta que
  una fuente ha dejado de publicar.
- *Un solo modo diario, con backfill día a día*: ~2.500 peticiones evitables y
  contradice el contrato de la fuente.

**Consecuencias.**
- ✅ El backfill queda cubierto por el mismo guardián, no por uno paralelo.
- ✅ La cobertura por día detecta el fallo silencioso que importa: un día que se
  publicó incompleto. Un día **no publicado** simplemente no trae filas, que es lo
  que exige la tabla «falla si» de OP-01.
- ⚠️ Quien llame debe elegir el modo. Es deliberado: elegirlo mal debe ser una
  decisión visible en el código, no un descuido.

---

### ADR-015 · El modelo conserva el grano real de cada fuente

**Contexto.** La documentación trataba EGATUR 24746 como CCAA × país × mes,
ETR como destino extranjero mensual y el XLS abierto de AENA como tráfico
internacional. Las fuentes oficiales no ofrecen esos tres granos.

**Decisión.** EGATUR 24746 es una semilla anual y agrupada; ETR 12497 ancla el
total mensual extranjero y Eurostat `tour_dem_ttw` aporta una mezcla anual de
destinos; AENA aporta pasajeros totales de su red y solo se usa tras filtrar
España. Toda combinación entre esos granos se etiqueta `ESTIMADO` y conserva
las versiones de los agregados de origen.

**Consecuencias.** El IPF sigue siendo útil, pero demuestra reconciliación con
marginales, no observación del interior de la matriz. Las comparaciones incluyen
sensibilidad a la semilla y a la cuota aeroportuaria.

---

### ADR-016 · Landing raw inmutable antes de bronze

**Contexto.** Una fila normalizada de Frankfurter o INE no permite reproducir
el parser si cambia el esquema original. En cambio, un XLS de AENA sí se estaba
tratando como archivo crudo. La palabra bronze tenía dos significados.

**Decisión.** Cada descarga guarda primero sus bytes exactos en
`data/raw/<fuente>/ingested_at=<UTC>/<sha256>.<ext>`. Raw es inmutable. Bronze
es la representación tabular fuente-fiel, tipada y con metadatos técnicos;
silver aplica códigos canónicos, deduplicación y reglas de negocio.

**Consecuencias.** Se puede repetir el parseo sin red, comparar versiones y
auditar revisiones. El coste local es pequeño y la separación se traduce de
forma directa a una zona landing en S3.

---

## 4. Flujo de datos, paso a paso

### Ejecución diaria (05:30 CET)

| # | Paso | Componente | Idempotente |
|---|---|---|---|
| 1 | Descargar tipos de cambio de D-1 | `bronze_tipos_cambio` | ✅ overwrite partición |
| 2 | Refrescar 18 meses de FRONTUR; comprobar si cambió EGATUR anual | `bronze_frontur`, `bronze_egatur` | ✅ por periodo y hash |
| 3 | Refrescar ETR/FAMILITUR cuando cambie una publicación | `bronze_etr` | ✅ snapshot por periodo y hash |
| 4 | Descargar el informe de AENA si hay mes nuevo (control por hash) | `bronze_aena` | ✅ snapshot solo si cambia |
| 5 | Comprobar si Dataestur publicó fichero nuevo (hash) | `bronze_dataestur_*` | ✅ snapshot solo si cambia |
| 6 | Validar esquemas (Pandera) | asset checks | — |
| 7 | `dbt build` (silver + IPF + gold + tests) | dbt | ✅ modelos `table` |
| 7b | **Reconstrucción IPF país × aeropuerto** | `int_turistas_pais_aeropuerto_mes` | ✅ determinista |
| 8 | Materializar simulación de meses con ancla publicada | `sim_transacciones` | ✅ semilla por mes y versión |
| 9 | Recalcular agregados y reconciliar saldos | dbt gold | ✅ |
| 10 | Ejecutar checks de frescura y volumen | asset checks | — |
| 11 | Exportar parquet de `gold/` para Power BI | `export_powerbi` | ✅ |

Si cualquier paso falla, los siguientes **no se ejecutan** (dependencias del
grafo) y el dato antiguo permanece visible en vez de ser sustituido por basura.
Eso es una decisión consciente: **datos viejos y correctos > datos frescos y
erróneos**.

El mes en curso no tiene todavía agregados oficiales: no se genera como si los
tuviera. El dataset histórico solo materializa meses publicados. Una futura demo
operativa puede usar un total mensual pronosticado, pero debe guardarlo como
`ESTIMADO_SIN_ANCLA` y nunca mezclarlo con la validación histórica.

### Semanal (domingo)

- Reentrenamiento del forecast y backtesting completo.
- `dbt snapshot` para las SCD 2.
- Regeneración de `dbt docs`.

## 5. Estructura del repositorio

```
fx-aeropuertos/
├── README.md
├── pyproject.toml
├── docs/                        ← esta documentación
├── data/                        ← en .gitignore, salvo semillas
│   ├── bronze/
│   ├── silver/                  ← materializado en DuckDB
│   ├── gold/
│   └── fx.duckdb
├── src/fx/
│   ├── ingest/                  ← un módulo por fuente
│   │   ├── frankfurter.py
│   │   ├── ine.py
│   │   └── dataestur.py
│   ├── schemas/                 ← contratos Pandera
│   ├── sim/                     ← simulador
│   │   ├── calibrate.py
│   │   ├── generate.py
│   │   └── validate.py
│   ├── forecast/
│   ├── aml/
│   ├── rag/
│   └── definitions.py           ← punto de entrada de Dagster
├── transform/                   ← proyecto dbt
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/             ← silver
│   │   ├── marts/               ← gold
│   │   └── sources.yml
│   ├── snapshots/
│   ├── macros/
│   └── tests/
├── notebooks/                   ← exploración y validación (numerados)
├── powerbi/
│   └── fx_aeropuertos.pbix
└── .github/workflows/
    ├── ci.yml                   ← lint + tests en cada push
    └── daily.yml                ← ejecución diaria
```

> 💡 **Por qué `src/fx/` y no scripts sueltos**
> Un paquete instalable (`pip install -e .`) hace que los imports funcionen igual
> desde el notebook, desde los tests y desde Dagster. Los scripts sueltos con
> `sys.path.append("..")` son el origen de la mitad de los "en mi máquina
> funciona".

## 6. Contratos entre componentes

| Productor | Consumidor | Contrato | Garantía |
|---|---|---|---|
| Ingesta | Bronze | Esquema Pandera por fuente | Estructura y tipos validados |
| Bronze | dbt silver | `sources.yml` con tests y freshness | Frescura declarada |
| dbt silver | **IPF (OP-20)** | Marginales FRONTUR + semilla EGATUR + cuota AENA | Marginales consistentes o reescaladas con registro |
| **IPF** | Simulador | `int_turistas_pais_aeropuerto_mes` | Cada marginal dentro de tolerancia 0,01 %, sin nulos |
| ETR/FAMILITUR silver | Simulador | Viajes de residentes por destino/periodo, con unidad y versión | Ancla exclusiva de `VENTA_DIVISA`; desagregación marcada como estimada |
| Simulador | dbt gold | Eventos con `sentido` y unidades de divisa | Compras y ventas reconciliadas por separado |
| dbt gold | Power BI | [`05-modelo-de-datos.md`](05-modelo-de-datos.md) §gold | Columnas y grano estables |
| dbt gold | Forecast | `fct_flujos_diarios` | Serie continua, sin huecos y sentidos separados |
| dbt gold | AML | `fct_transacciones` | Grano transaccional, con `cliente_sk` |

**Regla:** cambiar un contrato requiere su propio commit, con la actualización de
la doc en el mismo commit. Si el código y la spec divergen, el proyecto ha dejado
de ser fiable.

## 7. Traducción a Airflow (para la entrevista)

| Dagster | Airflow |
|---|---|
| `@asset` con `DailyPartitionsDefinition` | Task en un DAG con `schedule='@daily'`, `catchup=True` |
| Clave de partición | `{{ ds }}` / `logical_date` |
| Backfill por rango en la UI | `airflow dags backfill -s ... -e ...` |
| Dependencia entre assets (implícita por `deps`) | `>>` entre tareas, o `Dataset` (Airflow ≥ 2.4) |
| `AssetCheck` | Task de validación aguas abajo, o un operador de calidad |
| `FreshnessPolicy` | SLA + callback |

La idea central es idéntica: **la unidad de trabajo se parametriza por la fecha
lógica, no por "hoy"**.

## 8. Equivalencia con AWS

Esta tabla es un entregable del proyecto: va en el README y se explica en la
entrevista.

| Aquí (local, 0 €) | AWS | Notas |
|---|---|---|
| `data/bronze/**` parquet particionado Hive | **S3** con rutas equivalentes | El formato se transfiere; hay que validar catálogo, permisos, cifrado y consistencia operativa |
| DuckDB leyendo parquet con SQL | **Athena** | Mismo modelo mental. Athena cobra por byte escaneado → por eso particionamos |
| Catálogo implícito de DuckDB | **AWS Glue Data Catalog** + Crawler | ⚠️ No es simétrico: DuckDB **no tiene catálogo**, infiere el esquema al leer (*schema-on-read*). En AWS el catálogo es obligatorio, y que se desincronice —particiones escritas y no registradas— es la causa número uno de "Athena devuelve 0 filas" |
| dbt-duckdb | **dbt-athena** o **dbt-redshift** | El SQL de los modelos apenas cambia |
| Materializaciones `table` de dbt | Tablas en **Redshift** o CTAS en Athena | |
| Validación Pandera | **AWS Glue Data Quality** (reglas DQDL) o Deequ | |
| Dagster local | **MWAA** (Airflow gestionado), **Step Functions** o Dagster+ | |
| Scripts de ingesta Python | **AWS Lambda** (si < 15 min) o **Glue Python Shell** | |
| Ficheros parquet de gold | Origen de **QuickSight** o de Power BI vía ODBC | |
| Ollama local para el RAG | **Amazon Bedrock** | |
| ChromaDB | **OpenSearch Serverless** con k-NN, o pgvector en RDS | |
| Secretos en `.env` | **AWS Secrets Manager** / SSM Parameter Store | |

**Cómo se cuenta esto:**

> 🎯 **Entrevista**
> «Lo construí en local con el mismo modelo mental que un lakehouse en AWS:
> particionado Hive equivale a S3, DuckDB a Athena, dbt es el mismo dbt cambiando
> el adaptador. Lo hice así deliberadamente para poder iterar rápido y sin coste,
> La migración reutiliza los parquet y modelos, pero exige validar IAM, catálogo,
> dialecto SQL, costes, orquestación y observabilidad.
> Y particiono por fecha precisamente porque en Athena se paga por byte escaneado.»

**Si quieres tocar AWS real sin gastar:** *LocalStack* (Community) simula S3,
Lambda y Glue en Docker, gratis. Migra una rama del proyecto a `s3://` con
`boto3` apuntando al endpoint de LocalStack: aprendes la API real de S3 sin
cuenta y sin factura.

---

Siguiente: [`03-stack-y-entorno.md`](03-stack-y-entorno.md)
