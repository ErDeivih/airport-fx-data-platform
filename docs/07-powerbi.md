# 07 — Power BI

> Objetivo doble: construir el dashboard **y** aprender Power BI con buenas
> prácticas desde el primer día, en vez de aprender los vicios y tener que
> desaprenderlos.

## 1. La regla que lo condiciona todo

> ⚠️ **Cero transformación en Power Query.**

Power BI recibe datos ya limpios de `gold/` y **solo pinta**. Toda la lógica vive
en dbt.

**Por qué, en concreto:**

| Lógica en Power Query | Lógica en dbt |
|---|---|
| Encerrada en un `.pbix` binario | Texto plano en git |
| Sin diff legible en el control de versiones | Diff línea a línea |
| No testeable | `dbt test` |
| No reutilizable desde Python | El forecast lee las mismas tablas |
| Solo la ve quien abra el fichero | Documentada y con linaje |

La única excepción admisible: renombrar una columna para que se lea mejor en un
gráfico. Y aun así, mejor hacerlo en dbt.

## 2. Conexión a los datos

**Origen:** los parquet exportados por el paso `export_powerbi` a
`data/gold/powerbi/`.

**Cómo:** `Obtener datos → Carpeta → Combinar y transformar`. Power BI detecta el
esquema del parquet.

**Alternativa:** conector **ODBC de DuckDB** contra `fx.duckdb`. Más elegante,
pero requiere instalar el driver. Los parquet en carpeta son más portables y para
este proyecto sobran.

### Import vs DirectQuery

| | Import | DirectQuery |
|---|---|---|
| Dónde viven los datos | En memoria, comprimidos por VertiPaq | En el origen |
| Rendimiento | **Excelente** | Depende del origen |
| DAX disponible | Todo | Limitado |
| Actualización | Manual o programada | En vivo |
| Cuándo usarlo | Casi siempre | Volúmenes que no caben en memoria, o tiempo real |

**Aquí: Import, sin dudarlo.** El modelo comprimido son unos pocos cientos de MB
y no hay ningún requisito de tiempo real.

> 💡 **VertiPaq** es el motor columnar en memoria de Power BI. Comprime por
> columna con *dictionary encoding* y *run-length encoding*. De ahí se sigue algo
> práctico: **las columnas con pocos valores distintos casi no ocupan**. Una
> columna `divisa_iso` con 40 valores distintos en 30 millones de filas ocupa
> prácticamente nada. Una columna de alta cardinalidad —`transaccion_sk`, o un
> `TIMESTAMP` con segundos— ocupa muchísimo.
>
> **Consecuencia directa:** no importes `transaccion_sk` ni `ts_local` con
> precisión de segundo al modelo si no los necesitas. Importa `fecha_sk` y
> `hora`. Puedes reducir el tamaño del modelo a la mitad con esa sola decisión.

## 3. El modelo semántico

### Relaciones

| Desde (dimensión) | Hacia (hecho) | Cardinalidad | Dirección |
|---|---|---|---|
| `dim_fecha[fecha_sk]` | `fct_*[fecha_sk]` | 1:* | **Simple** |
| `dim_oficina[oficina_sk]` | `fct_*[oficina_sk]` | 1:* | Simple |
| `dim_divisa[divisa_sk]` | `fct_*[divisa_sk]` | 1:* | Simple |
| `dim_pais[pais_sk]` | `fct_transacciones[pais_cliente_sk]` | 1:* | Simple |

> ⚠️ **Nunca uses filtrado bidireccional mientras aprendes.** Es la fuente número
> uno de resultados incoherentes y de errores de ambigüedad en modelos con varios
> hechos. Si crees necesitarlo, casi siempre la respuesta correcta es
> `CROSSFILTER()` dentro de una medida concreta, no cambiar la relación para todo
> el modelo.

### Marcar la tabla de fechas — imprescindible

`Modelado → Marcar como tabla de fechas → dim_fecha[fecha]`

Sin esto, `SAMEPERIODLASTYEAR`, `TOTALYTD`, `DATEADD` y toda la inteligencia de
tiempo devuelven resultados erróneos o vacíos. **Es el error más común de quien
empieza**, y es silencioso: no da error, da números mal.

Requisitos de la tabla: una columna de fecha **continua, sin huecos**, con años
completos.

### Tabla `_Medidas`

Crea una tabla vacía (`Escribir datos` → tabla de una columna, y borra la
columna) llamada `_Medidas`, y aloja ahí todas las medidas. Con 40 medidas
repartidas por las tablas de hechos, el panel se vuelve inmanejable. El guion bajo
la deja arriba del todo en el orden alfabético.

### Ocultar lo que no se usa

Oculta del modelo todas las claves subrogadas (`*_sk`) y las columnas técnicas
(`_es_sintetico` se muestra como aviso, no como campo arrastrable). Un modelo
donde solo se ven los campos que tienen sentido para el usuario es un modelo
usable.

## 4. Medidas DAX

### Base

