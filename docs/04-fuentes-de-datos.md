# 04 — Fuentes de datos

> 🔒 Las fuentes críticas se verificaron en llamadas y páginas oficiales los
> días indicados en cada sección (19 y 24 de agosto, y 5 de septiembre de
> 2026). Eso es una
> instantánea, no una garantía futura. Si algo cambia, actualiza evidencia,
> contrato y código en el mismo cambio.
>
> **Segunda ronda — cuatro correcciones de fondo.** Dataestur no sirve para
> pasajeros (son PDF y muestra de ForwardKeys); AENA sí (XLS abierto); FRONTUR
> **no** desglosa por aeropuerto, lo que obliga a un IPF; y `avia_par_es` es
> inservible por API. El registro de cómo se detectaron está en
> [`bitacora/000`](bitacora/000-punto-de-partida.md).

## Resumen

| Fuente | Qué aporta | Grano | Frecuencia | Auth | Estado |
|---|---|---|---|---|---|
| **Frankfurter v2** | Acceso uniforme a tipos institucionales; ECB o proveedor único aprobado por divisa | Divisa × fecha observada × proveedor | Según proveedor | No | ✅ Núcleo |
| **INE Tempus3 · FRONTUR** | Turistas por país de residencia · por CCAA de destino · por vía de acceso | País × mes **o** CCAA × mes | Mensual | No | ✅ Núcleo |
| **INE Tempus3 · EGATUR 24746** | Estructura de gasto por CCAA × grupo de país | CCAA agrupada × grupo de país × año | **Anual** | No | ✅ Semilla lenta del IPF; no es mensual ni exhaustiva |
| **INE · ETR/FAMILITUR 12497** | Total de viajes/gasto de residentes por tipo de destino, incluido extranjero | Tipo de destino × mes | Mensual | No | ✅ Ancla agregada de VENTA_DIVISA |
| **Eurostat `tour_dem_ttw`** | Mezcla de viajes emisores por país/región de destino | País/región × año | Anual | No | ✅ Estructura de destino; reparto mensual estimado |
| **AENA · informes mensuales abiertos** | Pasajeros totales (embarque o desembarque) por aeropuerto de la red | Aeropuerto de red × mes | Mensual | No | ✅ Proxy territorial; exige filtro España y exclusión de totales |
| **Calendario de festivos** | Festivos ES por CCAA + países emisores | Día | Anual | No | ✅ Núcleo |
| **Eurostat `avia_paoc`** | Pasajeros por país y tipo de vuelo | País × mes | Mensual | No | ✅ Verificado |
| **Eurostat `avia_par_es`** | Pasajeros por par de aeropuertos | Par × mes | Mensual | No | 🟠 Solo *bulk* |
| **Dataestur · transporte aéreo** | Búsquedas, reservas, capacidad, tráfico | Aeropuerto × mes | Mensual | No | 🟠 **Solo PDF** |
| **OpenSky** | Vuelos reales | Vuelo | Continua | OAuth2 | 🟡 Solo hacia delante |
| **BOE / EUR-Lex** | Normativa AML | Documento | Puntual | No | 🟢 Fase 7 |
| **SAML-D / IBM AML** | Etiquetas de blanqueo para benchmark | Transacción | Estático | Kaggle | 🟢 Fase 6 |

---

## 0. ⚠️ El hueco de granularidad — léelo antes que nada

**Ninguna fuente pública española publica «turistas del país P que entraron por
el aeropuerto A en el mes M».** Esto se verificó explícitamente el 19-08-2026 y
condiciona todo el simulador.

Lo que **sí** existe, cada uno por separado:

| Lo que hay | Fuente | Grano |
|---|---|---|
| Turistas por **país de residencia** | FRONTUR (tabla 10822) | País × mes, **nacional** |
| Turistas por **CCAA de destino principal** | FRONTUR | CCAA × mes |
| Turistas por **vía de acceso** | FRONTUR | Vía (aéreo/carretera/puerto/tren) × mes, agregado |
| **Gasto por CCAA × grupos de país** ← *conjunta parcial* | **EGATUR 24746** | CCAA agrupada × grupo de país × **año** |
| Pasajeros **totales** por aeropuerto de la red | AENA | Aeropuerto × mes, sin país ni separación internacional |

Es decir: tenemos marginales mensuales, pero la única conjunta territorial es
**anual y agrupada**. No existe la conjunta mensual de turistas país ×
aeropuerto. Pasar la estructura anual de EGATUR al mes y repartirla con AENA es
una estimación explícita, no una granularidad observada.

> 💡 **Esto no es un problema: es la parte más interesante del proyecto.**
> Reconstruir una distribución conjunta a partir de sus marginales es un problema
> clásico y con solución conocida: **IPF (Iterative Proportional Fitting)**,
> también llamado *raking* o algoritmo RAS. Es la técnica estándar en
> demografía, en microsimulación censal y en modelos de transporte.
>
> El procedimiento en este proyecto:
> 1. Se parte de la conjunta **anual CCAA agrupada × grupo de país** de EGATUR
>    24746 como estructura inicial (*seed*). Para países o CCAA fuera de sus
>    grupos se necesita una regla de expansión documentada o una semilla neutra.
> 2. Se ajusta iterativamente hasta que las marginales cuadren con las de
>    FRONTUR dentro de una tolerancia explícita y registrada.
> 3. Se reparte cada CCAA entre sus aeropuertos según la cuota de pasajeros
>    **totales** de AENA, después de filtrar solo aeropuertos españoles. Es un
>    proxy de actividad, no una medida de llegadas internacionales.
>
> Está desarrollado en [`06-simulador.md §3.0`](06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf).

> 🎯 **Entrevista**
> «La conjunta que necesitaba no existe publicada, así que la reconstruí con IPF
> anclando en marginales mensuales y usando una tabla anual agrupada de gasto
> como semilla. Las marginales cuadran por construcción; la expansión de grupos,
> la estabilidad intranual y el reparto aeroportuario son supuestos medidos.»

**El supuesto que hay que declarar en el README:** que el reparto de turistas de
un país entre los aeropuertos de una CCAA es proporcional al peso de cada
aeropuerto en el tráfico **total** de esa CCAA. Es una aproximación débil:
mezcla tráfico doméstico, salidas, llegadas y conexiones, y hay aeropuertos con
rutas muy concentradas en un país.
**Declararlo vale más que esconderlo.**

Este bloque reconstruye únicamente turismo **receptor** y, por tanto,
`COMPRA_DIVISA` desde la perspectiva de la oficina. No estima las ventas de
moneda extranjera a residentes: para eso se usa ETR/FAMILITUR (§2 bis). Ninguna
de las fuentes públicas observadas mide transacciones reales de una oficina.

---

## 1. Frankfurter — tipos de cambio de múltiples bancos centrales

### ⚠️ La decisión más importante de este documento: v1 vs v2

