# 06 — Simulador de transacciones

> La pieza de la que dependen las fases 4, 5 y 6. También la más delicada: mal
> hecha, invalida todo lo que viene después.

## 1. Por qué existe

Lo público es **agregado y mezcla periodicidades mensual y anual**. Incluso las
series mensuales tienen ~130 observaciones; no bastan para observar demanda
diaria, patrones horarios ni anomalías transaccionales. Y no existe ninguna
fuente pública de transacciones individuales de cambio de divisa — ni la va a
haber.

La respuesta no es renunciar al proyecto ni inventarse datos: es **desagregar los
agregados oficiales de forma explícita, calibrada y validada**.

> 🎯 **Entrevista**
> «Los agregados mensuales oficiales son la verdad conocida. El simulador los
> desagrega a transacción usando perfiles de comportamiento documentados, y la
> reconciliación exige que al reagregar conserve las cifras del INE. Como eso es
> necesario pero parcialmente tautológico, evalúo además sensibilidad y una
> señal retenida cuando existe. Es el mismo enfoque que usan los
> datasets académicos de AML, y por la misma razón: los datos reales no son
> accesibles.»

## 2. Principio rector

```
        Agregados oficiales REALES  (verdad conocida)
                     │
                     ▼
        Modelo de desagregación DOCUMENTADO
                     │
                     ▼
        Transacciones individuales SINTÉTICAS
                     │
                     ▼   reagregar
        ¿Coincide con los agregados oficiales?  ← test que puede FALLAR
```

**Si el test de reconciliación falla, el simulador está mal.** No es una
ilustración en un notebook: es un test de dbt que rompe el pipeline.

## 3. Arquitectura del simulador

Cinco etapas, cada una con su responsabilidad. La dirección siempre se define
desde la perspectiva de la oficina:

```
0. RECONSTRUCCIÓN      marginales oficiales  →  conjunta país × aeropuerto  (IPF)
1. FLUJOS POTENCIALES  entrada turística → COMPRA_DIVISA
                       viaje de residentes al exterior → VENTA_DIVISA
2. DESAGREGACIÓN       mes → día → hora
3. ATOMIZACIÓN         importe agregado → transacciones individuales
4. INYECCIÓN AML       superponer patrones sospechosos etiquetados
```

### 3.0 Etapa 0 — Reconstrucción de la conjunta país × aeropuerto (IPF)

