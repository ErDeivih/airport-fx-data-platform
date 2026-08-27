# 05 — Modelo de datos

> Este documento es un **contrato**. Si el código no lo cumple, o el código está
> mal o hay que actualizar la spec conscientemente, en su propio commit.

## 0. Convenciones transversales

| Elemento | Convención |
|---|---|
| Idioma | Nombres en **español**, `snake_case` |
| Claves subrogadas | Sufijo `_sk`, entero |
| Claves naturales | Sufijo `_nk` |
| Claves foráneas | `<dimension>_sk` |
| Flags | Prefijo `es_` (`es_actual`, `es_festivo`) |
| Fechas | `DATE`; instantes `TIMESTAMP` en **UTC**, con columna aparte de hora local |
| Importes | `DECIMAL(18,2)` — **nunca `FLOAT` para dinero** |
| Tipos de cambio | `DECIMAL(18,6)` |
| Metadatos técnicos | Prefijo `_` (`_ingested_at`, `_source_hash`) |
| Códigos de país | **ISO 3166-1 alpha-2** |
| Códigos de divisa | **ISO 4217** |

> ⚠️ **`DECIMAL`, no `FLOAT`, para dinero.** `0.1 + 0.2 != 0.3` en coma
> flotante. Sobre millones de transacciones los redondeos se acumulan y los
> totales no cuadran con los detalles por céntimos. Es un clásico que en una
> entrevista de datos financieros se pregunta.

---

## 1. 🥉 Capa Bronze

**Regla:** copia fiel de la fuente + metadatos. Nada más.

### Metadatos obligatorios en toda tabla bronze

| Columna | Tipo | Significado |
|---|---|---|
| `_ingested_at` | `TIMESTAMP` (UTC) | Cuándo se trajo |
| `_source_url` | `VARCHAR` | De dónde exactamente |
| `_source_hash` | `VARCHAR` | SHA-256 del payload crudo |
| `_pipeline_version` | `VARCHAR` | SHA corto del commit que lo generó |

> 💡 **`_pipeline_version`** es lo que te permite responder «este dato raro,
> ¿lo generó el código antes o después de arreglar aquel bug?». Cuesta dos líneas
> y ahorra tardes enteras.

### Tablas

| Tabla | Partición | Origen |
|---|---|---|
| `bronze/tipos_cambio` | `provider={key}/fecha_efectiva=YYYY-MM-DD` | Frankfurter v2 filtrado y expandido |
| `bronze/frontur` | `tabla={id}/anio_mes=YYYY-MM` | INE Tempus3 |
| `bronze/egatur` | `anio_mes=YYYY-MM` | INE Tempus3, tabla 24746 |
| `bronze/aena` | `anio_mes=YYYY-MM` | AENA (xls original, sin transformar) |
| `bronze/dataestur_gasto` | `snapshot_date=YYYY-MM-DD` | Dataestur (xlsx) |
| `bronze/dataestur_clima` | `snapshot_date=YYYY-MM-DD` | Dataestur (xlsx) |
| `bronze/festivos` | `anio=YYYY` | `holidays` + semillas |

---

## 2. Capa Silver 🥈

**Regla:** una tabla por fuente, limpia y tipada. **Sin cruzar fuentes.**

### `silver_tipos_cambio`

Grano observado: **una divisa × una fecha de observación × proveedor aprobado ×
versión de política**. La serie diaria rellenada para valoración se genera aparte.

| Columna | Tipo | Notas |
|---|---|---|
| `fecha_solicitada` | `DATE` | Día pedido; linaje, no fecha de observación |
| `fecha_efectiva` | `DATE` | Fecha que devuelve la fuente; forma parte del grano |
| `divisa_iso` | `VARCHAR(3)` | ISO 4217 |
| `tipo_eur` | `DECIMAL(18,6)` | Unidades de divisa por 1 EUR |
| `provider_key` | `VARCHAR` | `ECB`, `BAM`…; uno solo por política de referencia |
| `fecha_proveedor` | `DATE` | Fecha dentro de `providers[0]`; debe coincidir con `fecha_efectiva` |
| `provider_rate_type` | `VARCHAR` | `reference rate`, `transfer rate`…; significado económico trazado |
| `reference_family` | `VARCHAR` | Familia metodológica; define qué comparaciones están permitidas |
| `policy_version` | `INTEGER` | Versión del mapa divisa → proveedor; entero, igual que en `config/fx_sources.yml` |
| `uso_permitido` | `VARCHAR[]` | `RISK_PROXY`, `INFORMATIONAL_REFERENCE`; `VALUATION_ONLY` para fallback excepcional |
| `variacion_pct_1obs` | `DECIMAL(10,6)` | Entre observaciones consecutivas de la misma política |
| `volatilidad_30obs` | `DECIMAL(10,6)` | Sin valores rellenados ni cambio silencioso de proveedor |