Frankfurter tiene **dos APIs con cobertura muy distinta**, y elegir mal invalida
medio proyecto.

**v1 — solo las divisas de referencia del BCE: 30.**

```
GET https://api.frankfurter.dev/v1/2026-08-14?base=EUR&symbols=GBP,USD,MAD
```
```json
{"amount":1.0,"base":"EUR","date":"2026-08-14","rates":{"GBP":0.8545,"USD":1.1567}}
```
👉 **MAD no aparece.** No da error: simplemente lo omite. El listado completo de
🔒 Recontado el 27-08-2026 contra el endpoint: v1 (`/v1/currencies`) devuelve
exactamente estas **30** (EUR incluido; BGN ya no aparece):

```
AUD BRL CAD CHF CNY CZK DKK EUR GBP HKD HUF IDR ILS INR ISK JPY
KRW MXN MYR NOK NZD PHP PLN RON SEK SGD THB TRY USD ZAR
```

**v2 — cobertura histórica de 201 divisas y 84 proveedores institucionales.**

```
GET https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=GBP,MAD,THB,ARS
```
```json
[{"date":"2026-08-14","base":"EUR","quote":"ARS","rate":1722.33},
 {"date":"2026-08-14","base":"EUR","quote":"GBP","rate":0.85529},
 {"date":"2026-08-14","base":"EUR","quote":"MAD","rate":10.7444},
 {"date":"2026-08-14","base":"EUR","quote":"THB","rate":38.296}]
```

> ⚠️ **Trampa silenciosa**
> Una operadora de aeropuertos opera **dirham marroquí, peso argentino, dólar
> jamaicano, sol peruano**… Con v1 esas divisas desaparecen sin previo aviso, tu
> universo se reduce a 30, y el análisis de "divisas exóticas" —que es una parte
> jugosa del proyecto— deja de tener sentido. **Usamos la API v2 como acceso,
> pero no usamos su valor blended como referencia por defecto.**

> ⚠️ **v2 no significa “tipo BCE”.** Sin `providers`, Frankfurter combina
> proveedores, tipos de tasa y fechas de observación. Ese blended sirve para
> exploración/cobertura, no como serie principal de tesorería. La política es:
>
> 1. `providers=ECB` para toda divisa cubierta por ECB;
> 2. un **proveedor único aprobado y versionado** para cada exótica, preferiblemente
>    su autoridad monetaria y tras revisar `rate_type`, calendario y cobertura;
> 3. `BLENDED` solo si no existe una fuente única adecuada, con uso
>    `VALUATION_ONLY`,
>    aprobación explícita y prohibido para volatilidad o comparación de margen.
>
> Ejemplo verificado: ECB devuelve GBP y THB, pero no MAD; para MAD Frankfurter
> expone `BAM` (Bank Al-Maghrib, `transfer rate`). Que sea oficial no convierte
> automáticamente ese tipo en precio de mercado: el tipo de tasa también viaja
> en el linaje.

> ⚠️ **`reference rate` tampoco significa precio ejecutable ni coste de
> reposición.** El BCE publica sus tasas con fines informativos y desaconseja su
> uso transaccional. Sirven como referencia consistente y proxy de riesgo, no
> para afirmar beneficio contable real. En este proyecto distinguimos
> `spread_vs_referencia` de `margen_contable`, que exigiría conocer coste de
> adquisición/hedging, comisiones y flujos reales que no son públicos.

**Diferencias de forma** (importante para el parser):

| | v1 | v2 |
|---|---|---|
| Estructura | objeto con dict `rates` | **array plano** de `{date, base, quote, rate}` |
| Parámetro de filtro | `symbols` | **`quotes`** |
| Ruta histórica | `/v1/{fecha}` | `/v2/rates?date={fecha}` |
| Cobertura | 30 | 201 |

La forma de v2 es además **la que ya queremos**: formato largo (*tidy*), listo
para escribir en parquet sin pivotar.

### Endpoints que usamos

| Uso | Endpoint |
|---|---|
| Día concreto | `/v2/rates?date=YYYY-MM-DD&base=EUR&quotes=...&providers={key}&expand=providers` |
| **Rango (para backfill)** | `/v2/rates?from=YYYY-MM-DD&to=YYYY-MM-DD&base=EUR&quotes=...&providers={key}&expand=providers` |
| Catálogo de divisas | `/v2/currencies` (⚠️ ver aviso abajo) |
| **Catálogo de proveedores** | `/v2/providers` — de aquí sale el `rate_type` de cada proveedor |
| Atribución | añadir `expand=providers` |
| Serie de un proveedor | añadir `providers=ECB` u otro proveedor elegido |
| Último dato | `/v2/rates?base=EUR&quotes=...` |

**Formatos:** JSON (por defecto), CSV (sufijo `.csv`), NDJSON (cabecera
`Accept: application/x-ndjson`).

### El snapshot de proveedores

`rate_type` **no viaja en la respuesta de tipos**: se enriquece contra el catálogo
de proveedores. Ese catálogo no se consulta en cada ejecución —cambiaría bajo los
pies del pipeline sin dejar rastro—, sino que se guarda como snapshot versionado:

| | |
|---|---|
| Ruta | `config/frankfurter_providers.json` |
| Contenido | proyección estable `{schema_version, retrieved_at, source_url, source_sha256, scope, providers}` de los proveedores referenciados por la política |
| Se versiona | sí, en Git: es parte del contrato, no un dato |
| Se refresca | a mano, y el cambio se revisa como cualquier otro cambio de contrato |
| Falla si | un proveedor aprobado desaparece del snapshot, o su `rate_type` cambia |

Un cambio de `rate_type` en el origen es un cambio de magnitud económica. Que
obligue a un commit revisable, y no a un `if` silencioso, es la única forma de
enterarse.

La respuesta HTTP exacta se conserva además en
`data/raw/frankfurter/providers/ingested_at=.../<sha256>.json`. El fichero de
`config/` es el contrato curado y revisable; `raw` permite reproducir cómo se
obtuvo. Mezclar ambas responsabilidades haría que un refresco automático
cambiara la política sin revisión humana.

El snapshot fue capturado el **2026-09-07T23:06:41Z** y su contrato se comprueba
con `provider_catalog.py`. Conserva solo los proveedores que aparecen en la
política (incluidos pendientes que se están estudiando), mientras
`source_sha256` identifica la respuesta completa. No debe confundirse
`currencies` con cobertura vigente: el 08-09-2026 el catálogo de ECB incluía MAD,
pero una consulta directa mostró que su última observación MAD era del
30-10-2020. BAM sigue siendo el proveedor aprobado para el periodo actual.

### Dos modos de petición, dos formas de validar

| | Ingesta diaria | Backfill |
|---|---|---|
| Endpoint | `?date=` | `?from=…&to=` |
| Filas por divisa | una | una **por día publicado** |
| Clave de unicidad | `divisa` | `(fecha_efectiva, divisa)` |
| Frescura | se comprueba | no aplica: el objeto es el pasado |

