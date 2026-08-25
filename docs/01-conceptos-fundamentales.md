# 01 — Conceptos fundamentales

> Todos los conceptos están explicados **con este proyecto delante**, no en
> abstracto. Cada uno lleva: qué es, por qué existe (qué desastre evita), cómo se
> implementa aquí, y cómo se cuenta en una entrevista.

**Índice**
1. [Idempotencia](#1-idempotencia)
2. [Particionado](#2-particionado)
3. [Backfill](#3-backfill)
4. [Datos que llegan tarde y revisiones](#4-datos-que-llegan-tarde-y-revisiones)
5. [Evolución de esquema y contratos de datos](#5-evolución-de-esquema-y-contratos-de-datos)
6. [Arquitectura medallón](#6-arquitectura-medallón-bronze--silver--gold)
7. [Modelo dimensional](#7-modelo-dimensional-esquema-en-estrella)
8. [Dimensiones que cambian (SCD)](#8-dimensiones-que-cambian-scd)
9. [Grano](#9-grano-el-concepto-que-más-fallos-evita)
10. [Formato columnar](#10-formato-columnar-parquet-vs-csv)
11. [ELT vs ETL](#11-elt-vs-etl)
12. [Orquestación: tareas vs activos](#12-orquestación-tareas-vs-activos)
13. [Linaje y observabilidad](#13-linaje-y-observabilidad)
14. [Fuga de datos temporal](#14-fuga-de-datos-temporal)

---

## 1. Idempotencia

**Qué es.** Que ejecutar un proceso una vez o cinco veces deje el sistema
exactamente en el mismo estado.

**Qué desastre evita.** Tu pipeline descarga cada día los tipos de cambio del
BCE. Un martes falla a mitad —se cae la red, se llena el disco, matas el proceso
con Ctrl-C— y lo relanzas. Si tu código hace un `INSERT` de lo descargado, la
segunda ejecución **duplica** las filas. El EUR/GBP del 3 de marzo aparece dos
veces. Tus medias salen mal, tus sumas salen al doble, y lo descubres tres
semanas después cuando un número del dashboard no cuadra y ya no sabes cuándo
empezó.

Este es, con diferencia, el bug de datos más caro que existe: **silencioso,
retroactivo y difícil de datar**.

**Cómo se consigue.** Dejas de pensar en "añadir lo nuevo" y pasas a pensar en
**"declarar el estado final de una partición"**.

```python
# ❌ NO idempotente
def ingesta(fecha):
    datos = api.get(fecha)
    tabla.append(datos)          # cada ejecución añade

# ✅ Idempotente: overwrite de partición
def ingesta(fecha):
    datos = api.get(fecha)
    fecha_efectiva = datos["fecha_efectiva"]
    ruta = f"bronze/tipos_cambio/fecha_efectiva={fecha_efectiva}/"
    escribir_atomico(datos, ruta)   # borra y reescribe SOLO esa partición
```

**Escritura atómica.** Ojo al detalle: si el proceso muere *entre* el borrado y
la escritura, te quedas sin partición. El patrón correcto es escribir a un
directorio temporal y hacer un `rename` (que en un mismo sistema de ficheros es
atómico), o escribir el fichero como `.tmp` y renombrarlo al final.

```python
def escribir_atomico(df, ruta_final: Path):
    tmp = ruta_final.with_suffix(".tmp")
    df.write_parquet(tmp)
    tmp.replace(ruta_final)   # atómico en el mismo FS
```

**La regla mental:**
> Mi proceso debe **describir un estado deseado**, no **acumular una acción**.

Es la misma idea que hay detrás de Terraform, de Kubernetes y de `dbt`. Una vez
la ves, la ves en todas partes.

**Casos límite en este proyecto:**

| Situación | ¿Sigue siendo idempotente? |
|---|---|
| Reejecutar la ingesta del 3-mar dos veces | Sí — se reescribe la partición de la observación efectiva |
| Reejecutar cuando la API ya devuelve un valor **revisado** | Sí, y además **deseable**: queremos el valor nuevo |
| `dbt run` dos veces seguidas | Sí — los modelos `table` hacen `CREATE OR REPLACE` |
| Modelo dbt `incremental` mal escrito | **No.** Ver la trampa de abajo |

> ⚠️ **Trampa**
> Los modelos incrementales de dbt son la fuente número uno de pérdida de
> idempotencia. Un `incremental` sin `unique_key`, o con una condición
> `is_incremental()` mal filtrada, duplica silenciosamente. **En este proyecto,
> todos los modelos son `table` salvo justificación escrita en el propio
> modelo.** El volumen no lo justifica: recalcular todo tarda segundos en DuckDB.

> 🎯 **Entrevista**
> «Mis assets escriben por overwrite de partición con rename atómico, así que
> reejecutar un día no duplica ni deja el estado a medias. Es lo que hace que el
> backfill y la recarga de revisiones sean operaciones seguras en vez de
> maniobras de riesgo.»

---

## 2. Particionado

**Qué es.** Organizar los ficheros en carpetas cuyo nombre codifica el valor de
una columna. La convención estándar (**particionado Hive**) es `columna=valor`:

```
bronze/tipos_cambio/
├── provider=ECB/fecha_efectiva=2026-03-01/data.parquet
├── provider=ECB/fecha_efectiva=2026-03-02/data.parquet
└── provider=ECB/fecha_efectiva=2026-03-03/data.parquet
```

**Para qué sirve — dos cosas distintas:**

1. **Unidad de reescritura.** Es lo que hace posible la idempotencia del punto
   anterior: puedo reescribir el 3 de marzo sin tocar los otros 3.000 días.
2. **Poda de particiones (*partition pruning*).** El motor de consulta lee el
   nombre de la carpeta y **descarta ficheros sin abrirlos**. Si pides marzo, lee
   31 ficheros en vez de 3.000.

```sql
-- DuckDB deduce las columnas de partición del nombre de las carpetas
SELECT * FROM read_parquet('bronze/tipos_cambio/**/*.parquet', hive_partitioning=1)
WHERE fecha_efectiva BETWEEN '2026-03-01' AND '2026-03-31';
-- ↑ solo abre 31 ficheros
```

> 💡 **Por qué importa más de lo que parece**
> En AWS Athena **pagas por byte escaneado**. La misma consulta sobre una tabla
> particionada por fecha y sobre una sin particionar puede costar 0,003 $ o 3 $.
> Un ingeniero de datos que no particiona genera facturas absurdas. Aquí, en
> local, el efecto es de latencia; el concepto es idéntico y es lo que te van a
> preguntar.

**Cómo elegir la clave de partición.** Reglas prácticas:

- Particiona por **lo que filtras casi siempre** → aquí, la fecha.
- Apunta a **ficheros de 100 MB–1 GB** en producción. Muchos ficheros diminutos
  es el problema del *small files*: el coste de abrir cada fichero domina.
- **No particiones por algo de alta cardinalidad** (ej. `cliente_id`). 100.000
  carpetas con 2 KB cada una es peor que no particionar.

En este proyecto los volúmenes son pequeños, así que:

| Dataset | Partición | Razón |
|---|---|---|
| `bronze/tipos_cambio` | `provider`, `fecha_efectiva` | No confunde el día pedido con el día realmente publicado |
| `bronze/frontur` | `anio_mes` | La fuente es mensual; el grano de reescritura es el mes |
| `bronze/dataestur_*` | `snapshot_date` | Descargas de fichero completo: guardamos la foto de cada descarga |
| `gold/fct_transacciones` | `anio`, `mes` | Volumen alto, consultas por periodo |

> ⚠️ **Trampa**
> Particionar `bronze/frontur` por `fecha_descarga` en vez de por `anio_mes` del
> dato parece razonable y es un error: cuando el INE revise febrero, tendrás dos
> particiones distintas con febrero dentro y ninguna forma limpia de saber cuál
> manda. **Particiona por el periodo al que se refiere el dato, no por cuándo lo
> descargaste.** El "cuándo lo descargaste" va como columna de metadatos

En OP-01 esta regla evita otro fallo silencioso: pedir el domingo puede devolver
la observación ECB del viernes. `fecha_solicitada` conserva la intención de la
petición y `fecha_efectiva` identifica el dato; solo la segunda forma parte del
grano y de la partición. Una serie diaria imputada se construye después y se
marca, no se falsifica cambiando la fecha de la fuente.
> (`_ingested_at`), no como partición.

---

## 3. Backfill

**Qué es.** Rellenar el pasado. Tu pipeline empieza a correr hoy, pero necesitas
el histórico desde 2019.

**Por qué es un *concepto* y no una obviedad.** Porque la tentación es escribir
un script aparte, `cargar_historico.py`, que hace un bucle y mete todo de golpe.
Y entonces tienes **dos lógicas de transformación**: la del histórico y la del
día a día. Divergen —siempre divergen— y acabas con datos de 2019 a 2024
calculados de una forma y de 2025 en adelante de otra. Ese fallo es
prácticamente imposible de detectar mirando el dashboard, porque los números
*parecen* razonables.

**Cómo se hace bien.** La función **nunca dice "hoy"**. Recibe la fecha como
parámetro:

```python
# ❌ No permite backfill
def ingesta_tipos():
    hoy = date.today()
    ...

# ✅ Parametrizada por fecha lógica
def ingesta_tipos(fecha: date):
    ...
```

Y entonces:
- **Backfill** = llamar a esa misma función con 2.500 fechas.
- **Ejecución diaria** = llamar a esa misma función con la fecha de hoy.
- **Reprocesado de un día concreto tras un bug** = llamar a esa misma función con
  esa fecha.

**Un solo camino de código. Siempre.**

En Dagster esto se llama **`PartitionedAsset`** y viene de fábrica: defines
`DailyPartitionsDefinition(start_date="2019-01-01")` y la UI te da un botón de
backfill con barra de progreso, reintentos y estado por partición. Es la razón
principal por la que este proyecto usa Dagster y no `cron`.

**Backfill vs. reproceso — no son lo mismo:**

| | Backfill | Reproceso (*reprocessing*) |
|---|---|---|
| Motivo | No teníamos ese dato | Sí lo teníamos, pero mal |
| Alcance | Rango histórico nuevo | Rango ya cargado |
| Requisito | Idempotencia | Idempotencia **y** versión del código |

> ⚠️ **Trampa: rate limits**
> Un backfill de 2.500 días contra una API pública son 2.500 peticiones en
> ráfaga. Frankfurter no tiene cupo diario pero sí limita por abuso. **Solución
> correcta:** usar el endpoint de rango (`from`/`to`), que devuelve años enteros
> en una sola llamada, y reservar la llamada por día para la ejecución diaria.
> Ver [`04-fuentes-de-datos.md`](04-fuentes-de-datos.md).
> **Solución de emergencia:** *backoff* exponencial con `tenacity` y un
> semáforo de concurrencia.

---

## 4. Datos que llegan tarde y revisiones

Este es el concepto que separa a quien ha trabajado con datos reales de quien
solo ha hecho notebooks con CSVs de Kaggle.

**El problema.** El INE publica el dato de junio **en agosto** (🔒 medido: junio
de 2026 → 3 de agosto de 2026, ~34 días), y lo publica marcado como
**provisional**. Después lo **revisa**: el mismo periodo, el mismo indicador,
otro número.

Y la revisión no llega «en algún momento»: la nota de prensa dice literalmente
que los datos **se revisarán en marzo del año siguiente**. El dato de enero, por
tanto, tarda **14 meses** en revisarse.

Consecuencias, las tres:

1. **El pasado no está congelado.** Un pipeline que solo carga "el mes nuevo"
   nunca se entera de que junio cambió. Tu dashboard muestra para siempre la
   cifra provisional.
2. **Hay que recargar una ventana móvil.** No cargas solo el último mes: cargas
   siempre **los últimos N meses**. Y N no se elige a ojo: se calcula del peor
   caso real. Aquí, como la revisión llega en marzo del año siguiente, el peor
   caso son **14 meses** → **N = 18** con margen, más una recarga completa
   programada en marzo. Esto solo es viable si el proceso es idempotente — si no,
   cada recarga duplicaría 18 meses de datos.
3. **Hay dos fechas distintas y confundirlas es fatal.**
   - `fecha_evento` (*event time*): a qué periodo se refiere el dato → junio.
   - `fecha_ingesta` (*processing time*): cuándo lo trajimos → 14 de agosto.

**Regla:** particiona y agrupa por `fecha_evento`; guarda `fecha_ingesta` como
columna de auditoría en todas las tablas bronze.

**Vintages (opcional pero es lo que impresiona).** Si guardas cada versión del
dato con la fecha en que se conoció, puedes reconstruir *qué sabías en cada
momento*. Eso se llama una base de datos **bitemporal** o de *vintages*, y en
econometría es estándar precisamente por esto. En este proyecto lo hacemos en
modo ligero: `bronze/frontur/` conserva todos los snapshots descargados, y
`silver` se queda con el último. Así, si algún día quieres entrenar el modelo
"como si fuera 2024", tienes los datos para hacerlo.

> ⚠️ **Trampa mortal para el modelo**
> Si entrenas tu forecast con el valor **revisado** de junio de 2024, estás
> usando información que **no existía** en junio de 2024. Tu backtesting saldrá
> mejor de lo que la realidad permitiría. Es una forma sutil de fuga de datos y
> se llama *revision leakage*. Ver [punto 14](#14-fuga-de-datos-temporal).

---

## 5. Evolución de esquema y contratos de datos

**Qué pasa.** Un día el INE renombra una columna, añade una categoría nueva de
país, o cambia el separador decimal. Dataestur publica el xlsx con una fila de
título extra. Tu pipeline entonces hace una de estas dos cosas, y ambas son
malas:

- **Peta con un error críptico** tres pasos más abajo (`KeyError: 'Valor'`), y
  pierdes una hora averiguando de dónde venía.
- **Peor: no peta.** Sigue funcionando, la columna llega como `null`, tus sumas
  bajan un 30 % y nadie se entera durante un mes.

**La solución: validar en la frontera.** Declaras explícitamente qué esperas de
cada fuente, y validas **en el momento de la ingesta**, antes de escribir nada.

```python
import pandera.polars as pa

class TiposCambioSchema(pa.DataFrameModel):
    fecha:  pa.typing.Series[pa.DateTime]
    base:   pa.typing.Series[str] = pa.Field(isin=["EUR"])
    quote:  pa.typing.Series[str] = pa.Field(str_length={"min_value": 3, "max_value": 3})
    rate:   pa.typing.Series[float] = pa.Field(gt=0, le=1_000_000)

    class Config:
        strict = True          # ← columnas extra = error
        unique = ["fecha", "base", "quote"]
```

`strict = True` es la clave: si aparece una columna nueva, **falla**. Suena
agresivo. Es exactamente lo que quieres: prefieres un pipeline rojo a un
dashboard con cifras erróneas durante un mes.

**Qué validar en cada capa:**

| Capa | Validación | Herramienta |
|---|---|---|
| Bronze (entrada) | Estructura: columnas, tipos, no-nulos, rangos | Pandera |
| Silver | Negocio: unicidad de claves, integridad referencial, dominios | tests de dbt |
| Gold | Coherencia: los totales cuadran con silver, sin huérfanos | tests de dbt + `dbt-utils` |

**Contrato de datos.** Es la formalización de todo esto: un documento (aquí,
[`05-modelo-de-datos.md`](05-modelo-de-datos.md)) que dice, para cada tabla, qué
columnas tiene, qué tipos, qué garantías (unicidad, no-nulidad, frescura) y quién
la consume. Es lo que permite que Power BI se construya sobre `gold` sabiendo que
no va a cambiar bajo sus pies.

> 🎯 **Entrevista**
> «Valido esquema con Pandera en la ingesta y con tests de dbt en las
> transformaciones. Prefiero fallar ruidosamente a producir datos silenciosamente
> erróneos: un pipeline caído se arregla en una hora, un dashboard que lleva un
> mes mintiendo cuesta la confianza del negocio.»

---

## 6. Arquitectura medallón (bronze / silver / gold)

Tres capas. Lo importante no son los nombres, es **qué está prohibido en cada
una**.

### 🥉 Bronze — el dato tal cual llegó

- Copia fiel de la fuente. Sin limpiar, sin renombrar, sin convertir tipos.
- Se añaden **solo** columnas de metadatos: `_ingested_at`, `_source_url`,
  `_source_hash`.
- **Regla de oro: nunca se modifica ni se borra.**

> 💡 **Por qué existe esta capa**
> Es tu red de seguridad. El día que descubras que llevas seis meses convirtiendo
> mal los códigos de país, puedes reconstruir todo desde bronze **sin volver a
> llamar a las APIs**. Sin bronze, si la fuente ya no publica ese histórico —o te
> ha limitado el acceso, como hizo OpenSky— has perdido los datos para siempre.
> Es barato (parquet comprime ~10×) y un día te salva.

### 🥈 Silver — el dato limpio, una tabla por fuente

Aquí sí se hace:
- Tipado correcto (fechas como fecha, no como texto).
- Nombres normalizados a `snake_case` en español.
- Deduplicación.
- Estandarización de códigos: países a **ISO 3166-1 alpha-2**, divisas a **ISO
  4217**.
- Resolución de revisiones: se queda la versión más reciente de cada periodo.

Aquí **no** se hace: cruzar fuentes distintas. Cada tabla silver corresponde a
una fuente. Si mezclas aquí, pierdes la trazabilidad.

### 🥇 Gold — el modelo de negocio

- Esquema en estrella (ver punto 7).
- Aquí **sí** se cruzan fuentes.
- Es **lo único que consume Power BI** y lo único que consumen los modelos.

> 💡 **Por qué separar en tres**
> Porque cuando un número está mal, quieres poder responder *en qué capa* está el
> fallo en cinco minutos. ¿Bronze coincide con la web del INE? Entonces la
> ingesta está bien. ¿Silver coincide con bronze tras la limpieza? Entonces el
> problema está en el modelado. Sin esta separación tienes un script de 800
> líneas que hace todo a la vez y es indepurable.

**Correspondencia con el mundo real:** bronze/silver/gold es el vocabulario de
Databricks; en otras casas lo llaman *raw / staging / marts* (dbt) o *landing /
cleansed / curated*. Es la misma idea. Conocer los tres juegos de nombres es útil
en entrevistas.

---

## 7. Modelo dimensional (esquema en estrella)

**La idea.** Separar los datos en dos tipos de tabla:

- **Hechos** (*facts*): cosas que **ocurren**. Muchas filas, claves foráneas y
  métricas numéricas aditivas.
- **Dimensiones**: cosas que **son**. Pocas filas, muchos atributos descriptivos
  de texto, con los que filtras y agrupas.

```
                  dim_fecha
                      │
   dim_divisa ──── fct_transacciones ──── dim_oficina
                      │
                  dim_pais
```

```sql
fct_transacciones                     -- el hecho
  transaccion_id       BIGINT
  fecha_id             INTEGER  -- FK → dim_fecha
  oficina_id           INTEGER  -- FK → dim_oficina
  divisa_id            INTEGER  -- FK → dim_divisa
  pais_cliente_id      INTEGER  -- FK → dim_pais
  cliente_id           BIGINT   -- FK → dim_cliente (degenerada para AML)
  hora                 SMALLINT
  sentido              VARCHAR  -- 'COMPRA_DIVISA' | 'VENTA_DIVISA' (perspectiva oficina)
  importe_eur          DECIMAL(18,2)   -- métrica
  importe_divisa       DECIMAL(18,6)   -- métrica; suma solo dentro de una divisa
  tipo_aplicado        DECIMAL(18,6)
  tipo_referencia      DECIMAL(18,10)
  proveedor_referencia VARCHAR
  margen_eur           DECIMAL(18,2)   -- métrica
```

**Por qué esto y no una tabla plana gigante.** Tres razones, en orden de
importancia para este proyecto:

1. **Power BI está construido para esto.** Su motor (VertiPaq) comprime por
   columnas y está optimizado para propagar filtros desde dimensiones hacia
   hechos. Con una tabla plana el rendimiento se degrada y las relaciones se
   vuelven ambiguas. No es purismo académico: es la diferencia entre un dashboard
   que responde en 0,3 s y uno que tarda 15 s.
2. **Evita la explosión de repetición.** El nombre `"Aeropuerto de Málaga-Costa
   del Sol"` aparece una vez en `dim_oficina`, no 4 millones de veces.
3. **Una sola fuente de verdad para los atributos.** Cuando cambie la
   clasificación de una oficina, se cambia en un sitio.

**`dim_fecha` es obligatoria y casi todo el mundo la omite.** Power BI necesita
una tabla de calendario **continua, sin huecos** y marcada como tabla de fechas
para que funcione la inteligencia de tiempo (`SAMEPERIODLASTYEAR`, `TOTALYTD`…).
Además, en este proyecto es una **fuente de variables predictoras**:

```sql
dim_fecha
  fecha_id, fecha, anio, mes, dia, dia_semana, nombre_dia,
  semana_iso, trimestre, es_findesemana,
  es_festivo_nacional, es_festivo_ccaa,        -- por CCAA de la oficina
  es_festivo_pais_origen,                      -- ← la variable que nadie mete
  es_puente, temporada  -- 'ALTA'|'MEDIA'|'BAJA'
```

> 💡 **`es_festivo_pais_origen`**
> La demanda de libras en Málaga no depende del calendario español: depende del
> *half-term* británico. La de liras… del *ferragosto* italiano. Meter los
> festivos del **país emisor**, no solo los del país receptor, es el tipo de
> detalle de dominio que distingue un proyecto pensado de uno copiado.

**Copo de nieve (*snowflake*).** Es normalizar las dimensiones en sub-tablas
(`dim_oficina` → `dim_aeropuerto` → `dim_ciudad` → `dim_ccaa`). **No lo hagas.**
Ahorra un espacio irrelevante a cambio de más joins y peor rendimiento en Power
BI. Estrella, siempre, salvo justificación fuerte.

---

## 8. Dimensiones que cambian (SCD)

**El problema.** Una oficina se reclasifica de "Terminal T1" a "Terminal T4" en
marzo de 2025. Si simplemente actualizas la fila de `dim_oficina`, **toda la
historia** pasa a atribuirse a la T4, incluida la anterior a marzo. Los informes
del año pasado cambian solos. Es desconcertante y erosiona la confianza.

**Los tipos que importan:**

| Tipo | Qué hace | Cuándo usarlo |
|---|---|---|
| **SCD 0** | Nunca cambia | Códigos ISO |
| **SCD 1** | Sobrescribe, se pierde la historia | Corrección de una errata |
| **SCD 2** | Nueva fila con `valido_desde` / `valido_hasta` / `es_actual` | Cuando la historia importa |

**SCD tipo 2 en la práctica:**

```sql
dim_oficina
  oficina_sk    INTEGER   -- surrogate key: cambia con cada versión
  oficina_nk    VARCHAR   -- natural key: el código de negocio, estable
  nombre, aeropuerto, terminal, ccaa, ...
  valido_desde  DATE
  valido_hasta  DATE      -- '9999-12-31' para la versión vigente
  es_actual     BOOLEAN
```

El hecho apunta a `oficina_sk`, no a `oficina_nk`. Así, una transacción de enero
de 2025 seguirá apuntando a la versión "T1" para siempre.

> 💡 **Clave subrogada (*surrogate key*)**
> Un entero sin significado de negocio generado por ti. ¿Por qué no usar
> directamente el código de oficina? Porque el código lo controla la fuente:
> puede reutilizarse, cambiar de formato, o venir en dos sistemas distintos con
> el mismo valor. La clave subrogada es tuya, es estable, es un entero (join
> rápido) y es lo que hace posible el SCD 2.

**En este proyecto:** `dim_oficina` y `dim_divisa` se implementan como SCD 2 —
aunque cambien poco— precisamente porque es lo que se espera de un modelo
dimensional profesional y porque en la entrevista te lo van a preguntar. dbt lo
resuelve con **snapshots** (`dbt snapshot`), que implementan SCD 2
automáticamente.

---

## 9. Grano (el concepto que más fallos evita)

**Qué es.** El **grano** de una tabla de hechos es la definición exacta de qué
representa **una fila**. Se declara en una frase, en presente, antes de escribir
el DDL.

> Grano de `fct_transacciones`: **una operación de cambio de divisa individual**,
> realizada por un cliente, en una oficina, en un instante concreto.

> Grano de `fct_flujos_diarios`: **una combinación oficina × divisa × día**,
> con compras y ventas de divisa en columnas separadas.

**Por qué es el concepto más importante del modelado.** Porque el 90 % de los
errores de agregación —números que salen al doble, medias absurdas, totales que
no cuadran— son **errores de grano**: alguien hizo un join que multiplicó filas,
o sumó una métrica que no era aditiva a ese nivel.

**Las tres reglas del grano:**

1. **Se declara antes de crear la tabla**, no se deduce después.
2. **Todas las métricas de la tabla deben tener sentido a ese grano.** Si
   `importe_eur` es aditivo por transacción, perfecto. Pero `tipo_aplicado`
   **no es aditivo** — sumar tipos de cambio no significa nada. Las métricas no
   aditivas se marcan explícitamente y se agregan con promedio ponderado, nunca
   con `SUM`.
3. **Un hecho, un grano.** Si necesitas dos granos (transacción y agregado
   diario), son **dos tablas**, no una con filas de niveles mezclados. Mezclar
   granos en una tabla es el pecado capital: cualquier `SUM` duplica.

**Tipos de aditividad** (vocabulario que conviene manejar):

| Tipo | Se puede sumar por… | Ejemplo aquí |
|---|---|---|
| Aditivo | todas las dimensiones | `importe_eur`, `margen_eur` |
| Semi-aditivo | todas menos el tiempo | `saldo_efectivo` (el stock: sumar saldos de dos días no tiene sentido; se toma el último) |
| No aditivo | ninguna | `tipo_aplicado`, `margen_pct` |

> ⚠️ **Trampa clásica**
> `saldo_efectivo` es **semi-aditivo**. Puedes sumar el saldo de 10 oficinas en
> un día (tiene sentido: el efectivo total del grupo), pero **no** puedes sumar
> el saldo de una oficina a lo largo de 30 días. En DAX se resuelve con
> `LASTNONBLANKVALUE` o `CLOSINGBALANCEMONTH`. Ver [`07-powerbi.md`](07-powerbi.md).

---

## 10. Formato columnar: Parquet vs CSV

**Filas vs columnas.** Un CSV guarda fila a fila. Parquet guarda **columna a
columna**, en bloques.

Consecuencias prácticas:

| | CSV | Parquet |
|---|---|---|
| Leer 2 columnas de 30 | Lee el fichero entero | Lee solo esas 2 |
| Compresión | ~2–3× (gzip) | **~10×** (columnas homogéneas comprimen muchísimo mejor) |
| Tipos de datos | **No los guarda** | Sí, en el esquema |
| Filtrado por valor | Lee todo | Estadísticas por bloque → salta bloques (*predicate pushdown*) |
| Legible a ojo | Sí | No (binario) |

> ⚠️ **La trampa del CSV que te va a morder**
> El código de aeropuerto `"08"` o el código ISO de país `"01"` en un CSV se lee
> como el número `8` y el `1`. Pierdes el cero a la izquierda. Luego el join con
> la dimensión falla para esas filas, silenciosamente, y aparecen huérfanos.
> **Parquet guarda que la columna es `string`** y el problema no existe.
>
> Su primo hermano: las fechas. `03/04/2026` en CSV es ambiguo (¿3 de abril o 4
> de marzo?) y `pandas.read_csv` lo adivina —a veces bien, a veces no, y a veces
> **cambia de criterio a mitad del fichero** según los valores que encuentre.

**Estadísticas y *row groups*.** Parquet guarda, por cada bloque de filas
(*row group*), el mínimo y el máximo de cada columna. Si consultas
`WHERE fecha > '2026-01-01'`, el motor lee esas estadísticas y **se salta bloques
enteros** sin descomprimirlos. Es partition pruning pero *dentro* del fichero.

**Y esto es exactamente lo que hay en S3.** Todo el ecosistema analítico moderno
—Athena, Redshift Spectrum, Spark, DuckDB, Snowflake externo— lee parquet en
almacenamiento de objetos. Escribir parquet particionado en carpetas locales es
**el mismo artefacto** que producirías en producción.

*(Nota: Delta Lake, Iceberg y Hudi son capas de metadatos **encima** de parquet
que añaden transacciones ACID, viaje en el tiempo y evolución de esquema. Fuera
de alcance aquí, pero conviene saber qué son: son el siguiente escalón y salen en
entrevistas.)*

---

## 11. ELT vs ETL

- **ETL** (*Extract, Transform, Load*): transformas **antes** de cargar. El
  paradigma de los 2000, cuando el almacenamiento era caro y el cómputo escaso.
- **ELT** (*Extract, Load, Transform*): cargas el dato crudo primero y
  transformas **dentro** del motor analítico, con SQL. El paradigma actual.

**Por qué ganó ELT:**

1. El almacenamiento es prácticamente gratis → guardar el crudo no duele.
2. Los motores columnares son brutalmente rápidos transformando → mejor
   aprovechar ese cómputo que el de un script Python fila a fila.
3. **Reproducibilidad**: si el crudo está guardado, cualquier cambio en la lógica
   se puede aplicar retroactivamente sin volver a la fuente.

Este proyecto es **ELT puro**: Python solo extrae y carga (bronze), y **toda** la
transformación es SQL en dbt sobre DuckDB.

> ⚠️ **Trampa: transformar en Power Query**
> La tentación de limpiar los datos en Power BI es enorme porque es cómodo. **No
> lo hagas.** Esa lógica queda encerrada en un `.pbix` binario: no se versiona en
> git, no se testea, no se puede reutilizar desde Python, y nadie más la ve.
> **Power BI recibe datos ya limpios y solo pinta.** Es la regla más importante
> de [`07-powerbi.md`](07-powerbi.md).

---

## 12. Orquestación: tareas vs activos

**Orquestador orientado a tareas** (Airflow clásico): defines un grafo de
*tareas* y sus dependencias. La unidad es "ejecutar este script".

**Orquestador orientado a activos** (Dagster, y Airflow moderno con *datasets*):
defines los **activos de datos** que existen (`bronze_tipos_cambio`,
`silver_frontur`, `gold_fct_transacciones`) y de qué otros activos dependen. El
orquestador deduce el orden.

> 💡 **Por qué activos y no tareas para este proyecto**
> Porque la pregunta que te haces en operación no es "¿corrió la tarea?", es
> **"¿está el dato fresco y correcto?"**. Un orquestador de activos responde
> directamente a esa pregunta: te enseña un catálogo de datasets con su última
> materialización, su linaje y sus checks de calidad. Además el particionado y el
> backfill son de primera clase, que es justo lo que más necesitas aquí.
>
> Airflow sigue siendo lo más pedido en ofertas de empleo. La estrategia: usa
> Dagster porque hace este proyecto mejor, y en el README documenta cómo se
> traduciría a Airflow (un DAG con `catchup=True`, `schedule_interval='@daily'` y
> `execution_date` como parámetro). Demuestras las dos.

**Conceptos de orquestación que hay que manejar:**

| Concepto | Qué es |
|---|---|
| **Sensor** | Espera a que ocurra algo (llega un fichero, cambia una API) |
| **Schedule** | Ejecución por tiempo (cron) |
| **Reintento con backoff** | Reintentar tras fallo, esperando cada vez más |
| **Concurrencia** | Cuántas particiones a la vez (¡ojo con los rate limits!) |
| **SLA / freshness policy** | "Este activo no debe tener más de 26 h" → alerta si no |
| **Asset check** | Test de calidad asociado al activo, no a la tarea |

---

## 13. Linaje y observabilidad

**Linaje** (*lineage*). El grafo de qué depende de qué, columna a columna
idealmente. Responde a dos preguntas que en un trabajo real se hacen a diario:

- *Hacia atrás*: «este número del dashboard está mal, ¿de dónde sale?»
- *Hacia delante* (**análisis de impacto**): «el INE cambia esta tabla, ¿qué se
  me rompe?»

dbt genera el linaje automáticamente a partir de las referencias `ref()` y
`source()` entre modelos. `dbt docs generate && dbt docs serve` te da un grafo
navegable. **Es gratis y queda espectacular en un portfolio** — pon una captura
en el README.

> ⚠️ **Trampa**
> El linaje solo funciona si **nunca** escribes el nombre de una tabla a pelo en
> el SQL. Siempre `{{ ref('silver_frontur') }}`, nunca `silver_frontur`. Si
> escribes el nombre literal, dbt no ve la dependencia, ejecuta los modelos en
> mal orden y el grafo miente.

**Observabilidad.** Las cuatro preguntas que un sistema de datos debe poder
responder sobre sí mismo:

| Dimensión | Pregunta | Cómo se mide aquí |
|---|---|---|
| **Frescura** | ¿Cuándo se actualizó por última vez? | `dbt source freshness` + freshness policies de Dagster |
| **Volumen** | ¿Han llegado tantas filas como siempre? | Test de anomalía sobre el conteo diario |
| **Esquema** | ¿Ha cambiado la estructura? | Pandera `strict=True` |
| **Distribución** | ¿Los valores siguen pareciéndose a los de siempre? | Tests de rango + comprobación de nulos |

Las tres primeras son baratas y detectan el 80 % de los incidentes. **Impleméntalas
desde el día uno**; la cuarta puede esperar.

---

## 14. Fuga de datos temporal

**Qué es.** Usar, para predecir el momento *t*, información que no estaba
disponible en *t*. El modelo sale espectacular en validación y se hunde en
producción.

**Las cuatro formas en que aparece en este proyecto:**

1. **Split aleatorio en series temporales.** `train_test_split(shuffle=True)`
   entrena con datos de agosto para predecir julio. Es la fuga más común y la más
   grave. **Solución: validación temporal deslizante** (ver
   [`08-forecasting.md`](08-forecasting.md)).

2. **Fuga por revisiones.** Entrenar con la cifra revisada de FRONTUR. **Solución:**
   usar el *vintage* que existía en ese momento; si no se puede, **declararlo
   como limitación en el README** (reconocer una limitación puntúa; ocultarla
   descalifica).

3. **Fuga por retraso de publicación.** FRONTUR de junio se publica en agosto. Si
   tu modelo usa "turistas del mes actual" como variable para predecir el mes
   actual, en producción **ese dato no existe todavía**. **Solución: desfasar
   toda variable externa por su retraso real de publicación.** Cada variable
   necesita documentado su `lag_publicacion_dias`.

4. **Fuga por preprocesado global.** Calcular la media para estandarizar usando
   **todo** el dataset —incluido el test— filtra información del futuro.
   **Solución:** que el escalado (y la imputación, y la selección de variables)
   vivan **dentro** del pipeline de sklearn y se ajusten solo con train.

> 🎯 **Entrevista**
> Esta es la pregunta que más candidatos suspenden. La respuesta completa:
> «Validación deslizante hacia delante, todas las variables externas desfasadas
> por su retraso real de publicación, preprocesado dentro del pipeline ajustado
> solo con train, y las revisiones de las fuentes oficiales tratadas
> explícitamente porque el dato de hace un año no es el que se conocía entonces.»

---

## Autoevaluación

Antes de pasar a la Fase 1, deberías poder responder sin mirar:

1. ¿Por qué reejecutar mi ingesta dos veces no duplica datos?
2. ¿Por qué particiono por `anio_mes` del dato y no por fecha de descarga?
3. ¿Por qué el código de backfill y el diario son el mismo?
4. ¿Qué dos fechas distintas tiene cada fila y por qué no se pueden confundir?
5. ¿Qué está prohibido hacer en bronze? ¿Y en silver?
6. ¿Cuál es el grano de `fct_transacciones` y qué métrica suya no es aditiva?
7. ¿Por qué `dim_oficina` es SCD 2 y no SCD 1?
8. ¿Por qué parquet y no CSV? Da un ejemplo de bug concreto que evita.
9. Nombra tres formas de fuga temporal y cómo se evita cada una.

---

Siguiente: [`02-arquitectura.md`](02-arquitectura.md)