**Tests dbt:** `unique` sobre
(`fecha_efectiva`,`divisa_iso`,`provider_key`,`policy_version`); `not_null` en todas;
`tipo_eur > 0`; proveedor igual al configurado; ECB para toda divisa cubierta
por la política primaria; `fecha_proveedor = fecha_efectiva`; antigüedad entre
`fecha_solicitada` y `fecha_efectiva` dentro del máximo;
`provider_rate_type is not null`; el proveedor `BLENDED` nunca entra en volatilidad
ni spread/margen. No se exige una fila
por día natural en la tabla observada.

> ⚠️ Ver [`04-fuentes`](04-fuentes-de-datos.md#calendario-y-mezcla-de-proveedores-verificado):
> la serie blended combina calendarios, antigüedades y tipos de tasa. La tabla diaria de valoración puede
> rellenar el último tipo y marcar `es_imputado`; esos valores no entran en la
> volatilidad.

### `silver_frontur_turistas`

Grano: **país de residencia × mes**.

| Columna | Tipo | Notas |
|---|---|---|
| `anio_mes` | `DATE` | Primer día del mes |
| `pais_iso2` | `VARCHAR(2)` | Normalizado desde el literal del INE |
| `turistas` | `INTEGER` | |
| `es_provisional` | `BOOLEAN` | |
| `fecha_publicacion` | `DATE` | De `PUBLICACIONFECHA_PUBLICACION` |
| `lag_publicacion_dias` | `INTEGER` | `fecha_publicacion − fin de mes` |
| `_version_dato` | `INTEGER` | 1 = primera publicación, 2 = primera revisión… |

> 💡 **`lag_publicacion_dias` no es decoración.** Es la columna que el módulo de
> forecasting usa para desfasar la variable y no cometer fuga de datos. Sin ella,
> el desfase se hace "a ojo" y a ojo es mal.

**Test específico:** el mapeo de literales del INE a ISO2 debe cubrir el **100 %**
de los valores. Un país sin mapear se convierte en `null` y desaparece del
análisis en silencio → test `not_null` sobre `pais_iso2` **más** un test de
cobertura del diccionario.

### `silver_egatur_gasto` — la semilla del IPF ⭐

Grano: **CCAA × país de residencia × mes**.

| Columna | Tipo | Notas |
|---|---|---|
| `anio_mes` | `DATE` | |
| `ccaa_codigo` | `VARCHAR(2)` | |
| `pais_iso2` | `VARCHAR(2)` | |
| `gasto_eur` | `DECIMAL(18,2)` | |
| `es_suprimido` | `BOOLEAN` | Celda vacía por secreto estadístico |

> ⚠️ **Las celdas suprimidas por secreto estadístico no son ceros.** El INE
> oculta valores con muestra insuficiente. Si entran al IPF como cero, esa
> combinación CCAA×país **nunca podrá recibir masa**, y estarás afirmando que
> ningún finlandés visita Extremadura. Tratamiento: marcarlas con
> `es_suprimido` y sustituirlas por un valor pequeño (*smoothing*) antes del
> IPF, **declarando el criterio usado**.

### `silver_etr_viajes_emisores`

Grano: **destino publicado × periodo oficial × tabla/serie**. No se fuerza mes
si el cruce elegido solo está disponible por trimestre.

| Columna | Tipo | Notas |
|---|---|---|
| `periodo_inicio`, `periodo_fin` | `DATE` | Límites reales del dato |
| `periodicidad` | `VARCHAR` | `MENSUAL`, `TRIMESTRAL` o `ANUAL` |
| `destino_codigo`, `destino_literal` | `VARCHAR` | Código normalizado y literal conservado |
| `viajes` | `DECIMAL(18,2)` | Unidad exacta guardada; encuesta, no transacciones de cambio |
| `gasto_eur` | `DECIMAL(18,2)` | Solo si existe en el mismo contrato de tabla |
| `fecha_publicacion` | `DATE` | Imprescindible para evitar fuga temporal |
| `es_provisional`, `_version_dato` | | Revisión trazable |
| `tabla_ine_id`, `unidad` | `VARCHAR` | Linaje del cruce elegido |

**Tests:** periodo válido; periodicidad aceptada; destino normalizable; unidad
estable; no mezclar una serie mensual y otra trimestral bajo la misma clave;
reconciliación con el total de viajes al extranjero del periodo.

### `silver_pasajeros_aeropuerto`

Grano: **aeropuerto × mes**. Origen: **AENA** (no Dataestur — ver
[`04-fuentes §3`](04-fuentes-de-datos.md#3-aena--pasajeros-por-aeropuerto--fuente-principal-de-tráfico)).

| Columna | Tipo |
|---|---|
| `anio_mes` | `DATE` |
| `aeropuerto_iata` | `VARCHAR(3)` |
| `pasajeros_total` | `INTEGER` |
| `pasajeros_internacional` | `INTEGER` |
| `ccaa_codigo` | `VARCHAR(2)` |

### `silver_calendario_festivos`

Grano: **día × ámbito** (nacional, CCAA, o país emisor).

---

## 3. 🥇 Capa Gold — esquema en estrella

```
                    dim_fecha
                        │
    dim_divisa ─── fct_transacciones ─── dim_oficina
                    │       │
         dim_pais ──┘       └── dim_cliente
```

### `dim_fecha`

Grano: **un día natural**. Continua, sin huecos, de 2018-01-01 a 2027-12-31.

| Columna | Tipo | Notas |
|---|---|---|
| `fecha_sk` | `INTEGER` | `YYYYMMDD` |
| `fecha` | `DATE` | |
| `anio`, `mes`, `dia` | `SMALLINT` | |
| `trimestre` | `SMALLINT` | |
| `semana_iso` | `SMALLINT` | |
| `dia_semana` | `SMALLINT` | 1 = lunes |
| `nombre_dia`, `nombre_mes` | `VARCHAR` | En español |
| `es_findesemana` | `BOOLEAN` | |
| `es_festivo_nacional` | `BOOLEAN` | |
| `es_puente` | `BOOLEAN` | Laborable entre festivo y finde |
| `temporada` | `VARCHAR` | `ALTA`/`MEDIA`/`BAJA` |
| `dias_a_festivo` | `SMALLINT` | Distancia al festivo más cercano |

> ⚠️ **Los festivos autonómicos y los del país emisor no van aquí.** Dependen de
> la CCAA de la oficina y del país del cliente, y `dim_fecha` solo tiene la
> fecha. Meterlos rompería el grano. Van en tablas puente:
> `br_festivo_ccaa` (fecha × CCAA) y `br_festivo_pais` (fecha × país).

Tampoco hay un `es_dia_habil_bce` universal: BAM, CBE y ECB tienen calendarios
distintos. La existencia de una observación se representa en
`silver_tipos_cambio` por proveedor y fecha efectiva; una vista diaria puede
marcar `es_imputado`, pero no convierte esa imputación en publicación real.

### `dim_oficina` — SCD tipo 2

| Columna | Tipo | Notas |
|---|---|---|
| `oficina_sk` | `INTEGER` | Clave subrogada |
| `oficina_nk` | `VARCHAR` | Código de negocio, estable |
| `nombre` | `VARCHAR` | |
| `aeropuerto_iata` | `VARCHAR(3)` | |
| `aeropuerto_nombre` | `VARCHAR` | |
| `terminal` | `VARCHAR` | |
| `zona` | `VARCHAR` | `LLEGADAS`/`SALIDAS`/`TRANSITO` |
| `ciudad`, `provincia`, `ccaa` | `VARCHAR` | |
| `tipo_trafico` | `VARCHAR` | `HUB`/`VACACIONAL`/`REGIONAL` |
| `valido_desde`, `valido_hasta` | `DATE` | `9999-12-31` = vigente |
| `es_actual` | `BOOLEAN` | |

> 💡 **`tipo_trafico`** es una variable de segmentación potente: un hub como
> Madrid tiene una mezcla de divisas y una estacionalidad radicalmente distintas
> de un aeropuerto vacacional como Palma. Los modelos jerárquicos la aprovechan.

### `dim_divisa` — SCD tipo 2

| Columna | Tipo | Notas |
|---|---|---|
| `divisa_sk` | `INTEGER` | |
| `divisa_iso` | `VARCHAR(3)` | |
| `nombre`, `simbolo` | `VARCHAR` | |
| `region`, `pais_principal_iso2` | `VARCHAR` | |
| `es_exotica` | `BOOLEAN` | **No** está en las 31 de referencia del BCE |
| `decimales` | `SMALLINT` | JPY = 0, KWD = 3 |
| `denominacion_minima` | `DECIMAL` | El billete más pequeño |

> ⚠️ **`decimales` y `denominacion_minima` no son adorno.** El yen no tiene
> céntimos: redondear a 2 decimales genera importes imposibles. Y el efectivo
> solo existe en denominaciones de billete: no puedes entregar 47 £ si el billete
> mínimo es de 5 £. **El simulador y la política de inventario tienen que
> respetar esto**, o los resultados no son creíbles ante nadie del sector.

### `dim_pais`

| Columna | Tipo |
|---|---|
| `pais_sk`, `pais_iso2`, `pais_iso3` | |
| `nombre` | |
| `divisa_principal_iso` | |
| `continente`, `region` | |
| `es_ue`, `es_zona_euro` | `BOOLEAN` |
| `es_alto_riesgo_gafi` | `BOOLEAN` ← para AML |

### `dim_cliente` (sintética, para AML)

| Columna | Tipo | Notas |
|---|---|---|
| `cliente_sk` | `BIGINT` | |
| `segmento` | `VARCHAR` | `TURISTA`/`RECURRENTE`/`NEGOCIO` |
| `pais_residencia_iso2` | `VARCHAR(2)` | |
| `fecha_alta` | `DATE` | |
| `es_pep` | `BOOLEAN` | Persona con responsabilidad pública (simulado) |

> ⚠️ **Sin datos personales, ni siquiera falsos con pinta de reales.** Nada de
> nombres, DNIs ni direcciones aunque sean inventados: un dataset con formato de
> DNI español real es una mala idea en un repo público. Solo identificadores
> numéricos y atributos categóricos.

### `fct_transacciones` ⭐

**Grano: una operación de cambio de divisa individual.**

| Columna | Tipo | Aditividad |
|---|---|---|
| `transaccion_sk` | `BIGINT` | — |
| `fecha_sk` | `INTEGER` | FK |
| `oficina_sk` | `INTEGER` | FK |
| `divisa_sk` | `INTEGER` | FK |
| `pais_cliente_sk` | `INTEGER` | FK |
| `cliente_sk` | `BIGINT` | FK |
| `ts_local` | `TIMESTAMP` | — |
| `hora` | `SMALLINT` | — |
| `sentido` | `VARCHAR` | `COMPRA_DIVISA`/`VENTA_DIVISA` (perspectiva de la oficina) |
| `canal` | `VARCHAR` | `MOSTRADOR`/`ONLINE`/`ATM` |
| `importe_eur` | `DECIMAL(18,2)` | ✅ **aditiva** |
| `importe_divisa` | `DECIMAL(18,6)` | ✅ aditiva *dentro de una divisa*; la escala no se limita a céntimos |
| `tipo_aplicado` | `DECIMAL(18,6)` | ❌ **no aditiva** |
| `tipo_referencia` | `DECIMAL(18,10)` | ❌ no aditiva; conserva la convención base/cotizada |
| `proveedor_referencia` | `VARCHAR` | Proveedor o política de proveedores utilizada |
| `version_politica_tipo` | `VARCHAR` | Reproduce qué mapa divisa → proveedor se aplicó |
| `tipo_referencia_imputado` | `BOOLEAN` | Si es `true`, no se usa para volatilidad ni para afirmar margen observado |
| `margen_eur` | `DECIMAL(18,2)` | ✅ aditiva |
| `margen_pct` | `DECIMAL(10,6)` | ❌ **no aditiva** |
| `spread_vs_referencia_pct` | `DECIMAL(10,6)` | Solo comparable dentro de la misma `reference_family`; no es margen contable |
| `_es_sintetico` | `BOOLEAN` | Siempre `true`. **Explícito a propósito** |

> ⚠️ **`importe_divisa` es aditiva solo dentro de una misma divisa.** Sumar
> 1.000 JPY + 1.000 GBP da 2.000 de nada. En Power BI, la medida
> `SUM(importe_divisa)` debe estar **oculta** o protegida, y el KPI por defecto
> debe ser `importe_eur`. Es un error que aparece en dashboards reales.

> 💡 **`_es_sintetico`** viaja con el dato hasta el dashboard, donde se muestra
> como un aviso. La honestidad no es solo del README: es del sistema.

> ⚠️ El proyecto puede simular `margen_eur`, pero no presentarlo como margen
> observado del sector. ECB es informativo; BAM es `transfer rate`; CBE es
> `official rate`. Un ranking cruzado de `spread_vs_referencia_pct` entre esas
> familias compara metodologías distintas. Power BI lo bloquea o lo segmenta por
> `reference_family`.

**Tests dbt obligatorios:**
- `unique` sobre `transaccion_sk`
- `relationships` de cada FK contra su dimensión (**detecta huérfanos**)
- `accepted_values` en `sentido` y `canal`
- `importe_eur > 0`
- `margen_eur` dentro del guardarraíl **configurado para el escenario sintético**;
  no se presenta como un rango legal ni como una cifra observada del sector
- Reconciliación por separado: `COMPRA_DIVISA` con FRONTUR/EGATUR y
  `VENTA_DIVISA` con ETR/FAMILITUR, cada una con su tolerancia

### `fct_flujos_diarios`

**Grano: oficina × divisa × día.** Es la tabla que consume el forecast y evita
usar «demanda» para dos movimientos de stock opuestos.

| Columna | Tipo | Notas |
|---|---|---|
| `fecha_sk`, `oficina_sk`, `divisa_sk` | | FK |
| `n_compras_divisa`, `n_ventas_divisa` | `INTEGER` | ✅, pero no se compensan |
| `compras_divisa_eur` | `DECIMAL(18,2)` | ✅; entrada orgánica de stock extranjero |
| `ventas_divisa_eur` | `DECIMAL(18,2)` | ✅; salida de stock extranjero y objetivo principal del forecast |
| `compras_divisa_unidades`, `ventas_divisa_unidades` | `DECIMAL(18,6)` | ✅ solo dentro de la misma divisa |
| `flujo_neto_divisa_unidades` | `DECIMAL(18,6)` | compras − ventas; descriptivo, no mide servicio |
| `margen_eur` | `DECIMAL(18,2)` | ✅ |
| `ticket_medio_eur` | `DECIMAL(18,2)` | ❌ no aditiva |

> ⚠️ **Serie continua obligatoria.** Esta tabla debe tener **una fila por cada
> combinación oficina × divisa × día**, con **cero** donde no hubo operaciones.
> Si generas solo los días con actividad, el modelo de series temporales verá
> huecos donde en realidad hubo demanda nula, y aprenderá algo distinto de la
> realidad. La demanda intermitente **necesita los ceros explícitos**.
>
> Se consigue con un `CROSS JOIN` de `dim_fecha` × combinaciones activas, y un
> `LEFT JOIN` a las transacciones. **Test:** el número de filas debe ser
> exactamente `días × combinaciones_activas`.

### `fct_saldo_diario`

**Grano: oficina × divisa × día.** Métricas **semi-aditivas**.

| Columna | Notas |
|---|---|
| `saldo_apertura_unidades`, `saldo_cierre_unidades` | ⚠️ **semi-aditivas**: se suman entre oficinas dentro de la misma divisa, **no** en el tiempo |
| `compras_divisa_unidades`, `reposiciones_unidades` | ✅ entradas aditivas dentro de la divisa; nunca se fusionan |
| `ventas_solicitadas_unidades`, `ventas_atendidas_unidades` | ✅ demanda bruta y salida efectiva; su diferencia debe reconciliar |
| `ventas_no_atendidas_unidades` | ✅ `solicitadas − atendidas`; no mueve stock |
| `retiradas_tesoreria_unidades` | ✅ salida distinta de una venta a cliente |
| `hubo_ruptura` | `BOOLEAN` |
| `ventas_no_atendidas_eur` | ✅ aditiva; denominador de fill rate = ventas solicitadas |

> ⚠️ En DAX, el saldo se agrega con `LASTNONBLANKVALUE`, nunca con `SUM` sobre el
> tiempo. Ver [`07-powerbi.md`](07-powerbi.md).

La reconciliación diaria obligatoria, en **unidades de la divisa**, es:

`saldo_cierre_unidades = saldo_apertura_unidades + compras_divisa_unidades + reposiciones_unidades - ventas_atendidas_unidades - retiradas_tesoreria_unidades`

`ventas_solicitadas_unidades = ventas_atendidas_unidades + ventas_no_atendidas_unidades`. El orden de los
eventos se conserva en la simulación intradiaria: dos días con el mismo flujo
neto pueden tener niveles de servicio distintos.

---

## 4. Diccionario de tests de calidad

| Nivel | Test | Herramienta |
|---|---|---|
| Estructura | Columnas, tipos, `strict` | Pandera (ingesta) |
| Unicidad | Claves primarias | `dbt: unique` |
| Nulos | Campos obligatorios | `dbt: not_null` |
| Dominio | Valores permitidos | `dbt: accepted_values` |
| Integridad | Sin huérfanos | `dbt: relationships` |
| Rango | Importes y tipos plausibles | `dbt_utils: accepted_range` |
| Continuidad | Sin huecos de fecha | `dbt_utils: recency` + test propio |
| **Reconciliación** | Sintético ≈ oficial | Test propio en `tests/` |
| Volumen | Filas del día vs media móvil | Test propio con umbral |
| Frescura | Antigüedad máxima | `dbt source freshness` |

> 💡 **El test de reconciliación es el más importante del proyecto.** Es lo que
> demuestra que el simulador no se inventa la realidad. Debe ser un test que
> **falla** si la desviación supera la tolerancia, no un gráfico bonito en un
> notebook. Un test que puede fallar es una afirmación; un gráfico es una
> ilustración.

---

## 5. Volúmenes estimados

Para una configuración de 25 oficinas × 40 divisas × 8 años:

| Tabla | Filas | Parquet |
|---|---|---|
| `silver_tipos_cambio` | ~117 k | ~2 MB |
| `silver_frontur_turistas` | ~8 k | < 1 MB |
| `fct_transacciones` | ~15–30 M | ~350–700 MB |
| `fct_flujos_diarios` | ~2,9 M | ~50 MB (estimación a medir) |
| `fct_saldo_diario` | ~2,9 M | ~40 MB |

> 💡 Cabe de sobra en un portátil y en el modo Import de Power BI (que comprime
> aún más). Si vas justo de RAM, reduce a 10 oficinas × 20 divisas: la
> arquitectura no cambia y todo lo demás sigue igual.

> ⚠️ **Cuidado con razonar en medias: es una trampa de calibración.**
> 20 M transacciones entre 25 oficinas y 2.922 días son **274 operaciones por
> oficina y día de media** — una cada 2,6 minutos en 12 horas de operación. Para
> Barajas en agosto es razonable; **para un aeropuerto regional en noviembre es
> absurdo**.
>
> La media no es el objetivo: **la distribución sí**. El simulador debe producir
> algo muy asimétrico, del orden de:
>
> | Tipo de oficina | Operaciones/día (temporada alta) | (temporada baja) |
> |---|---|---|
> | Hub grande | 1.000–3.000 | 400–900 |
> | Vacacional | 800–2.500 | 50–200 |
> | Regional | 30–150 | 5–40 |
>
> **Si al validar el simulador todas las oficinas se parecen, está mal**, por
> mucho que el total cuadre con el INE. Es exactamente el tipo de error que un
> agregado correcto oculta — y la razón de que la validación V3 compare la mezcla
> **por aeropuerto**, no solo el total.

---

Siguiente: [`06-simulador.md`](06-simulador.md)
