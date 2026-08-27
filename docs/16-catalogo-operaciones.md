# 16 — Catálogo de operaciones y flujos

> Cada operación del sistema, descrita de principio a fin **antes** de
> programarla. El objetivo es que no quede nada implícito: cuando empecemos a
> escribir código, cada función ya sabe qué recibe, qué produce, qué garantiza y
> cómo puede fallar.

## Cómo leer este documento

Cada operación tiene la misma ficha:

| Campo | Significado |
|---|---|
| **Entrada** | Qué necesita para ejecutarse |
| **Salida** | Qué produce, y dónde queda |
| **Garantiza** | Qué se puede dar por cierto después (el contrato) |
| **Falla si** | Modos de fallo conocidos y qué hacer |
| **Idempotente** | Si reejecutarla es seguro |
| **Depende de** | Qué debe haber ocurrido antes |

---

## Mapa general

```
                    ┌── OP-01 tipos de cambio ──┐
                    ├── OP-02 FRONTUR ──────────┤
   INGESTA          ├── OP-03 EGATUR ───────────┼──→  BRONZE
                    ├── OP-04 AENA ─────────────┤
                    ├── OP-05 festivos ─────────┤
                    └── OP-06 ETR/FAMILITUR ────┘
                                                      │
   TRANSFORMACIÓN   ┌── OP-10 silver ────────────────┘
                    └── OP-11 dimensiones + snapshots ──→ SILVER / dims
                                                      │
   RECONSTRUCCIÓN   ── OP-20 IPF país × aeropuerto ───┘
                                                      │
   SIMULACIÓN       ┌── OP-30 flujos potenciales ─────┘
                    ├── OP-31 desagregación temporal
                    ├── OP-32 atomización
                    └── OP-33 inyección AML ──────────→ transacciones
                                                      │
   MODELADO         ┌── OP-40 hechos gold ────────────┘
                    ├── OP-41 política de saldos
                    └── OP-42 export Power BI ────────→ GOLD
                                                      │
   ANALÍTICA        ┌── OP-50 forecast ───────────────┘
                    ├── OP-51 política inventario
                    ├── OP-60 detección AML
                    └── OP-70 RAG normativo
```

---

# 1. Ingesta

## OP-01 · Ingesta de tipos de cambio