```dax
Ventas Divisa EUR = SUM( fct_flujos_diarios[ventas_divisa_eur] )

Compras Divisa EUR = SUM( fct_flujos_diarios[compras_divisa_eur] )

Nº Ventas Divisa = SUM( fct_flujos_diarios[n_ventas_divisa] )

Margen EUR = SUM( fct_flujos_diarios[margen_eur] )

Margen % = DIVIDE( [Margen EUR], [Ventas Divisa EUR] + [Compras Divisa EUR] )
```

`Margen EUR` es sintético y pertenece a la economía simulada. Una medida
distinta, `Spread vs Referencia %`, solo puede compararse cuando el visual filtra
una única `reference_family`. Si hay varias familias (ECB informativa, BAM
transfer, CBE oficial…), la medida devuelve vacío y muestra una advertencia. Un
`counter rate` o `rate_type` desconocido ni siquiera entra en esa medida.

> 💡 **`DIVIDE()` y no `/`.** `DIVIDE` gestiona la división por cero devolviendo
> vacío (o el tercer argumento) en vez de un error que rompe el visual entero.
> Regla sin excepciones en DAX.

### Inteligencia de tiempo

```dax
Ventas Divisa AA =
CALCULATE( [Ventas Divisa EUR], SAMEPERIODLASTYEAR( dim_fecha[fecha] ) )

Var % AA =
DIVIDE( [Ventas Divisa EUR] - [Ventas Divisa AA], [Ventas Divisa AA] )

Ventas Divisa YTD =
TOTALYTD( [Ventas Divisa EUR], dim_fecha[fecha] )

Ventas Divisa MM7 =
AVERAGEX(
    DATESINPERIOD( dim_fecha[fecha], MAX( dim_fecha[fecha] ), -7, DAY ),
    [Ventas Divisa EUR]
)
```

### Concentración — la medida que demuestra criterio de negocio

```dax
Concentración Top5 Divisas =
VAR Top5 =
    TOPN( 5, VALUES( dim_divisa[divisa_iso] ), [Ventas Divisa EUR], DESC )
VAR DemandaTop5 =
    CALCULATE( [Ventas Divisa EUR], Top5 )
VAR DemandaTotal =
    CALCULATE( [Ventas Divisa EUR], ALL( dim_divisa ) )
RETURN
    DIVIDE( DemandaTop5, DemandaTotal )
```

Responde a «¿cuánto de mi volumen depende de cinco monedas?». Concentración alta
= riesgo de concentración. Es la clase de métrica que un responsable de negocio
entiende al instante.

### Saldo: semi-aditivo ⚠️

```dax
-- ❌ MAL: sumar saldos a lo largo del tiempo no significa nada
Saldo Malo = SUM( fct_saldo_diario[saldo_cierre] )

-- ✅ BIEN: el saldo del último día CON DATOS del periodo
Saldo Cierre =
LASTNONBLANKVALUE(
    dim_fecha[fecha],
    SUM( fct_saldo_diario[saldo_cierre] )
)

Saldo Medio =
AVERAGEX( VALUES( dim_fecha[fecha] ), [Saldo Cierre] )
```

> 💡 **`LASTNONBLANKVALUE` y no `LASTNONBLANK(dim_fecha[fecha], 1)`.** El idiom
> antiguo con `1` como segundo argumento devuelve la última fecha del contexto
> **exista o no dato ese día**, así que en un mes con festivos al final te
> devuelve vacío. `LASTNONBLANKVALUE` evalúa la expresión y se queda con la
> última fecha en la que **hay valor**, que es lo que significa «saldo de
> cierre». Es una corrección pequeña con consecuencias visibles en el
> dashboard.

`Saldo Cierre` **sí** suma entre oficinas (el efectivo total del grupo en esa
fecha) pero **no** en el tiempo. `Saldo Medio` es la media de los cierres
diarios, que es lo correcto para hablar de "efectivo medio inmovilizado".

> ⚠️ Este es el error que aparece en dashboards reales de tesorería: alguien
> arrastra `saldo_cierre` a una tarjeta, ve 400 millones de euros y no le extraña.
> Es la suma de 30 días de saldos de 25 oficinas.

### Nivel de servicio y ruptura

```dax
Fill Rate Ventas =
VAR Satisfecha = [Ventas Divisa EUR] - SUM( fct_saldo_diario[ventas_no_atendidas_eur] )
RETURN DIVIDE( Satisfecha, [Ventas Divisa EUR] )

Días con Ruptura =
CALCULATE(
    DISTINCTCOUNT( fct_saldo_diario[fecha_sk] ),
    fct_saldo_diario[hubo_ruptura] = TRUE()
)

Rotación =
DIVIDE( [Ventas Divisa EUR], [Saldo Medio] )
```

### Medidas vs columnas calculadas

| | Columna calculada | Medida |
|---|---|---|
| Cuándo se calcula | Al refrescar | En cada consulta, según el filtro |
| Ocupa memoria | **Sí** | No |
| Responde al filtro del usuario | No | **Sí** |
| Se puede usar en segmentadores | Sí | No |