Si `from` cae en un día sin publicación, la API puede añadir la última
observación anterior como contexto. Raw la conserva; antes de validar y publicar
bronze se permite y recorta **una sola fecha previa**. Una fecha posterior a
`to` o varias fechas previas se tratan como cambio de contrato.

Están implementados como modos explícitos en `validar_respuesta`
([ADR-014](02-arquitectura.md#adr-014--op-01-valida-en-dos-modos-diario-y-backfill)).

### ⚠️ El catálogo de la API no es el catálogo operativo

🔒 Revalidado el 24-08-2026: `/v2/currencies` devuelve **165 divisas con
cobertura vigente** y `/v2/currencies?scope=all` devuelve **201**, incluidas
históricas y códigos especiales. Estas cifras son una instantánea y pueden
cambiar con los proveedores.

```json
[{"iso_code":"AED","iso_numeric":"784","name":"United Arab Emirates Dirham",
  "symbol":"د.إ","start_date":"1996-04-11","end_date":"2026-08-24"}, ...]
```

El alcance `all` incluye divisas históricas y códigos de metales. `end_date`
describe la cobertura observada por la API; no demuestra por sí solo que una
divisa sea comercializable por una casa de cambio.

> ⚠️ **Si construyes `dim_divisa` volcando este endpoint tal cual**, acabarás con
> pesetas, marcos alemanes y oro en el catálogo de una casa de cambio de 2026.
> **No construyas el catálogo operativo filtrando automáticamente este
> endpoint.** Mantén una semilla versionada y aprobada de 8–10 divisas para el
> MVP y, después, hasta 40. El endpoint enriquece y valida esa lista; no decide
> qué productos ofrece el negocio. Los metales y códigos especiales se excluyen
> salvo decisión explícita.
>
> Y de aquí sale un dato útil gratis: **`iso_numeric`, `symbol` y las fechas de
> vigencia alimentan directamente `dim_divisa`**, así que esta llamada resuelve
> media dimensión.

### Calendario y mezcla de proveedores (verificado)

```
GET /v2/rates?from=2026-08-07&to=2026-08-11&base=EUR&quotes=GBP
```
```json
[{"date":"2026-08-07","rate":0.85774},   ← viernes
 {"date":"2026-08-08","rate":0.85774},   ← sábado  (mismo valor)
 {"date":"2026-08-09","rate":0.85779},   ← domingo
 {"date":"2026-08-10","rate":0.85691},   ← lunes
 {"date":"2026-08-11","rate":0.85585}]
```

La consulta sin filtro devolvió sábado y domingo, pero el domingo **no coincide
exactamente con el viernes**. La explicación correcta no es “el BCE arrastra el
viernes”: la serie por defecto mezcla proveedores con calendarios distintos.
Al pedir `providers=ECB`, el mismo rango solo devuelve viernes, lunes y martes.

Una consulta puntual hace todavía más visible el contrato. Pedir GBP para el
domingo 16-08-2026 con ECB devolvió `date=2026-08-14` y `rate=0.8545`: la API
conservó la fecha publicada por ECB. Sin filtro devolvió `date=2026-08-16` y
`rate=0.85511`, un **agregado sintético** de proveedores con fechas diferentes.
No es una observación homogénea de mercado del domingo y no entra en riesgo,
margen ni volatilidad.

> ⚠️ **Filtrar no basta para demostrar la procedencia.** Con `providers=ECB`
> pero sin `expand=providers`, la respuesta solo contiene `{date, base, quote,
> rate}`. Por eso ambos parámetros son obligatorios y el parser exige un array
> `providers` de longitud uno con la clave esperada. Nunca rellena el proveedor
> ausente con el que se pidió.

La fecha pedida tampoco es necesariamente la fecha devuelta. MAD solicitada para
el 14-08-2026 con BAM volvió con fecha efectiva 13-08-2026. El modelo conserva
`fecha_solicitada` para auditoría y `fecha_efectiva` para el grano, frescura,
partición y deduplicación. Asignar el día 14 a esa tasa convertiría un dato
antiguo en uno aparentemente reciente.

Una segunda comprobación sobre EUR/GBP del 14-08-2026 hizo visible por qué no
basta con guardar la atribución: el blended combinó **74 proveedores**, con
observaciones desde **31-07-2026** hasta 14-08-2026, y tasas desde **0,83103**
hasta **0,88121** (dispersión aproximada del 6 % entre mínimo y máximo). Mezclaba
antigüedad y tipos de tasa distintos dentro de una sola cifra `0,85529`. La
consulta ECB devolvió una única observación `0,8545` del propio 14-08-2026.

> ⚠️ **Pero ojo con lo que significa**
> No calcules volatilidad sobre una serie blended rellenada a días naturales:
> mezclar proveedores o introducir valores repetidos altera los rendimientos sin
> producir un error técnico. **Regla:** ECB es el proveedor primario cuando
> cubre; para el resto, elige y versiona un proveedor único por divisa. Calcula
> retornos entre observaciones consecutivas de esa misma política y
> registra su calendario. Para el join diario con demanda puedes crear una serie
> de valoración rellenada, pero se marca `es_imputado` y nunca alimenta el
> cálculo de volatilidad. V5 demuestra el sesgo de rellenar, no atribuye todos
> los fines de semana al BCE.

### Otros detalles operativos

- Cada proveedor tiene su calendario y hora de publicación. La ejecución diaria
  usa una ventana de solape y deduplica por
  `fecha_efectiva/divisa/proveedor/policy_version`, en vez de asumir un calendario
  TARGET/BCE universal.
- Sin cupo diario ni mensual; sí hay limitación anti-abuso → **usa el endpoint de
  rango para el backfill**, no 2.500 llamadas.
- Sin API key.

### Política operativa de proveedor

La configuración se versiona; nunca se deduce de qué proveedor respondió ese día:

El fichero real es [`config/fx_sources.yml`](../config/fx_sources.yml) y sus
claves son estas. Lo que no esté aquí, `cargar_politica` lo rechaza: una clave
que nadie lee es una instrucción que nunca se ejecuta.

```yaml
politica:
  proveedor_blended: BLENDED
  blended_implementado: false
  blended_permitido_para: [VALUATION_ONLY]
  antiguedad_maxima_dias_habiles_por_defecto: 3

divisas:
  GBP: &ecb                     # ancla YAML: las demás divisas del BCE la reutilizan
    estado: aprobada            # aprobada | pendiente_verificar
    proveedor: ECB
    proveedor_nombre: European Central Bank
    rate_type: reference rate
    reference_family: ecb_information_reference
    usos_permitidos: [INFORMATIONAL_REFERENCE, RISK_PROXY]
    antiguedad_maxima_dias_habiles: 3
    fin_de_semana: [5, 6]       # lunes=0; el calendario es del proveedor
  JPY:
    <<: *ecb                    # mismo proveedor y calendario que GBP
    decimales: 0                # ISO 4217: el yen no tiene unidades menores
  MAD:
    estado: aprobada
    proveedor: BAM
    rate_type: transfer rate
    reference_family: bam_transfer
    usos_permitidos: [INFORMATIONAL_REFERENCE]
    antiguedad_maxima_dias_habiles: 4
    fin_de_semana: [5, 6]
  EGP:
    estado: pendiente_verificar
    nota: "CBE identificado; faltan calendario, cobertura y revisiones."
  AED:
    estado: pendiente_verificar
    nota: "Elegir proveedor y entender rate_type antes de aprobar."
```

> ⚠️ **Un estado mal escrito no es un error de estilo**
> Antes, cualquier valor distinto de `aprobada` —`approved`, `Aprobada`— sacaba la
> divisa del backfill **sin decir nada**. Ahora el vocabulario de estados es
> cerrado y cualquier otro valor aborta la carga. Es la clase de fallo que este
> proyecto persigue: el que no da error.

> 💡 **Por qué días hábiles y no naturales**
> El BCE no publica fines de semana ni festivos TARGET. Medir la antigüedad en
> días naturales convierte cualquier lunes en un dato de tres días y cualquier
> puente en un falso «dato rancio» que aborta la ingesta sin que nada esté roto.
> Lo que importa no es cuántas veces ha amanecido, sino **cuántas publicaciones se
> han perdido**. Los festivos del proveedor todavía no están modelados: por eso los
> límites llevan margen, y la limitación está declarada aquí y en el código.

**EGP / CBE — verificación pendiente.** CBE y `official rate` están
identificados, pero calendario, cobertura y revisiones **no se han perfilado**.
Por eso EGP está `pendiente_verificar` y no entra en ninguna ingesta. Aprobarlo
requiere evidencia y una nueva versión de política.

Para cada entrada aprobada se valida que el proveedor existe, cubre el par, su observación
no supera la antigüedad permitida y su `rate_type` coincide con el aprobado. Un
cambio de proveedor requiere modificar configuración, ADR y análisis de
solapamiento; no es un fallback automático. En días sin publicación, la tabla
observada no inventa fila: una vista de valoración puede arrastrar el último
valor con `es_imputado=true` y `edad_tipo_dias`, pero no lo usa para volatilidad.

`rate_type: null` es rechazo automático. También se rechazan como referencia de
margen los tipos que ya incorporan condiciones comerciales (`counter rate`,
por ejemplo BOJA) o cuya metodología no se haya entendido. `official`,
`transfer`, `indicative`, `FIX`, `commercial bank` y `weighted average` son
familias distintas: estar identificadas no las hace comparables. La configuración
añade `reference_family`, `usos_permitidos`, `antiguedad_maxima_dias_habiles` y
`estado`; solo `estado: aprobada` entra en silver de referencia.

Fuente metodológica: [tipos de referencia del BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html).

### Contrato de esquema (bronze)

```python
class TiposCambioBronze(pa.DataFrameModel):
    fecha_solicitada: Series[str]  # intención/auditoría
    fecha_efectiva: Series[str]    # fecha de observación devuelta
    base:  Series[str]   = pa.Field(isin=["EUR"])
    quote: Series[str]   = pa.Field(str_length={"min_value": 3, "max_value": 3})
    # En el límite JSON se representa como texto decimal y se valida sin float.
    # Antes de Parquet se convierte a decimal128(18, 10); ver docs/05 §0.
    rate:  Series[str]
    provider_key: Series[str]  # ECB, BAM...; política explícita, no inferida
    fecha_proveedor: Series[str]  # igual a fecha_efectiva
    provider_rate: Series[str]
    provider_rate_type: Series[str]
    policy_version: Series[int]   # entero, igual que en config/fx_sources.yml
    antiguedad_dias_naturales: Series[int]
    es_blended: Series[bool] = pa.Field(isin=[False])
    _ingested_at: Series[pa.DateTime]
    _source_url:  Series[str]
    _source_hash: Series[str]
    _pipeline_version: Series[str]
    class Config:
        strict = True
        unique = ["fecha_efectiva", "base", "quote", "provider_key", "policy_version"]
```

Este contrato del MVP no admite tipos derivados sin atribución. Si se incorpora
una paridad fija en el futuro, tendrá una operación y política propias; no se
hará pasar una ausencia de `providers` por una respuesta válida de OP-01.

**Partición:**
`bronze/tipos_cambio/provider={key}/fecha_efectiva=YYYY-MM-DD/`

La petición de rango conserva `request_from`, `request_to`, URL y hash en el
manifiesto de ingesta. `fecha_solicitada` es la fecha de ejecución (*as of*), no
se inventa una fecha solicitada distinta para cada observación del rango.

**Backfill:** peticiones por proveedor y rango; el número se mide contra los
límites reales de la API antes de fijarlo, no se promete “~8” ignorando que hay
varios proveedores.

---

## 2. INE — API JSON Tempus3 (FRONTUR)

### Patrón de URL — 🔒 verificado

```
https://servicios.ine.es/wstempus/js/{ES|EN}/{FUNCION}/{input}[?parámetros]
```

### Funciones relevantes

| Función | Para qué |
|---|---|
| `DATOS_TABLA/{id}` | **Los datos de una tabla** — la que usamos |
| `TABLAS_OPERACION/{op}` | Descubrir los ids de tabla de una operación |
| `SERIES_TABLA/{id}` | Ver las series que componen una tabla |
| `VALORES_VARIABLE/{id}` | Los valores posibles de una variable (p. ej. países) |
| `OPERACIONES_DISPONIBLES` | Catálogo de operaciones estadísticas |
| `PUBLICACIONFECHA_PUBLICACION` | **Calendario de publicación** → clave para modelar el retraso |

### Parámetros

| Parámetro | Qué hace |
|---|---|
| `nult=n` | Últimos n periodos |
| `date=aaaammdd:aaaammdd` | Rango de fechas |
| `det=0\|1\|2` | Nivel de detalle de los metadatos |
| `tip=A\|M\|AM` | `A` = formato legible, `M` = metadatos, `AM` = ambos |
| `tv=id_variable:id_valor` | **Filtro por variable** (repetible) |
| `p=1\|3\|6\|12` | Periodicidad (1 = mensual) |
| `page=n` | Paginación — **máximo 500 resultados por página** |
| `geo=0\|1` | 0 = nacional, 1 = desglose territorial |

### Ejemplos verificados

```
https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/50902
https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/50902?nult=5&tip=A
https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/50913?nult=2&tip=A&tv=3:74&tv=762:304092&tv=70:9003
https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/IPC?det=2&tip=A
https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/IPC251856?date=20230101:20231231&tip=A
```

### Tablas de FRONTUR que nos interesan

| Id | Operación | Contenido | Uso |
|---|---|---|---|
| **10822** | FRONTUR | Turistas según **país de residencia** (mensual, nacional) | Marginal de país (IPF) |
| **13864** | FRONTUR | Turistas según **motivo principal del viaje** | Segmentación |
| **24746** | EGATUR | Gasto según CCAA de destino principal y grupo de país de residencia, **anual** | Semilla estructural lenta del IPF ⭐ |

La tabla **24746 es útil, pero no tiene el grano que se le atribuía**. Verificado
el 05-09-2026 en la ficha oficial: es anual (2016–2025 en la revisión) y publica
grupos de residencia y CCAA agregadas, no 25 países × 17 CCAA × mes. Se usa como
**prior estructural anual**. Para llevarla a cada mes se asume estabilidad
intraanual y se ajusta a las marginales mensuales de FRONTUR. Ese reparto es
estimado y se somete a sensibilidad; nunca se etiqueta como EGATUR observado.

Fuente primaria: [tabla 24746 del INE](https://www.ine.es/jaxiT3/Tabla.htm?t=24746).

Las tablas restantes (turistas por CCAA de destino, por vía de acceso) se
localizan con:

```
https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/FRONTUR?det=2&tip=A
https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/EGATUR?det=2&tip=A
```

> ⚠️ **FRONTUR no desglosa por aeropuerto.** La variable «vía de acceso» agrupa
> todo el transporte aéreo en un solo valor. Verificado el 19-08-2026 contra la
> página de últimos datos del INE. Ver [§0](#0--el-hueco-de-granularidad--léelo-antes-que-nada).

> 💡 **Procedimiento, no lista fija**
> Los ids de tabla del INE cambian cuando reestructuran una operación. En vez de
> hardcodear una lista larga, el módulo `src/fx/ingest/ine.py` **descubre** las
> tablas con `TABLAS_OPERACION` y las casa por nombre, dejando los ids en un
> fichero de configuración versionado. Así, cuando el INE cambie algo, el
> pipeline falla con un mensaje claro en vez de traer datos de otra tabla.

### Trampas del INE

> ⚠️ **1. Paginación.** 500 resultados por página. Una tabla con 60 países × 130
> meses son 7.800 filas → **hay que paginar** o filtrar con `tv=`. Un consumo
> ingenuo trae 500 filas y da por bueno el resultado. Este bug es fácil de no ver.

> ⚠️ **2. `robots.txt`.** El dominio `servicios.ine.es` bloquea algunos agentes
> automáticos. Desde Python con `httpx` y una cabecera `User-Agent` identificable
> funciona; una herramienta que respete `robots.txt` estrictamente puede
> rechazarlo. Sé un buen ciudadano: identifícate y limita la concurrencia.

> ⚠️ **3. Datos provisionales.** Las notas de prensa de FRONTUR se publican
> marcadas como **provisionales** y se revisan meses después. Ver
> [`01-conceptos`](01-conceptos-fundamentales.md#4-datos-que-llegan-tarde-y-revisiones).
> Por eso la ingesta refresca **una ventana móvil de 18 meses**, no solo el mes
> nuevo. El porqué del 18 está en la trampa 5, más abajo.

> ⚠️ **4. Retraso de publicación — medido, no estimado.**
> 🔒 Verificado: la nota de prensa de **junio de 2026** se publicó el **3 de
> agosto de 2026**. Son **~34 días desde el fin del mes de referencia**, es decir
> unas 4–5 semanas. Toda variable derivada de FRONTUR debe desfasarse por ese
> retraso o cometes fuga de datos. Usa `PUBLICACIONFECHA_PUBLICACION` para
> modelarlo con la fecha real de cada mes, no con una constante.

> ⚠️ **5. El calendario de revisiones: una vez al año, en marzo.** ⭐
> La propia nota de prensa lo dice literalmente: *«Los datos publicados hoy son
> provisionales y serán revisados en **marzo del próximo año**»*.
>
> **Esto tiene una consecuencia que rompe el diseño ingenuo.** El dato de **enero
> de 2025** no se revisa hasta **marzo de 2026**: **14 meses después** de su mes
> de referencia. Una ventana móvil de 12 meses **nunca vería esa revisión**.
>
> **Diseño correcto, en dos partes:**
> 1. **Ventana móvil de 18 meses** en la carga diaria (cubre los 14 meses del
>    peor caso, con margen).
> 2. **Recarga anual completa en marzo**, cuando se publica la revisión. Es
>    barato —son pocas filas— y elimina cualquier duda.
>
> Y como la fecha de revisión es **conocida y predecible**, se puede programar en
> vez de descubrirla por accidente. Eso es exactamente lo que distingue un
> pipeline diseñado de uno improvisado.

> 🎯 **Entrevista**
> «Leí el calendario de revisiones de la fuente en vez de suponerlo. El INE revisa
> en marzo del año siguiente, así que el peor caso son 14 meses entre el dato y su
> revisión: una ventana de 12 meses se los perdería. Uso 18 meses más una recarga
> anual programada en marzo.»

> ⚠️ **6. HTTP 200 no significa dato válido.** El 05-09-2026 el catálogo
> `TABLAS_OPERACION` respondió 200 con cuerpo vacío en una comprobación. Cuerpo
> vacío, JSON inválido o cero tablas cuando se esperaba catálogo son fallos; no
> se convierten en una carga vacía correcta.
>
> ⚠️ **7. `tip=A` cambia la forma de la respuesta.** Sin `tip=A` los periodos
> vienen como ids internos de Tempus3; con `tip=A` vienen legibles. **Fija el
> valor de `tip` en el código y no lo cambies** — un cambio de `tip` rompe el
> parser en silencio.

**Partición:**
`bronze/frontur/tabla={id}/anio_mes=YYYY-MM/snapshot_date=YYYY-MM-DD/`.
La revisión no pisa el *vintage* anterior; silver puede responder «qué sabíamos
en esa fecha».

---

## 2 bis. ETR/FAMILITUR — residentes que viajan al extranjero

**Por qué es núcleo.** FRONTUR observa turismo receptor: ayuda a simular la
divisa que la oficina **compra** a visitantes. Para estimar la divisa que la
oficina **vende** a quienes salen de España hace falta turismo emisor. La
Encuesta de Turismo de Residentes (ETR/FAMILITUR) del INE cubre viajes de la
población residente dentro de España y al extranjero, con destino, transporte y
gasto desde 2015.

**Contrato verificado el 05-09-2026:** la tabla **12497**, «Viajes,
pernoctaciones, duración media y gasto por tipo de destino principal», es mensual
y contiene el agregado `Extranjera`. Sirve para anclar el volumen total mensual
de turismo emisor, pero **no separa países extranjeros**. La tabla 76188 aporta
destinos a periodicidad anual, pero mantiene `Extranjero` agregado. Por tanto,
ETR no se presenta como si ofreciera una matriz mensual país de destino.

Para asignar divisa se usa la mezcla anual por país/región de destino de Eurostat
`tour_dem_ttw`. El resultado mensual país/divisa se calcula combinando dos
granos reales —total mensual ETR y estructura anual Eurostat— y se etiqueta
`ESTIMADO`. Debe reconciliar exactamente al total mensual de ETR y conservar el
año de la estructura aplicada.

| Uso | Dato requerido | Limitación |
|---|---|---|
| Volumen VENTA_DIVISA | ETR 12497, agregado `Extranjera` | Total mensual real; no contiene país |
| Asignación de divisa | Eurostat `tour_dem_ttw` anual → país/región → divisa | Reparto estimado; viajes multidestino y destinos que usan EUR/USD |
| Propensión a efectivo | gasto/partidas + parámetro simulado | Gasto turístico no equivale a efectivo cambiado |
| Reparto a aeropuerto | tráfico total AENA como proxy | No hay cruce público destino × aeropuerto; sensibilidad obligatoria |

> ⚠️ **No confundas “la operación tiene datos mensuales” con “este cruce es
> mensual”.** La tabla 12497 fija el total mensual. Eurostat solo aporta la
> estructura anual de destino. Calendario y perfiles distribuyen masa, y el
> resultado se reconcilia de vuelta a ambos agregados. `fecha_publicacion`
> impide fuga temporal.

**Contrato mínimo a perfilar antes de implementar:** literales y códigos de
tabla 12497, unidad, periodo, fecha de publicación, estado provisional y
revisiones; dimensiones y cobertura real de `tour_dem_ttw`. Los ids y el grano
están fijados, pero no se programa el parser hasta congelar una muestra real.

Fuentes primarias: [Encuesta de Turismo de Residentes del INE](https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736176990&idp=1254735576863&menu=ultiDatos),
[tabla 12497](https://www.ine.es/jaxiT3/Tabla.htm?t=12497) y
[metodología de turismo de Eurostat](https://ec.europa.eu/eurostat/web/tourism/methodology).

## 3. AENA — pasajeros por aeropuerto ⭐ (fuente principal de tráfico)

**Esta es la fuente de tráfico aéreo del proyecto.** Verificado el 05-09-2026:
el portal de estadísticas de AENA publica **informes mensuales y anuales por
aeropuerto**, descargables en **PDF y XLS**, **sin registro ni login**. Hay serie
histórica de informes mensuales y anuales.

```
https://www.aena.es/es/estadisticas/inicio.html
https://www.aena.es/es/estadisticas/informes-mensuales.html
https://www.aena.es/es/estadisticas/informes-anuales.html
```

**Lo que aporta el informe mensual abierto:** tres bloques paralelos de
pasajeros, operaciones y carga; hojas `Ranking mensual` y `Ranking acumulado`;
pasajeros **totales que embarcan o desembarcan** y comparativa interanual. No
aporta en ese fichero separación nacional/internacional ni país de residencia.
Los informes detallados requieren registro. Por eso el XLS abierto solo puede
usarse como proxy territorial del IPF.

> ⚠️ **Corrección respecto a la versión anterior de este documento.** Se dijo que
> AENA era «poco manejable» y que Dataestur era la vía práctica. **Es al revés**,
> y la comprobación lo demuestra: AENA da XLS abierto por aeropuerto, y los
> informes de transporte aéreo de Dataestur son PDF (ver §3 bis). La lección
> —que es la lección de todo este documento— es que **verificar cuesta diez
> minutos y equivocarse cuesta una semana**.

### Estrategia de ingesta

Los informes son **un fichero XLS por mes**, no una API. El módulo
`src/fx/ingest/aena.py`:

1. Recorre el listado de informes mensuales y descarga el fichero.
2. Guarda los bytes exactos por hash en `data/raw/aena/ingested_at=.../`.
3. Selecciona solo `Ranking mensual`; nunca mezcla el acumulado.
4. Extrae el bloque de pasajeros, elimina filas de totales y filtra la sección
   de aeropuertos españoles: el libro también contiene Brasil y Reino Unido.
5. Conserva `aeropuerto_literal` y lo casa con un diccionario versionado; ningún
   nombre desconocido se acepta ni se descarta en silencio.
6. Escribe bronze tipado con mes, aeropuerto, pasajeros totales, provisionalidad,
   URL, hash y versión del parser. La limpieza posterior ocurre en silver.

> ⚠️ **El parseo del XLS de AENA es trabajo real, no un `read_excel` y ya.** Los
> informe de julio de 2026 tiene filas de título, cabeceras en dos niveles, tres
> bloques de métricas, totales intercalados y aeropuertos de tres países. **Presupuesta
> medio día para esto en la semana 1** y no te frustres: es exactamente el tipo
> de tarea que ocupa el tiempo real de un ingeniero de datos, y saber hacerlo
> bien es parte de lo que se evalúa.

### Alternativa si el parseo se atasca

**Eurostat `avia_paoc`** da pasajeros para España por tipo de vuelo y cobertura.
No llega a aeropuerto y su definición puede no coincidir exactamente con AENA:
sirve como control de orden de magnitud y tendencia, **no** como igualdad exacta.
La reconciliación interna fuerte es que la suma de los aeropuertos españoles
iguale la fila oficial `Total Aeropuertos Españoles` del propio XLS.

---

## 3 bis. Dataestur (SEGITTUR) — útil, pero no para lo que creíamos

Portal oficial de datos turísticos de España. Agrega en seis categorías:
general, economía, transporte, alojamientos, sostenibilidad (incluye
climatología) y ofrece descarga de los ficheros de sus cuadros de mando.

> ⚠️ **Corrección importante — verificado el 19-08-2026.** Los **informes de
> transporte aéreo** de Dataestur:
> - Se publican **solo en PDF** (uno por aeropuerto y mes, ~28 aeropuertos).
> - Proceden de **ForwardKeys**, procesados por SEGITTUR.
> - Son una **muestra**, no el universo: el propio portal advierte de que «no
>   incluye la totalidad de las búsquedas, reservas, capacidades y tráfico
>   aéreo».
>
> **Consecuencia: no sirven como fuente de pasajeros.** Usar una muestra de un
> proveedor privado como si fuera el tráfico total sería un error de fondo, no de
> forma. **Los pasajeros salen de AENA (§3).**

**Para qué sí sirve Dataestur en este proyecto:**

| Dato | Uso |
|---|---|
| Gasto turístico y llegadas (cuadros de mando) | Contraste con INE |
| **Valores climatológicos** | Variable predictora de segundo orden |
| Capacidad aérea programada | Variable adelantada, si se consigue en formato tabular |

### Cómo se accede

El portal expone una API que devuelve **ficheros xlsx** de sus cuadros de mando.
El flujo documentado es:

1. Seleccionar el conjunto de datos en el portal.
2. Pulsar **"Pruébalo"** y definir los parámetros de consulta.
3. El portal **genera el `curl` y la Request URL**.
4. Esa URL se pega en el módulo de ingesta y ya se descarga automáticamente.

> ⚠️ **No inventes la URL.** La documentación pública **no** publica un patrón de
> endpoint estable; se obtiene con el generador del portal. Cuando tengas las
> URLs, **anótalas en `config/dataestur_endpoints.yml`** con la fecha en que las
> obtuviste. Este documento no las inventa a propósito: un endpoint inventado en
> una spec es peor que un hueco declarado.

Contacto oficial para dudas de la API: `dataestur@segittur.es`.
Existe además un PDF de *buenas prácticas de uso de la API* en el propio portal.

### Ingesta de xlsx: patrón

```python
# Descargar → hash → guardar snapshot solo si cambió
contenido = httpx.get(url, timeout=120).content
h = hashlib.sha256(contenido).hexdigest()[:16]
destino = BRONZE / f"dataestur_{dataset}" / f"snapshot_date={hoy}" / f"{h}.xlsx"
if not existe_hash_previo(dataset, h):
    guardar(destino, contenido)
```

> 💡 **Por qué guardar por hash**
> Los ficheros completos se republican enteros aunque solo cambie una celda.
> Guardar un snapshot solo cuando el hash cambia te da un historial de versiones
> sin duplicar gigas, y te dice **exactamente** qué día cambió el dato — que es
> justo lo que necesitas para el análisis de revisiones.

### Trampas del xlsx

> ⚠️ Filas de título antes de la cabecera, celdas combinadas, totales
> intercalados entre los datos, notas al pie dentro del rango, y a veces el
> separador decimal como coma en columnas numéricas. **Todo esto va en silver, no
> en bronze**: bronze guarda el xlsx tal cual. Y la limpieza se valida con
> Pandera: si el fichero cambia de forma, falla.

---

## 4. Calendario de festivos

Variable predictora de primer orden, y de las que más aportan al modelo.

**Qué hace falta:**
- Festivos **nacionales y autonómicos** de España (por CCAA de la oficina).
- Festivos y **vacaciones escolares de los países emisores**: Reino Unido
  (*half-term*, *bank holidays*), Alemania (por Land), Francia (zonas A/B/C),
  Italia (*ferragosto*), Países Bajos, países nórdicos.

**Implementación:** la librería `holidays` de Python cubre España **con desglose
por comunidad autónoma** (🔒 confirmado: ~18 subdivisiones, con categoría `BANK`
además de la pública, y textos en español) y la mayoría de países emisores. Las
vacaciones escolares británicas y las zonas francesas conviene meterlas a mano en
un CSV semilla versionado: son pocas filas y de altísimo valor predictivo.

> ⚠️ **No hardcodees los códigos de subdivisión: verifícalos en ejecución.**
> Los códigos que usa `holidays` para las comunidades **no coinciden siempre con
> ISO 3166-2:ES**, y la lista ha cambiado entre versiones. Un código mal mapeado
> asigna los festivos de una comunidad a otra **sin dar ningún error**, y eso
> contamina una variable predictora importante.
>
> ```python
> import holidays
> print(sorted(holidays.utils.list_supported_countries()["ES"]))
> ```
>
> **Ejecuta esto el primer día**, compara con tu lista de CCAA, y si falta alguna
> relevante para el proyecto —**Canarias es crítica aquí**, por el peso de sus
> aeropuertos— resuélvela con la semilla CSV. Y añade un **test que falle** si el
> mapeo no cubre el 100 % de las CCAA con oficina.

```
data/seeds/festivos_paises_emisores.csv
  pais_iso2, fecha, tipo, nombre
  GB, 2026-02-16, escolar, Half-term February
  FR, 2026-04-11, escolar, Vacances de printemps zone C
```

> 💡 **La variable que casi nadie mete.** La demanda de libras en Málaga la marca
> el calendario **británico**, no el español. Cruzar el calendario del país
> emisor con la demanda de su divisa es el detalle de dominio que convierte un
> proyecto genérico en uno pensado.

---

## 5. Eurostat — dos datasets, dos comportamientos muy distintos

### 5.1 `avia_paoc` — ✅ verificado y rápido

Pasajeros aéreos por tipo de vuelo, cobertura de transporte y país.

```
https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/avia_paoc?format=JSON&lang=EN&freq=M&geo=ES&time=2025-07
```

🔒 Respondió correctamente el 19-08-2026 con **JSON-stat 2.0**. Claves de primer
nivel: `version`, `class`, `label`, `source`, `updated`, `value`, `id`, `size`,
`dimension`, `extension`. Dimensiones: `freq`, `unit`, `tra_meas`, `tra_cov`,
`schedule`, `geo`, `time`.

**Uso en el proyecto: control cruzado** de los totales nacionales de AENA.

### 5.2 `avia_par_es` — 🟠 solo por descarga masiva

Pasajeros por **par de aeropuertos**. Sería el dataset ideal (da la ruta, y por
tanto el país de origen del vuelo), pero:

> ⚠️ **Dio *timeout* en dos intentos independientes** (19-08-2026), incluso
> filtrando por `airp_pr`, `time` y `tra_meas`. `avia_paoc` responde al instante
> con la misma API, así que el problema es el tamaño de este dataset concreto, no
> la red ni el servicio.

**Decisión: no usar la API de consulta para este dataset.** Si se integra, se
hace por el **servicio de descarga masiva (*bulk download*)** de Eurostat, que
entrega el fichero TSV comprimido completo, y se filtra en local.

> 💡 **Esto es una decisión de arquitectura, no una incidencia.** Cuando un
> endpoint de consulta es inestable para un volumen dado, la respuesta correcta
> es descargar el bloque entero una vez y filtrar en local, no reintentar en
> bucle. Reconocer el patrón «esto quiere bulk, no query» es criterio de
> ingeniería.

**Y si aun así se atasca: descártalo.** `avia_par_es` es una mejora marginal
sobre AENA + IPF. Añadir una dependencia frágil por una ganancia pequeña es mala
ingeniería. Está catalogado como **opcional** por esa razón.

---

## 6. OpenSky — 🟡 uso limitado, y explicar por qué

**Ha cambiado, y esto invalida el uso que parecería obvio.** Situación a agosto
de 2026:

- Desde el **18 de marzo de 2026**, la autenticación básica usuario/contraseña ya
  **no está soportada**: ahora es **OAuth2 client credentials**.
- Los usuarios normales solo pueden recuperar datos de **hasta 1 hora en el
  pasado**.
- Casi todos los endpoints consumen **créditos de API**.
- El acceso histórico amplio está **reservado a investigadores institucionales**.

**Traducción: no hay histórico descargable.** Solo puedes recolectar desde hoy
hacia delante.

**Decisión: OpenSky no es la columna vertebral del proyecto.** Puede ser un
extra bonito: un recolector que corre cada hora y, en dos meses, te ha construido
tu propio dataset de llegadas reales.

> 🎯 **Entrevista**
> Esto es en sí una historia que cuenta bien: «evalué OpenSky como fuente, vi que
> el cambio de política de marzo de 2026 elimina el acceso histórico para
> usuarios normales, y en vez de forzarlo monté un recolector incremental propio
> y apoyé el histórico en Dataestur.» Demuestra que verificas fuentes antes de
> construir sobre ellas, que es exactamente lo que hunde proyectos reales.

---

## 7. Corpus normativo (Fase 7)

Todo público y descargable en PDF/HTML del BOE y EUR-Lex:

| Documento | Contenido |
|---|---|
| **Ley 10/2010** | Prevención del blanqueo de capitales y financiación del terrorismo |
| **RD 304/2014** | Reglamento que la desarrolla |
| **Reglamento (UE) 2023/1113** | Transferencias de fondos y criptoactivos; derogó el 2015/847 desde el 30-12-2024 |
| **Paquete AML 2024** | Reglamento 2024/1624, Directiva 2024/1640 y Reglamento 2024/1620, con fechas de aplicación/transposición |
| Normativa europea anterior | Corpus histórico separado, nunca recuperado como derecho actual sin filtro temporal |
| Circulares y guías del **SEPBLAC** | Criterios del supervisor español |

> 💡 **Por qué este corpus es ideal para RAG**
> Ya viene estructurado en artículos y apartados: unidades semánticas naturales.
> Eso permite comparar el troceado por artículo contra el troceado por tamaño
> fijo y **demostrar con números** cuál gana. Ver
> [`10-rag-normativo.md`](10-rag-normativo.md).

Cada descarga conserva fecha de corte, versión, vigencia, URL ELI/BOE y hash.
Los textos consolidados del BOE facilitan la consulta pero son informativos; la
respuesta enlaza la publicación oficial y no se presenta como asesoramiento.

---

## 8. Datasets de referencia para AML (Fase 6)

| Dataset | Tamaño | Uso |
|---|---|---|
| **SAML-D** (Berkan Oztas, Kaggle) | 12 variables, **28 tipologías** de blanqueo, con países e instrumentos de riesgo | Benchmark principal: comparar tu detector contra etiquetas conocidas |
| **IBM AML** (Kaggle) | De ~700 k nodos / 7 M aristas (LI-Small) a ~180 M aristas (Large) | Si haces la parte de grafos / GNN |

**Uso previsto:** no sustituyen a tus transacciones simuladas. Sirven como
**banco de pruebas con etiquetas reales** para calibrar el detector, y luego
aplicas el detector calibrado a tus datos del dominio. Empieza por **SAML-D** o
por **IBM HI-Small**; las variantes Large no aportan nada aquí y tardan horas.

---

## 9. Licencias y atribución

| Fuente | Condiciones |
|---|---|
| INE | Reutilización libre citando la fuente |
| **AENA** | Informes públicos; conservar URL/fecha y revisar las condiciones vigentes antes de redistribuir el XLS |
| Dataestur / SEGITTUR | Revisar aviso de reutilización de cada recurso. Los informes con datos de **ForwardKeys** no se redistribuyen sin permiso compatible |
| Frankfurter v2 | API open source; atribuir también los proveedores concretos devueltos por cada fila y revisar sus condiciones |
| Eurostat | Reutilización libre citando la fuente |
| OpenSky | Revisar términos y nivel de cuenta vigentes antes de usar o redistribuir histórico |
| BOE / EUR-Lex | Conservar identificador, versión, fecha y aviso de reutilización del portal |
| SAML-D / IBM AML | La ficha/licencia concreta del dataset manda; Kaggle no concede una licencia única para todos |

**En el README va una sección de atribución.** No cuesta nada y es lo correcto.

---

## 10. Checklist antes de integrar cualquier fuente nueva

- [ ] ¿Responde el endpoint **hoy**? (llamada real, no suposición)
- [ ] ¿Cuál es el **grano** real del dato?
- [ ] ¿Cuál es el **retraso de publicación**?
- [ ] ¿**Revisa** los datos publicados? ¿Con qué frecuencia?
- [ ] ¿Hay **paginación**? ¿Cuál es el límite?
- [ ] ¿Hay **rate limit** o cupo?
- [ ] ¿Requiere **auth**? ¿Ha cambiado la política recientemente?
- [ ] ¿Cuánto **histórico** hay disponible de verdad?
- [ ] ¿Cuál es la **licencia**?
- [ ] ¿Se puede versionar o redistribuir el dato, o solo el código de descarga?
- [ ] ¿Qué **contrato Pandera** describe su respuesta?

> Este checklist existe porque **saltárselo es el fallo más caro del proyecto**:
> construir tres semanas sobre una fuente que resulta no tener el grano o el
> histórico que asumías.

---

Siguiente: [`05-modelo-de-datos.md`](05-modelo-de-datos.md)

## Fuentes

- [Frankfurter — documentación de la API](https://frankfurter.dev/)
- [INE — Referencia de la API JSON](https://www.ine.es/dyngs/DAB/index.htm?cid=1100)
- [INE — Obtener datos de una tabla](https://www.ine.es/dyngs/DAB/index.htm?cid=1102)
- [INE — Otros casos de uso](https://www.ine.es/dyngs/DAB/index.htm?cid=1103)
- [INE — tabla 10822, turistas por país de residencia](https://www.ine.es/jaxiT3/Tabla.htm?t=10822)
- [INE — tabla 13864, turistas por motivo del viaje](https://www.ine.es/jaxiT3/Tabla.htm?t=13864)
- [datos.gob.es — ficha de la tabla 10822 (identificador API)](https://datos.gob.es/es/catalogo/ea0042823-numero-de-turistas-segun-pais-de-residencia-mensual-nacional-movimientos-turisticos-en-fronteras-identificador-api-108221)
- [Dataestur — API de datos](https://www.dataestur.es/apidata/)
- [Dataestur — información de transporte aéreo de pasajeros](https://www.dataestur.es/transporte/informacion-de-transporte-aereo-de-pasajeros/)
- [Dataestur — informes de datos de transporte aéreo (blog)](https://www.dataestur.es/blog/informes_datos_transporte_aereo_indicadores/)
- [AENA — estadísticas de tráfico aéreo](https://www.aena.es/es/estadisticas/inicio.html)
- [AENA — informes mensuales](https://www.aena.es/es/estadisticas/informes-mensuales.html)
- [INE — FRONTUR, últimos datos y tablas disponibles](https://www.ine.es/dyngs/INEbase/es/operacion.htm?c=Estadistica_C&cid=1254736176996&menu=ultiDatos&idp=1254735576863)
- [datos.gob.es — EGATUR tabla 24746, gasto por CCAA y país de residencia](https://datos.gob.es/es/catalogo/ea0042823-gasto-de-los-turistas-internacionales-segun-comunidad-autonoma-de-destino-principal-y-pais-de-residencia-eg-identificador-api-24746)
- [Eurostat — API de difusión (`avia_paoc`, verificado)](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/avia_paoc?format=JSON&lang=EN&freq=M&geo=ES&time=2025-07)