| | |
|---|---|
| **Entrada** | Fecha (modo `INGESTA_DIARIA`) o rango (modo `BACKFILL`) + `config/fx_sources.yml` + `config/frankfurter_providers.json` |
| **Salida** | `bronze/tipos_cambio/provider=<key>/fecha_efectiva=YYYY-MM-DD/data.parquet` |
| **Garantiza** | Una fila por observación efectiva del proveedor aprobado; fecha solicitada, fecha efectiva, atribución, tipo de tasa y versión de política presentes |
| **Idempotente** | ✅ overwrite de partición con rename atómico |
| **Depende de** | Nada |
| **Modos** | `INGESTA_DIARIA` y `BACKFILL`; ver [ADR-014](02-arquitectura.md#adr-014--op-01-valida-en-dos-modos-diario-y-backfill) |

**Modo de validación (parámetro explícito, no inferido):**

| | `INGESTA_DIARIA` | `BACKFILL` |
|---|---|---|
| Petición | `?date=` | `?from=…&to=` |
| Clave de unicidad | `divisa` | `(fecha_efectiva, divisa)` |
| Cobertura exigida | el conjunto pedido | el conjunto pedido **en cada día publicado** |
| Frescura | se comprueba en días hábiles del proveedor | no aplica |

**Uso de la ingesta diaria:** `INFORMATIONAL_REFERENCE`. Es el destino analítico
por defecto de la serie de referencia; `RISK_PROXY` solo lo declara quien vaya a
calcular volatilidad, y solo para las divisas que lo tengan aprobado.

**Flujo:**

**Vocabulario de uso (cerrado):**

| Uso | Significado |
|---|---|
| `INFORMATIONAL_REFERENCE` | Referencia informativa; no implica precio ejecutable |
| `RISK_PROXY` | Serie metodológicamente apta como proxy de riesgo/volatilidad |
| `VALUATION_ONLY` | Valoración excepcional; nunca riesgo, margen ni benchmark |

`OPERATIVO` no forma parte del contrato. Que una tasa se ingiera operativamente
no significa que sea apta para cualquier cálculo: el parámetro `uso` describe
el **destino analítico** de la fila.

1. Leer y validar el mapa divisa → proveedor. ECB es el primario cuando cubre;
   cada exótica lleva un proveedor único aprobado (por ejemplo, BAM para MAD
   tras perfilar su `transfer rate`). `rate_type: null`, uso no permitido o
   estado distinto de `aprobada` impiden materializar silver de referencia. Un
   estado fuera del vocabulario (`aprobada`, `pendiente_verificar`) aborta la
   carga: excluir una divisa en silencio es peor que no arrancar.
2. Agrupar divisas por proveedor y construir una petición por grupo:
   `GET /v2/rates?from={desde}&to={hasta}&base=EUR&quotes=...&providers={key}&expand=providers`.
3. Llamar con `httpx`, timeout 30 s, reintento con *backoff* exponencial (3 intentos).
4. Parsear el array plano y comprobar que la atribución contiene **solo** el
   proveedor pedido y su fecha real. Tanto `providers=<key>` como
   `expand=providers` son obligatorios: filtrar sin expandir no deja evidencia
   en el JSON. Enriquecer/validar `rate_type` contra un snapshot de
   `/v2/providers` y la configuración aprobada.
5. Separar `fecha_solicitada` de `fecha_efectiva`; exigir que la fecha/tasa
   superior coincidan con `providers[0]`. La frescura se calcula sobre la
   efectiva y **en días hábiles del calendario del proveedor**, no en naturales:
   en naturales, cualquier lunes es un dato de tres días y cualquier puente un
   falso «dato rancio».
6. Añadir `_ingested_at`, `_source_url`, `_source_hash`, `_pipeline_version` y
   `policy_version`.
7. Validar con `TiposCambioBronze` (Pandera, `strict=True`). Los importes viajan
   como `DECIMAL` serializado a texto y `policy_version` como entero: el contrato
   de `04-fuentes` y el código emiten lo mismo.
8. Escribir a `.tmp` y renombrar.

**Falla si:**

| Causa | Acción |
|---|---|
| 429 | Backoff; si persiste, bajar concurrencia |
| Divisa ausente en un día sin publicación | No inventar observación: ese día simplemente no trae filas. La vista de valoración podrá imputar con marca y edad |
| Divisa ausente en un día que **sí** trajo otras divisas | Fallar: el día llegó incompleto, que es el fallo silencioso que buscamos |
| Divisa ausente en todo el rango esperado | Fallar el lote y diagnosticar cobertura/proveedor; no eliminarla del catálogo automáticamente |
| Proveedor, `rate_type` o política cambiados | Fallar. Requiere cambio versionado y análisis de solapamiento |
| `rate_type` nulo o metodología desconocida | Rechazo automático; identificar el proveedor no basta para entender la magnitud |
| `counter rate` u otro tipo comercial usado como benchmark | Rechazar para spread/margen: puede incorporar ya un margen |
| Observación demasiado antigua | Fallar para referencia; no ocultarla asignándole la fecha de consulta |
| Falta `providers` en la respuesta | Fallar: indica que faltó `expand=providers`; nunca inferir la atribución |
| Fecha/tasa superior distinta de `providers[0]` | Fallar: el significado no es inequívoco |
| Respuesta con varios proveedores | Fallar la referencia. El proveedor `BLENDED` solo se admite declarado explícitamente y con uso `VALUATION_ONLY`, y hoy su validador no está implementado, así que se rechaza |
| Esquema inesperado | Fallo ruidoso. Revisar `04-fuentes` y actualizar spec + código juntos |

> ⚠️ **La trampa de esta operación es silenciosa**: si pides una divisa que la
> API o el proveedor no cubren, puede no dar error: simplemente no la devuelve.
> También puede devolver el viernes al pedir domingo. Por eso se comprueban
> cobertura por rango, fecha efectiva, atribución y antigüedad,
> no solo HTTP 200 y forma del JSON.

**Backfill:** la misma función, con `modo=BACKFILL` y el rango pedido, particiona
por fecha efectiva y proveedor. Antes del backfill completo se mide solapamiento y cobertura de cada
serie. Nunca se encadena ECB histórico con blended reciente como si fuese una
sola serie.

---

## OP-02 · Ingesta de FRONTUR

| | |
|---|---|
| **Entrada** | Id de tabla + ventana de meses (por defecto, los últimos **18**) |
| **Salida** | `bronze/frontur/tabla={id}/anio_mes=YYYY-MM/data.parquet` |
| **Garantiza** | Todas las páginas recuperadas; país normalizable a ISO2 |
| **Idempotente** | ✅ overwrite por `anio_mes` |
| **Depende de** | Catálogo de tablas descubierto (OP-02a) |

**Flujo:**

1. `GET /wstempus/js/ES/DATOS_TABLA/{id}?date={desde}:{hasta}&tip=A`
2. **Paginar** con `page=n` hasta que una página devuelva < 500 filas
3. Aplanar la estructura anidada del INE a formato tabular
4. Marcar `es_provisional` según los metadatos
5. Validar y escribir, particionando por `anio_mes`

> ⚠️ **La paginación es el fallo número uno de esta operación.** El límite es de
> **500 resultados por página** y no hay ningún aviso al alcanzarlo. La validación
> incluye una comprobación de coherencia: el número de filas debe ser
> `nº_países × nº_meses`. Si no cuadra, falta una página.

**Ventana móvil de 18 meses + recarga anual en marzo.** El INE revisa los datos
provisionales **en marzo del año siguiente**, así que el peor caso —el dato de
enero— tarda **14 meses** en revisarse. Una ventana de 12 meses no la vería
nunca. De ahí los 18 meses, más una recarga completa programada en marzo.

Recargar 18 meses cada día solo es viable porque la operación es **idempotente**:
reescribe particiones, no acumula filas. Es el ejemplo más claro de por qué la
idempotencia no es purismo — es lo que hace posible el diseño correcto.

### OP-02a · Descubrimiento de tablas

| | |
|---|---|
| **Entrada** | Código de operación (`FRONTUR`, `EGATUR`, `ETR`/`FAMILITUR`) |
| **Salida** | `config/ine_tablas.yml` con los ids y sus nombres |
| **Garantiza** | Los ids usados existen hoy |
| **Idempotente** | ✅ |

Se ejecuta **manualmente** cuando algo cambia, no en cada carga. Su valor es que
el pipeline falle con «la tabla *X* ya no existe» en vez de traer datos de otra
tabla en silencio.

---

## OP-03 · Ingesta de EGATUR (semilla del IPF)

| | |
|---|---|
| **Entrada** | Id de tabla 24746 + ventana de meses |
| **Salida** | `bronze/egatur/anio_mes=YYYY-MM/data.parquet` |
| **Garantiza** | Matriz CCAA × país completa por mes |
| **Idempotente** | ✅ |

Idéntica a OP-02 en mecánica. Se lista aparte porque **su papel es distinto**: es
la **semilla** del IPF, la estructura territorial de cada nacionalidad. Si esta
tabla falla, el IPF pierde su anclaje en datos oficiales y habría que caer a un
reparto proporcional, mucho más pobre.

> ⚠️ **Celdas vacías por secreto estadístico.** El INE suprime valores con muestra
> insuficiente. En el IPF, un cero estructural en la semilla **impide** que esa
> celda reciba masa nunca. Tratamiento: sustituir los vacíos por un valor
> pequeño (*smoothing*) y **declararlo**.

---

## OP-04 · Ingesta de AENA

| | |
|---|---|
| **Entrada** | Un mes |
| **Salida** | `bronze/aena/anio_mes=YYYY-MM/<hash>.xls` |
| **Garantiza** | El fichero original íntegro, sin transformar |
| **Idempotente** | ✅ (control por hash) |

**Flujo:**

1. Resolver la URL del informe del mes (patrón, o listado)
2. Descargar
3. Calcular SHA-256; si ya existe ese hash, no reescribir
4. Guardar **tal cual**. El parseo es de silver, no de bronze

> 💡 **Bronze guarda el binario original.** Cuando el parser falle dentro de seis
> meses —y fallará—, podrás depurarlo contra el fichero exacto que causó el
> problema, sin volver a descargar nada.

> ⚠️ **Pasajeros no significa turistas que llegan.** Antes de usar el XLS se
> documenta si la métrica incluye llegadas, salidas, conexiones o doméstico. La
> cuota de AENA es un proxy para repartir dentro de una CCAA, no una medición de
> nacionalidad ni de turistas.

---

## OP-05 · Calendario de festivos

| | |
|---|---|
| **Entrada** | Rango de años + lista de países emisores |
| **Salida** | `bronze/festivos/anio=YYYY/data.parquet` |
| **Garantiza** | Cobertura completa del rango, sin huecos |
| **Idempotente** | ✅ |

Combina la librería `holidays` (nacionales y autonómicos) con una semilla CSV
versionada para vacaciones escolares británicas y zonas francesas, que son de
alto valor predictivo y no están en la librería.

---

## OP-06 · Ingesta de ETR/FAMILITUR

| | |
|---|---|
| **Entrada** | Id de tabla descubierto + ventana de periodos y periodicidad declarada |
| **Salida** | `bronze/etr/tabla={id}/periodicidad=<mensual|trimestral|anual>/periodo=<valor>/data.parquet` |
| **Garantiza** | Viajes de residentes al extranjero conservando destino, periodo, unidad y provisionalidad cuando existan |
| **Idempotente** | ✅ snapshot por periodo, hash y versión de publicación |
| **Depende de** | Catálogo de tablas descubierto (OP-02a) |

Esta fuente ancla `VENTA_DIVISA`: residentes que necesitan moneda para viajar
fuera de España. Antes de programarla se guardan en `config/ine_tablas.yml` el
id, las variables, las unidades y la fecha de verificación. Si cambia la
estructura, falla; nunca elige otra tabla por parecido de nombre.

> ⚠️ Viajes y gasto no son ventas observadas de efectivo. Son variables de
> exposición para calibrar datos sintéticos. Se usa mensual si el cruce oficial
> lo ofrece; si es trimestral, la desagregación conserva el agregado y queda
> marcada como estimada.

---

# 2. Transformación

## OP-10 · Bronze → Silver

| | |
|---|---|
| **Entrada** | Todo bronze |
| **Salida** | Vistas silver en DuckDB |
| **Garantiza** | Tipado, deduplicado, códigos ISO, revisiones resueltas |
| **Idempotente** | ✅ (vistas de dbt) |
| **Depende de** | Las ingestas requeridas por cada modelo; para el flujo completo, OP-01…06 |

Una tabla silver por fuente. **Sin cruzar fuentes.** Las reglas concretas por
tabla están en [`05-modelo-de-datos §2`](05-modelo-de-datos.md#2-capa-silver-).

**Resolución de revisiones:** cuando hay varios snapshots del mismo periodo, se
conserva el más reciente y se numera en `_version_dato`. Así el análisis de
revisiones sigue siendo posible sin ensuciar la tabla principal.

## OP-11 · Dimensiones y snapshots

| | |
|---|---|
| **Salida** | `dim_fecha`, `dim_oficina`, `dim_divisa`, `dim_pais`, tablas puente |
| **Garantiza** | `dim_fecha` continua sin huecos; SCD 2 con vigencias correctas |
| **Idempotente** | ✅ para las dims; `dbt snapshot` es incremental **por diseño** |

> ⚠️ **`dbt snapshot` es la única pieza no idempotente del sistema, y lo es a
> propósito**: su trabajo es acumular historia. Ejecutarlo dos veces el mismo día
> no duplica (compara contenido), pero ejecutarlo sobre datos que han cambiado
> **sí** crea una versión nueva. Es el comportamiento deseado; conviene saberlo
> para no asustarse.

---

# 3. Reconstrucción

## OP-20 · IPF país × CCAA × mes

| | |
|---|---|
| **Entrada** | Marginales de FRONTUR (país, CCAA) + semilla de EGATUR |
| **Salida** | `int_turistas_pais_aeropuerto_mes` |
| **Garantiza** | Cada marginal dentro de tolerancia 0,01 %; sin negativos ni NaN |
| **Falla si** | No converge en 50 iteraciones, o las marginales son inconsistentes |
| **Idempotente** | ✅ determinista |
| **Depende de** | OP-10 |

**Flujo:**

1. Construir la semilla desde EGATUR (normalizada, con *smoothing* de ceros)
2. Comprobar consistencia de marginales: `Σ país == Σ CCAA` (± tolerancia)
3. Si no cuadran, escalar la marginal CCAA al total de la marginal por país,
   registrar factor y motivo; detenerse si el ajuste supera el umbral acordado
4. Iterar filas ↔ columnas hasta convergencia
5. Repartir CCAA → aeropuerto con la cuota de AENA
6. Validar

> ⚠️ **Las marginales oficiales casi nunca cuadran exactamente** entre sí: son
> estimaciones de encuestas distintas, con errores muestrales distintos. El
> algoritmo no converge si no cuadran. Reescalarlas es correcto —y **registrar
> cuánto has reescalado es obligatorio**: si el ajuste es del 0,3 % es
> irrelevante; si es del 12 %, algo va mal en los datos de entrada y hay que
> investigarlo antes de seguir.

Detalle completo en [`06-simulador §3.0`](06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf).

---

# 4. Simulación

## OP-30 · Flujos potenciales mensuales

| | |
|---|---|
| **Entrada** | IPF receptor + ETR/FAMILITUR emisor + parámetros del simulador |
| **Salida** | `flujo_eur(aeropuerto, país, divisa, sentido, mes)` |
| **Garantiza** | `COMPRA_DIVISA` y `VENTA_DIVISA` separados y reconciliados cada uno con su ancla ± tolerancia |
| **Idempotente** | ✅ determinista |

## OP-31 · Desagregación temporal

| | |
|---|---|
| **Entrada** | Flujos mensuales + perfiles + calendario |
| **Salida** | `flujo_eur(..., sentido, día, hora)` |
| **Garantiza** | **La suma por mes y sentido se conserva exactamente** |
| **Idempotente** | ✅ semilla derivada de la fecha |

> 💡 **La conservación del total mensual es por construcción**, no por suerte: los
> pesos se normalizan dividiendo por su suma. Es lo que hace que el test de
> reconciliación pase siempre que la etapa 1 sea correcta, y por tanto lo que
> permite atribuir un fallo de reconciliación a la etapa correcta.

## OP-32 · Atomización

| | |
|---|---|
| **Entrada** | Flujo por hora y sentido + `dim_divisa` |
| **Salida** | Transacciones individuales |
| **Garantiza** | Importes positivos; denominación mínima respetada; decimales correctos por divisa |
| **Idempotente** | ✅ semilla derivada de la fecha |

> ⚠️ **El redondeo a la denominación mínima hace que la suma de las transacciones
> no coincida exactamente con el flujo objetivo.** Es inevitable y es realista.
> La tolerancia de reconciliación tiene que absorberlo, y el sesgo del redondeo
> debe medirse: si redondeas siempre hacia arriba, introduces una desviación
> sistemática.

## OP-33 · Inyección de patrones AML

| | |
|---|---|
| **Salida** | Transacciones sospechosas + `sim_etiquetas_aml` (**tabla separada**) |
| **Garantiza** | Prevalencia configurada ± tolerancia; etiquetas **fuera** de la tabla de hechos |
| **Idempotente** | ✅ |

> ⚠️ **Generador de aleatoriedad independiente** del de las transacciones
> legítimas. Compartirlo crearía correlaciones espurias que el detector podría
> aprender, inflando su rendimiento de forma artificial.

---

# 5. Modelado

## OP-40 · Hechos gold

| | |
|---|---|
| **Salida** | `fct_transacciones`, `fct_flujos_diarios` |
| **Garantiza** | Sin huérfanos; **`fct_flujos_diarios` con ceros explícitos y ambos sentidos** |
| **Idempotente** | ✅ modelos `table` |

> ⚠️ **La operación crítica aquí es el `CROSS JOIN` que genera los ceros.**
> `fct_flujos_diarios` debe tener una fila por cada combinación
> oficina × divisa × día, con cero donde no hubo actividad. Sin los ceros
> explícitos, el modelo de series temporales ve huecos donde hubo demanda nula y
> aprende algo distinto de la realidad. **Test:** el nº de filas debe ser
> exactamente `días × combinaciones_activas`.

## OP-41 · Política de saldos

| | |
|---|---|
| **Entrada** | Eventos de compra/venta, reposiciones/retiradas y política |
| **Salida** | `fct_saldo_diario` con rupturas y ventas no atendidas |
| **Garantiza** | Saldo nunca negativo; `cierre = apertura + compras + reposiciones − ventas_atendidas − retiradas` |
| **Idempotente** | ✅ |

Es la operación que convierte la predicción en **euros**, y por tanto la que
produce el número del README. La simulación de la política se ejecuta tanto para
la heurística de referencia como para la basada en cuantiles, sobre el mismo
periodo, para que la comparación sea limpia.

## OP-42 · Exportación para Power BI

| | |
|---|---|
| **Salida** | `data/gold/powerbi/*.parquet` |
| **Garantiza** | Esquema estable; sin columnas de alta cardinalidad innecesarias |
| **Idempotente** | ✅ |

> 💡 **Aquí se decide el tamaño del modelo de Power BI.** Excluir
> `transaccion_sk` y los timestamps con precisión de segundo puede reducirlo a la
> mitad. Ver [`07-powerbi §2`](07-powerbi.md#2-conexión-a-los-datos).

---

# 6. Analítica

## OP-50 · Forecast

| | |
|---|---|
| **Entrada** | `fct_flujos_diarios` + variables externas **desfasadas** |
| **Salida** | Distribuciones separadas de compras y ventas por oficina × divisa × día |
| **Garantiza** | Sin fuga temporal; cuantiles ordenados; cobertura verificada |
| **Idempotente** | ✅ con semilla fijada |

**Falla si:** la cobertura empírica se aleja del nominal → el modelo está mal
calibrado y **la política construida encima fallará sistemáticamente**, por muy
bueno que sea el MASE. Es una condición de parada, no un aviso.

## OP-51 · Política de inventario

| | |
|---|---|
| **Entrada** | Cuantiles + costes `h` y `p` |
| **Salida** | Cantidad objetivo + comparativa en euros + frontera de eficiencia |
| **Garantiza** | Respeta denominación mínima y capacidad |

## OP-60 · Detección AML

| | |
|---|---|
| **Salida** | Cola de alertas priorizada, con explicación por alerta |
| **Garantiza** | Cada alerta trae regla disparada y factores SHAP |

## OP-70 · RAG normativo

| | |
|---|---|
| **Salida** | Respuestas con cita verificable + informe de evaluación |
| **Garantiza** | Cita el artículo, o se abstiene explícitamente |

---

# 7. Matriz de dependencias

| Operación | Depende de | Bloquea a |
|---|---|---|
| OP-01 | — | OP-10 |
| OP-02 | OP-02a | OP-10 |
| OP-03 | OP-02a | OP-10, **OP-20** |
| OP-04 | — | OP-10, OP-20 |
| OP-05 | — | OP-11 |
| OP-06 | OP-02a | OP-10, OP-30 |
| OP-10 | OP-01…06 | OP-11, OP-20, OP-30 |
| OP-11 | OP-10 | OP-40 |
| **OP-20** | OP-10 | OP-30 |
| OP-30 | OP-20, OP-06 | OP-31 |
| OP-31 | OP-30 | OP-32 |
| OP-32 | OP-31, OP-11 | OP-33, OP-40 |
| OP-33 | OP-32 | OP-60 |
| OP-40 | OP-32, OP-11 | OP-41, OP-50 |
| OP-41 | OP-40 | OP-42, OP-51 |
| OP-50 | OP-40 | OP-51 |

**Camino crítico:** `OP-02/03/04 → OP-20` y `OP-06` convergen en
`OP-30…32 → OP-40 → OP-50 → OP-51`.

> 💡 **OP-20 (el IPF) es el cuello de botella real del proyecto.** Depende de tres
> fuentes distintas y todo lo que viene después cuelga de él. Es la operación a la
> que hay que dedicar más cuidado y la primera que hay que validar.

---

# 8. Qué se ejecuta y cuándo

| Frecuencia | Operaciones |
|---|---|
| **Diaria (17:30 CET)** | OP-01 · comprobar nuevas publicaciones · OP-10 · recalcular OP-20/30…32 si cambian entradas · OP-40…42 |

> 💡 **Por qué a las 17:30 y no a las 05:30**
> El BCE publica sus tipos de referencia a media tarde. Una ejecución de madrugada
> trae siempre el dato del día anterior, lo que además choca con el umbral de
> antigüedad del runbook. Ejecutar después de la publicación es lo que hace que la
> comprobación de frescura signifique algo. BAM y CBE tienen su propio horario y
> su propio calendario: mientras no estén perfilados, su desfase se absorbe con el
> margen de días hábiles del catálogo.
| **Semanal (domingo)** | OP-11 snapshots · OP-50 reentrenamiento · OP-51 · regenerar docs |
| **Mensual** | OP-02/03/AENA si publican · OP-06 cuando corresponda · verificar endpoints · revisar deriva |
| **Manual** | OP-02a · OP-33 · OP-60 · OP-70 |

---

Siguiente: [`bitacora/README.md`](bitacora/README.md)