**Regla:** si es una **agregación** (suma, media, ratio, recuento), es una
**medida**. Si es un **atributo por fila** que necesitas para filtrar o agrupar,
es una columna — y entonces **mejor calcúlala en dbt**, no en DAX.

## 5. Estructura de páginas del informe

| Página | Audiencia | Contenido |
|---|---|---|
| **1. Resumen ejecutivo** | Dirección | KPIs separados de compras/ventas de divisa, margen, saldo medio, rotación, fill rate y días sin ruptura |
| **2. Divisas** | Analista | Pareto y mezcla; spreads segmentados por familia de referencia, nunca ranking cruzado de metodologías |
| **3. Estacionalidad** | Operaciones | Mapa de calor mes × día de la semana, perfil horario, efecto de festivos |
| **4. Tesorería** | Tesorería | Saldo, compras, ventas, reposiciones, rupturas y frontera servicio/inmovilizado; el neto nunca oculta los flujos brutos |
| **5. Previsión** | Tesorería | Real vs previsto, banda p10–p90, error por horizonte |
| **6. Calidad del dato** | Tú | Frescura por fuente, tests pasados/fallados, cobertura, aviso de datos sintéticos |

> 💡 **La página 6 es la que más impresiona y la que casi nadie hace.** Un
> dashboard que muestra su propia salud —cuándo se actualizó cada fuente, qué
> tests pasan, qué proporción del dato es sintética— transmite madurez inmediata.
> Es lo primero que enseñaría en una entrevista.

## 6. Buenas prácticas de diseño visual

- **Máximo 6–8 visuales por página.** Más es ruido.
- **Empieza por la conclusión.** El título de cada visual dice el hallazgo («Las
  5 primeras divisas concentran el 78 % del volumen»), no la descripción
  («Demanda por divisa»).
- **Un color por dimensión, consistente en todo el informe.** GBP siempre del
  mismo color, en todas las páginas.
- **Segmentadores arriba o en un panel lateral**, nunca dispersos.
- **Formato de número explícito**: miles con separador, euros con símbolo,
  porcentajes con 1 decimal.
- **Accesibilidad**: no codifiques información solo con color; comprueba el
  contraste.

> ⚠️ **Los gráficos de tarta**: como mucho uno, y solo con 3–4 categorías. Para
> la mezcla de divisas usa **barras ordenadas** o un **Pareto** (barras +
> acumulado). El ojo humano compara longitudes bien y ángulos mal.

## 7. Rendimiento

Si el informe va lento:

1. **Reduce la cardinalidad.** Elimina `transaccion_sk` y los timestamps con
   segundos del modelo importado.
2. **Usa `fct_flujos_diarios`, no `fct_transacciones`, en los visuales.** 2,9 M
   de filas frente a ~20 M. `fct_transacciones` solo se necesita para el detalle
   de AML.
3. **Evita las medidas anidadas en exceso** y las iteraciones (`SUMX`) sobre
   tablas grandes.
4. **Diagnostica con el Analizador de rendimiento** (`Ver → Analizador de
   rendimiento`): te da el tiempo de cada visual y la consulta DAX generada.
5. **DAX Studio** (gratis) para profundizar: te enseña el plan de consulta y qué
   está costando.

## 8. Versionado del `.pbix`

El `.pbix` es binario: git lo versiona pero no se puede hacer diff.

**Mitigaciones:**
- Formato **PBIP** (Power BI Project, disponible como característica de vista
  previa en Power BI Desktop): guarda el modelo como carpeta de ficheros de
  texto (TMDL) → **diff legible en git**. Actívalo en `Opciones →
  Características de vista previa`. Como sigue en vista previa, documenta la
  versión de Desktop y conserva una exportación recuperable del informe.
- Documenta las medidas en `powerbi/medidas.md` además de en el fichero.
- Nunca metas datos dentro del `.pbix` en git: que apunte a `data/gold/`.

> 💡 **Usa PBIP desde el principio.** Es la respuesta a la pregunta «¿cómo
> versionas Power BI?», que aparece en entrevistas de BI y que casi nadie sabe
> responder.

## 9. Criterios de "hecho"

- [ ] Modelo en estrella con relaciones simples, sin bidireccionales
- [ ] `dim_fecha` marcada como tabla de fechas
- [ ] Todas las medidas en `_Medidas`, con descripción
- [ ] `saldo_cierre` tratado como semi-aditivo (no `SUM` en el tiempo)
- [ ] `importe_divisa` oculto o protegido contra suma entre divisas
- [ ] Las 6 páginas construidas, con títulos que expresan hallazgos
- [ ] Página de calidad del dato con el aviso de datos sintéticos
- [ ] Guardado en formato **PBIP** y versionado
- [ ] Ningún paso de transformación en Power Query más allá de la conexión
- [ ] Capturas en el README

---

Siguiente: [`08-forecasting.md`](08-forecasting.md)