**El problema.** Ninguna fuente pública publica «turistas del país *p* que
entraron por el aeropuerto *a* en el mes *m*». Verificado el 19-08-2026; ver
[`04-fuentes §0`](04-fuentes-de-datos.md#0--el-hueco-de-granularidad--léelo-antes-que-nada).

Lo que hay:

| Dato | Fuente | Papel en el IPF |
|---|---|---|
| Turistas por país × mes | FRONTUR 10822 | **Marginal de filas** |
| Turistas por CCAA × mes | FRONTUR | **Marginal de columnas** |
| Gasto por grupo de CCAA × grupo de país × año | **EGATUR 24746** | **Semilla anual agrupada** |
| Pasajeros totales por aeropuerto español × mes | AENA | Proxy para reparto CCAA → aeropuerto |

**La técnica: IPF (Iterative Proportional Fitting)**, también llamado *raking* o
algoritmo RAS. Es el método estándar para estimar una tabla de contingencia
cuando conoces sus marginales y tienes una estructura de referencia.

**El algoritmo, que es más simple de lo que suena:**

```
M ← semilla anual agrupada de EGATUR, expandida y normalizada

repetir hasta convergencia:
    # 1. Ajustar filas: que cada país sume su total de FRONTUR
    para cada país p:
        M[p, :] ← M[p, :] × turistas_pais[p] / suma(M[p, :])

    # 2. Ajustar columnas: que cada CCAA sume su total de FRONTUR
    para cada ccaa c:
        M[:, c] ← M[:, c] × turistas_ccaa[c] / suma(M[:, c])

# converge típicamente en 10-30 iteraciones
```

Alterna entre forzar las filas y forzar las columnas hasta que ambas cuadran a
la vez. La convergencia requiere marginales compatibles y soporte suficiente en
la semilla; por eso se detectan filas/columnas sin soporte y existe un máximo de
iteraciones.

🔒 **Comprobado ejecutando el algoritmo** (`scripts/validar_diseno.py`, V3): con
25 países × 17 CCAA **sintéticos para estresar el algoritmo** —no es el esquema
real de la tabla 24746—, la versión reforzada **converge en
10 iteraciones** y cada marginal queda dentro de tolerancia (máximo relativo
6,31·10⁻⁵). El tope de 50 iteraciones es holgado para ese caso de prueba, no una
garantía universal.

> ⚠️ **La constante de *smoothing* no es arbitraria: es un parámetro del modelo.**
> Primero se perfilan los símbolos reales de la tabla; solo si se confirma una
> celda suprimida se sustituye y hay que elegir un
> valor. En la validación se usó `mínimo_positivo × 0,01` y la celda acabó
> recibiendo **0,2 turistas al mes** — es decir, un smoothing tan pequeño equivale
> casi a dejar el cero.
>
> **Elígelo conscientemente y documenta el criterio.** Una regla defendible: el
> si la fuente documenta un umbral de publicación, usar **la mitad de ese
> umbral** puede ser una estimación razonable y justificable,
> mucho mejor que un épsilon elegido a ojo. Y haz **análisis de sensibilidad**:
> si el resultado del IPF cambia mucho con el smoothing, es que hay demasiadas
> celdas suprimidas y conviene agregar países.

**Después, CCAA → aeropuerto** con la cuota de pasajeros totales de AENA:

```
turistas(p, a, m) = turistas_ipf(p, ccaa(a), m) × pax_total(a, m)
                                                  ─────────────────────────
                                                  Σ pax_total de la CCAA
```

> 💡 **Por qué esto es defendible.** Las marginales oficiales se
> respetan dentro de la tolerancia: el total de británicos coincide con el INE y el total
> de Baleares también. Lo único estimado es la estructura interna, y esa se
> apoya en datos oficiales, pero la expansión anual→mensual y grupos→categorías
> sí son supuestos. Es
> exactamente el mismo procedimiento que se usa para construir poblaciones
> sintéticas a partir del censo en microsimulación y en modelos de transporte.

> ⚠️ **Los tres supuestos que hay que declarar en el README.** No los escondas:
> declararlos es lo que hace defendible el trabajo.
> 1. La estructura **anual y agrupada** de gasto aproxima la estructura mensual
>    de turistas; la expansión de grupos debe quedar trazada y someterse a
>    sensibilidad.
> 2. Dentro de una CCAA, los turistas de todos los países se reparten entre
>    aeropuertos proporcionalmente al tráfico **total**. Pasajeros no son
>    turistas y AENA mezcla doméstico, salidas, llegadas y conexiones; además hay
>    aeropuertos con rutas muy concentradas en un país.
> 3. La CCAA de **destino principal** aproxima la CCAA de **entrada**. (Falso
>    para quien vuela a Madrid y va a otra comunidad.)

**Validación de la etapa 0:**

| Prueba | Criterio |
|---|---|
| Marginales de país | Coinciden con FRONTUR al **0,01 %** (por construcción) |
| Marginales de CCAA | Coinciden con FRONTUR al **0,01 %** |
| Convergencia | < 50 iteraciones, y se registra el nº real |
| Sin negativos ni NaN | Cero |
| Reparto a aeropuertos | La suma por CCAA se conserva y las cuotas coinciden con el proxy AENA usado; correlación se reporta como diagnóstico, sin umbral prefijado |

> 🎯 **Entrevista**
> «La tabla que necesitaba no está publicada, así que la reconstruí con IPF
> anclando en las marginales oficiales del INE y usando la tabla de gasto por
> CCAA y país como semilla. Las marginales cuadran por construcción; lo estimado
> es la estructura interna, y los tres supuestos están declarados en el README.»
> Esta respuesta demuestra tres cosas a la vez: que verificas las fuentes, que
> conoces una técnica no trivial, y que sabes separar lo medido de lo supuesto.

### Etapa 1 — Flujos potenciales mensuales

No existe un único agregado llamado «demanda». Se generan dos procesos y se
calibran contra fuentes distintas.

**A. `COMPRA_DIVISA`: el cliente entrega divisa extranjera y recibe EUR.** Para
cada aeropuerto *a*, país de residencia *p* y mes *m*, partiendo de la conjunta
reconstruida en la etapa 0:

```
turistas(p, a, m)                       ← salida del IPF (anclado en datos reales)
  × propension_cambio(p)                ← parámetro calibrado
  × gasto_medio_efectivo(p, m)          ← EGATUR × proporción efectivo
  = compras_divisa_eur(a, p, m)
```

FRONTUR/EGATUR apoyan este lado **receptor**. El resultado representa entradas
orgánicas al stock extranjero, no salidas.

**B. `VENTA_DIVISA`: el cliente entrega EUR y recibe divisa extranjera.** ETR
12497 ancla el total mensual de viajes/gasto con destino `Extranjera`; no aporta
el país. La mezcla anual de destinos de Eurostat `tour_dem_ttw` distribuye ese
total a país/divisa. El reparto anual→mensual→aeropuerto es estimado, conserva
ambas versiones de origen y se reconcilia de nuevo con el total oficial:

```
viajes_etr_extranjero(mes) × peso_eurostat(destino, año)
  × propension_compra_efectivo(destino)
  × importe_medio_cambio(destino)
  × cuota_salida_aeropuerto(a, destino)
  = ventas_divisa_eur(a, destino, mes)
```

La relación país–divisa es un catálogo versionado, no una igualdad automática:
un destino puede usar varias divisas y una divisa varios países. Los euros no se
generan como divisa extranjera de inventario.

> ⚠️ FRONTUR no sustituye a ETR. FRONTUR mide turistas no residentes que llegan
> a España; ETR/FAMILITUR mide viajes de residentes. Usar el primero para
> estimar ventas de GBP al viajero español invierte el movimiento de stock.

**Parámetros clave y cómo se justifican:**

| Parámetro | Rango razonable | Justificación |
|---|---|---|
| `propension_cambio(p)` | 0,05–0,45 | Muy baja para países de la zona euro (no necesitan cambiar); alta para países con divisa propia y baja penetración de tarjeta |
| `prop_efectivo(p, año)` | 0,10–0,50, **decreciente** | Tendencia estructural a la baja del efectivo. Ignorarla mete una tendencia falsa |
| `cuota_aeropuerto(a, p)` | Suma 1 por país y sentido | Proxy AENA/Eurostat; pasajeros no equivalen a viajeros de oficina |

> ⚠️ **La tendencia del efectivo es el parámetro que más se olvida y más daña.**
> El uso de efectivo lleva años cayendo. Un simulador con `prop_efectivo`
> constante genera una serie sin esa tendencia; el modelo la aprende (o no) y las
> conclusiones sobre crecimiento salen mal. **Es un parámetro con tendencia
> explícita y declarada.**

### Etapa 2 — Desagregación temporal

**Mes → día.** Perfil multiplicativo que preserva el total mensual:

```
peso(d) = w_diasemana(dow(d)) × w_intramensual(pos(d)) × (1 + festivo(d)) × ruido(d)
flujo(d) = flujo_mes × peso(d) / Σ peso(d')
```

Componentes:

| Componente | Forma | Razón |
|---|---|---|
| `w_diasemana` | 7 pesos | Viernes/domingo altos: días de vuelo |
| `w_intramensual` | Suave | Vacaciones concentradas en ciertas quincenas |
| `festivo(d)` | Impulso | **Del país emisor**, no del español |
| `ruido(d)` | Log-normal | Multiplicativo, no aditivo (la demanda es positiva y su varianza escala con el nivel) |

> 💡 **La normalización `/ Σ peso` es lo que hace que la reconciliación funcione
> por construcción.** El total mensual se conserva exactamente sean cuales sean
> los pesos. Es un truco simple y es la clave de todo el diseño.

**Día → hora.** Mezcla de gaussianas centrada en las oleadas de llegadas del
aeropuerto, con un suelo constante. Diferente para hubs (perfil plano, vuelos
todo el día) y vacacionales (dos picos marcados).

### Etapa 3 — Atomización

Convertir cada `flujo_eur(a, divisa, sentido, día, hora)` en transacciones
individuales, usando generadores separados por sentido:

1. **Número de operaciones**: `Poisson(λ)` con `λ = flujo / ticket_medio(p, sentido)`.
2. **Importe de cada una**: **log-normal**, que es la forma empírica del gasto
   (asimétrica, cola larga a la derecha).
3. **Redondeo psicológico**: la gente cambia 50, 100, 200, 500 — no 137,42. Una
   proporción alta de importes se ajusta a números redondos.
4. **Restricción de denominación**: el importe en divisa se redondea al múltiplo
   del billete mínimo de esa divisa (ver `dim_divisa.denominacion_minima`).
5. **Margen aplicado**: spread sobre el tipo institucional trazado que depende de la divisa
   (mayor en exóticas), del importe (menor en importes grandes) y del canal.

> ⚠️ **La media log-normal se parametriza, no se adivina.** Si
> `X ~ LogNormal(μ, σ)`, entonces `E[X] = exp(μ + σ²/2)`. Para que el ticket medio
> sea `t`, se usa `μ = ln(t) − σ²/2`; `μ = ln(t)` inflaría el agregado por
> `exp(σ²/2)`. Poisson y el redondeo añaden desviación: se mide y, si se corrige,
> se hace con un ajuste final trazado que respete denominaciones, nunca oculto.

> ⚠️ **El redondeo psicológico no es un detalle estético.** Es exactamente la
> textura que necesita el módulo de AML: la detección de *structuring* busca
> importes justo por debajo de un umbral, y si todos los importes legítimos son
> continuos y uniformes, el patrón sospechoso destaca trivialmente y tu detector
> parece mucho mejor de lo que es. **Sin realismo en los importes legítimos, la
> evaluación del detector no vale nada.**

### Etapa 4 — Inyección de patrones AML

Una proporción muy pequeña (0,05 %–0,1 %) de operaciones se genera siguiendo
tipologías conocidas, **con su etiqueta guardada aparte**:

| Tipología | Patrón |
|---|---|
| *Structuring* / *smurfing* | Un cliente fracciona en varias operaciones justo por debajo del umbral, en pocos días |
| *Velocity* | Ráfaga de operaciones en una ventana corta |
| Divisa incoherente | Divisa exótica en oficina donde nunca se opera |
| Horario anómalo | Operativa fuera del patrón horario de esa oficina |
| Red de *smurfs* | Varios clientes coordinados: mismos horarios, misma oficina, importes similares |

Las etiquetas van en una tabla **separada** (`sim_etiquetas_aml`), no como columna
de `fct_transacciones`.

> ⚠️ **Nunca dejes la etiqueta en la tabla de hechos.** Es la fuga de datos más
> tonta y más frecuente: el detector "descubre" la columna `es_sospechoso` y
> saca un AUC de 1,0. Tabla aparte, y el módulo de AML solo la carga en el
> momento de evaluar.

## 4. Calibración

**Qué es calibrar:** elegir los parámetros (propensiones, tickets medios,
proporciones de efectivo) para que la salida reproduzca los agregados observados.

**Procedimiento:**

1. **Priors documentados.** Cada parámetro arranca de un valor razonable con su
   justificación escrita en `config/parametros_simulador.yml`. No hay números
   mágicos sin comentario.
2. **Ajuste por optimización.** Minimizar por separado el error de compras
   reagregadas frente a FRONTUR/EGATUR y el de ventas frente a ETR/FAMILITUR,
   sobre el **periodo de calibración**. Los agregados turísticos son anclas de
   exposición, no observaciones reales del efectivo cambiado en una oficina.
3. **Restricciones duras.** Todo parámetro tiene cotas con sentido físico
   (`propension_cambio ∈ [0,1]`).

```yaml
# config/parametros_simulador.yml (extracto)
propension_cambio:
  GB: {valor: 0.32, fuente: "prior", nota: "Divisa propia, alto uso de tarjeta"}
  US: {valor: 0.28, fuente: "prior", nota: "Divisa propia, muy bancarizado"}
  MA: {valor: 0.55, fuente: "prior", nota: "Divisa restringida, alto uso de efectivo"}
  DE: {valor: 0.02, fuente: "prior", nota: "Zona euro: no necesita cambiar"}

prop_efectivo:
  base_2019: 0.35
  decaimiento_anual: 0.04
  nota: "Tendencia estructural decreciente del efectivo"
```

## 5. Validación — la parte que se enseña

`notebooks/03_validacion_simulador.ipynb` es el notebook que se commitea **con
sus salidas** y se enlaza desde el README. Contiene estas pruebas:

| # | Prueba | Criterio de aceptación |
|---|---|---|
| V0 | **Marginales del IPF** vs. FRONTUR | Desviación < 0,01 % (por construcción) |
| V1 | **Reconciliación de compras** con su ancla FRONTUR/EGATUR | Umbral definido tras perfilar revisiones y cobertura |
| V2 | **Reconciliación de ventas** con ETR 12497 y pesos Eurostat | Total mensual ETR exacto; pesos anuales suman 1; sensibilidad publicada |
| V3 | Mezcla de divisas por aeropuerto vs. mezcla esperada de pasajeros | Correlación > 0,9 |
| V4 | Forma de la distribución de importes | Log-normal, coeficiente de asimetría en rango |
| V5 | Estacionalidad reproducida | Índices mensuales dentro de ±5 % de los del INE |
| V6 | **Reproducibilidad** | Misma semilla → hash idéntico del output |
| V7 | Ausencia de artefactos | Sin días imposibles, sin importes negativos, sin divisas fuera de catálogo |
| V8 | **Prevalencia AML** | La proporción etiquetada es la configurada ± tolerancia |

**V0/V1 comprueban conservación; V6, reproducibilidad.** Cuadrar un total
impuesto por construcción no demuestra que el reparto interno sea real. La
fidelidad exige una señal externa retenida, sensibilidad y un techo de
rendimiento; si no existe señal adecuada, se publica esa limitación.

**Reproducibilidad, en concreto:**

```python
# El proceso autocorrelado se genera por mes con una semilla del periodo.
# Se persiste el vector diario; releer un día no vuelve a sortear sus vecinos.
def semilla_del_mes(anio_mes: str, base: int) -> int:
    return base + int(anio_mes.replace("-", ""))
```

> 💡 **Esto es idempotencia aplicada a la aleatoriedad.** Un `np.random.seed()`
> global obliga a regenerar toda la historia. Una semilla independiente por día
> impediría autocorrelación y shocks de varios días. La unidad reproducible del
> ruido es el mes: se genera una vez, se corta por día y se conserva su versión.

## 6. Lo que el simulador NO debe hacer

- ❌ Generar datos personales, aunque sean falsos.
- ❌ Imitar los tipos de cambio o los márgenes publicados por ninguna empresa
  concreta. Los márgenes son rangos genéricos del sector.
- ❌ Meter la etiqueta AML en la tabla de hechos.
- ❌ Usar el mismo generador de aleatoriedad para los patrones legítimos y para
  los sospechosos (crearía correlaciones espurias detectables).

## 7. Evitar la circularidad

**El riesgo.** Si el simulador genera la demanda con una fórmula y el modelo de
forecasting intenta aprender esa misma fórmula, el modelo acertará **por
construcción**. Los resultados no significarían nada, y cualquiera que revise el
proyecto con atención lo detectará. Es el fallo que puede hundir todo el trabajo.

**Las cuatro mitigaciones, todas obligatorias:**

1. **El modelo no ve los parámetros.** El forecast consume `fct_flujos_diarios`,
   no `config/parametros_simulador.yml`. Módulos separados, sin imports cruzados.

2. **Ruido con estructura no trivial.** No ruido blanco independiente, sino:
   - **autocorrelado** (un día bueno tiende a seguir a otro bueno),
   - **heterocedástico** (más varianza en temporada alta),
   - con **shocks ocasionales** (huelga, cancelación masiva, evento).
   Ninguna de estas tres estructuras es aprendible desde las variables
   disponibles → hay un **límite superior real** al rendimiento del modelo, y eso
   es exactamente lo que hace la evaluación significativa.

3. **Efectos que el modelo no puede ver.** Introducir factores latentes (un
   cambio de operativa en una terminal, una ruta nueva) que afectan a la demanda
   pero que no están en las variables predictoras. En la realidad siempre los hay.

4. **Régimen de test fuera de la calibración.** Calibrar con 2019–2024 y evaluar
   sobre 2025–2026, donde los parámetros han derivado (la tendencia del efectivo
   sigue bajando, la mezcla de países cambia). Así el backtesting mide también
   robustez ante *drift*, no solo ajuste.

**Y la comprobación honesta que se reporta pase lo que pase:**

> Si el modelo obtiene un MASE absurdamente bueno (< 0,3), **sospecha del
> simulador antes que celebrar el modelo**. Un forecast diario de demanda con un
> error del 5 % no existe en la vida real. Documenta el límite superior teórico:
> «dado el ruido irreducible inyectado, el MASE mínimo alcanzable es ~0,X».
> Poner ese techo por escrito es una de las cosas que más criterio demuestran de
> todo el proyecto.

## 8. Interfaz del módulo

```python
from fx.sim import Simulador

sim = Simulador.desde_config("config/parametros_simulador.yml")

# Genera el mes como unidad del ruido autocorrelado y selecciona un día
mes = sim.generar_mes(anio_mes="2026-03")
df = mes.para_fecha(date(2026, 3, 15))

# Backfill: el mismo código, otro mes
for m in meses("2019-01", "2026-08"):
    sim.generar_mes(m)

# Validación
informe = sim.validar(desde=date(2019,1,1), hasta=date(2026,8,19))
assert informe.cumple(config.tolerancias_reconciliacion)
```

## 9. Criterios de "hecho"

- [ ] IPF converge y las marginales cuadran con FRONTUR (etapa 0)
- [ ] ETR 12497 y Eurostat `tour_dem_ttw` perfilados y congelados en fixtures
- [ ] Compras y ventas se generan, reconcilian y prueban por separado
- [ ] Los tres supuestos del IPF declarados en el README
- [ ] `config/parametros_simulador.yml` con **todos** los parámetros comentados y justificados
- [ ] `generar_dia(fecha)` idempotente y reproducible (test V6 verde)
- [ ] Las 9 pruebas de validación pasan
- [ ] Test de reconciliación integrado en `dbt build` (falla el pipeline si se rompe)
- [ ] `03_validacion_simulador.ipynb` commiteado **con salidas**
- [ ] Límite superior teórico del forecast documentado
- [ ] Sección de honestidad en la primera pantalla del README

---

Siguiente: [`07-powerbi.md`](07-powerbi.md)
