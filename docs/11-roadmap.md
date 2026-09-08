# 11 — Roadmap

**Ritmo de referencia:** 12,5 h/semana. Es el ritmo de alguien que compagina esto
con otra cosa y que **está aprendiendo**: la primera vez que se hace algo cuesta
entre tres y cinco veces lo que cuesta repetirlo.

**MVP publicable en ~30 semanas.** Antes esta línea decía 12–16 y era falsa. La
evidencia está dentro del propio repositorio: el «día 1» del Ciclo 1 pedía la
ingesta de Frankfurter **y** el backfill completo, y tras varias sesiones OP-01
sigue sin cliente HTTP, sin escritura de bronze y sin un solo día ingerido —con
asistencia intensiva de IA. Un plan que se sabe optimista se abandona en el mes
seis; uno realista se termina.

> ⚠️ **La regla que sostiene todo lo demás: mide el tiempo.**
> Cada entrada de bitácora lleva su campo `Tiempo:`. Sin ese dato, una desviación
> del triple no se ve hasta que son seis meses, y entonces ya no se puede
> corregir. Cuesta diez segundos por sesión y es la corrección de mayor impacto
> de todo el plan.

> ⚠️ **Publica pronto y publica a menudo.**
> Hay **tres** hitos de publicación, no uno: la rebanada vertical (semana ~3), el
> MVP (tras el Ciclo 3A) y la extensión de forecasting. Un proyecto terminado al
> 80 % y publicado vale infinitamente más que uno al 100 % que nunca sale.

## Qué es el MVP, exactamente

Para que no haya tres definiciones distintas circulando: **el MVP son los ciclos
0.5 a 4** — ingesta, transformación, modelo dimensional, simulador determinista,
gold y dashboard. Forecasting, AML y RAG son **extensiones**, se publican por
separado y no forman parte del MVP.

---

## Semana 0 — Preparación (~15 h, no medio día)

Son unas 13.000 palabras de material técnico denso más el entorno. Medio día era
un factor de error de cuatro.

- [ ] Leer [`01-conceptos-fundamentales.md`](01-conceptos-fundamentales.md) entero
- [ ] Responder la [autoevaluación](01-conceptos-fundamentales.md#autoevaluación) sin mirar
- [ ] Leer [`02-arquitectura.md`](02-arquitectura.md) y entender cada ADR
- [ ] Leer [`16-catalogo-operaciones.md`](16-catalogo-operaciones.md) para tener
      el mapa de operaciones en la cabeza
- [ ] Montar el entorno ([`03-stack-y-entorno.md`](03-stack-y-entorno.md))
- [ ] Crear el repo en GitHub, **público desde el día uno**
- [ ] De [`15-preparacion.md`](15-preparacion.md), **solo B1–B5**: las
      verificaciones que bloquean. El material D1–D3 se ha sacado del camino
      crítico (ver Ciclo 1)

> 💡 **Público desde el día uno.** El historial de commits que muestra la
> evolución del proyecto es parte del portfolio. Un repo que aparece de golpe con
> un único commit "initial commit" con 200 ficheros levanta sospechas
> razonables.

---

## Ciclo 0.5 · Rebanada vertical publicable (semanas 1–3)

**Objetivo: que exista algo que enseñar en la semana 3, no en el mes seis.**

Es una rebanada **vertical**: toca todas las capas con una sola fuente, en vez de
construir una capa entera antes de pasar a la siguiente. Tres razones, y las tres
importan más que el orden topológico de dependencias:

1. **Hay artefacto público en tres semanas.** Antes, el primer entregable que una
   persona no técnica podía mirar aparecía en la semana 14 nominal — el mes 6 o 7
   real. Ese desierto es donde muere este tipo de proyecto.
2. **dbt y DAX se tocan pronto**, cuando equivocarse es barato, en vez de en el
   camino crítico con el reloj en contra.
3. **Calibra el ritmo en el mes 1.** Si esto cuesta cinco semanas en vez de tres,
   la desviación se ve ahora y se recorta el plan; no en el mes seis.

| Paso | Tarea | Entregable |
|---|---|---|
| 1 | Terminar OP-01: snapshot de `/v2/providers` (✅), cliente HTTP con timeout y reintentos, escritura Parquet sobre la primitiva atómica | Un rango pequeño de tipos de cambio en bronze |
| 2 | Prueba de contrato de red, separada de la suite | Alarma que avisa si Frankfurter cambia |
| 3 | Una fuente mensual (FRONTUR, tabla 10822) en bronze | Turistas por país en bronze |
| 4 | Proyecto dbt: `sources.yml` con freshness y 2–3 modelos con tests | `dbt build` verde |
| 5 | Un asset de Dagster con partición diaria, y un `schedule` | `dagster dev` con el grafo y una ejecución programada |
| 6 | Una página de Power BI con dos medidas sobre esa tabla | Captura para el README |
| 7 | README con diagrama, captura y limitaciones declaradas | **Publicar** |

**Criterio de "hecho":**
- [ ] Un día ingerido de verdad, y reejecutarlo **no** duplica filas (`COUNT`)
- [ ] `dbt build` verde con tests declarados
- [ ] Un `schedule` de Dagster definido y ejecutado al menos una vez
- [ ] Una captura de Power BI en el README
- [ ] Publicado y enseñado a alguien
- [ ] **Horas reales anotadas en la bitácora**, y comparadas con las 3 semanas

---

## Ciclo 1 · Ingesta completa y operación (semanas 4–11)

**Objetivo: las fuentes del núcleo en disco, con un pipeline idempotente y
operado.**

**Tres fuentes, no seis.** Frankfurter, FRONTUR y AENA. EGATUR entra en el Ciclo 2
con el IPF, que es donde se necesita; ETR/FAMILITUR y Dataestur quedan fuera del
MVP. Motivo: las fuentes 4, 5 y 6 enseñan exactamente lo mismo que las tres
primeras, y las tres tareas manuales bloqueantes de
[`15-preparacion.md`](15-preparacion.md) §D —buscar URLs en un portal, conseguir
un XLS de muestra, elegir ids a mano— no enseñan nada y son donde un proyecto
«deja de tocarse».

**Consecuencia que hay que declarar en el README:** sin ETR/FAMILITUR,
`VENTA_DIVISA` se modela inicialmente con un supuesto explícito en lugar de con su
ancla oficial. Declarar lo que queda fuera es parte del método, no una excusa.

| Paso | Tarea | Entregable |
|---|---|---|
| 1 | Backfill 2019→hoy con el endpoint de rango y `modo=BACKFILL` | ~2.500 días particionados |
| 2 | `src/fx/ingest/ine.py` con **paginación** y ventana móvil de 18 meses | FRONTUR completo en bronze |
| 3 | **Parser del XLSX de AENA** (8–14 h; ranking mensual, bloque pasajeros, red española y totales) | Pasajeros totales por aeropuerto en bronze, reconciliados con el total español |
| 4 | Calendario de festivos (ES por CCAA + países emisores) | Semillas + `holidays` |
| 5 | Assets de Dagster con particiones, `schedules`, `sensors`, reintentos y alertas | Pipeline operado, no solo definido |
| 6 | **OP-12 · Observabilidad**: filas, fecha máxima, % nulos y cobertura escritos a una tabla en cada ejecución | La página de calidad saldrá de datos, no de texto |
| 7 | **Prototipo del IPF en notebook, con marginales sintéticas** | El algoritmo entendido antes de que lleguen datos sucios |
| 8 | **Cuaderno SQL nº 1**: 10 consultas sobre bronze/silver, con su `EXPLAIN` leído y comentado | Evidencia de SQL, que hoy no existe en ninguna parte |
| 9 | **Verificación**: borrar una partición, relanzar, comprobar que reproduce | Prueba de idempotencia |

**Criterio de "hecho":**
- [ ] `dagster dev` muestra el grafo de assets con sus particiones
- [ ] Hay al menos un `schedule` y un `sensor` funcionando
- [ ] Backfill completo ejecutado sin errores
- [ ] Reejecutar un día **no** duplica filas (verificado con un `COUNT`)
- [ ] Todos los esquemas validados con Pandera `strict=True`
- [ ] FRONTUR tiene id, variables, unidades y fecha de verificación guardados
- [ ] La tabla de calidad se escribe en cada ejecución
- [ ] Autoevaluación del Ciclo 1 respondida por escrito en la bitácora

> ⚠️ **Las dos trampas de este ciclo.**
> **(a) La paginación del INE**: 500 resultados por página, sin aviso. Comprueba
> el número de filas contra lo que muestra la web del INE para ese periodo.
> **(b) El XLSX de AENA**: filas de título, tres bloques, totales intercalados y
> redes española, brasileña y británica. Control fuerte: la suma filtrada debe
> igualar `Total Aeropuertos Españoles`; Eurostat `avia_paoc` solo contrasta
> orden de magnitud porque las definiciones pueden diferir.

> 💡 **El IPF se prototipa aquí, no cuando toca.** `scripts/validar_diseno.py` ya
> lo ejecuta contra marginales sintéticas. Llegar al Ciclo 2 con el algoritmo
> entendido convierte el problema en uno **de datos** —marginales reales, sucias y
> que no suman— en vez de en uno de método y datos a la vez.

---

## Ciclo 2 · Transformación y modelo analítico (semanas 12–19)

**Objetivo: datos limpios, modelados y testeados.**

| Paso | Tarea |
|---|---|
| 1 | Un modelo silver por fuente, con tests de unicidad, nulos y dominio |
| 2 | Ingesta de EGATUR 24746 anual, grupos conservados y *vintages* por snapshot |
| 3 | Diccionario de países → ISO2, con **test de cobertura al 100 %** |
| 4 | `dim_fecha` completa (2018–2027), con `es_periodo_anomalo` para 2020–2021 |
| 5 | Tablas puente `br_festivo_ccaa` y `br_festivo_pais` |
| 6 | `dim_oficina`, `dim_divisa`, `dim_pais` — con `dbt snapshot` para las SCD 2 |
| 7 | Catálogo de oficinas: 20–25 oficinas en aeropuertos españoles reales, con su tipo de tráfico, y **la regla aeropuerto → oficina** |
| 8 | **OP-20: el IPF** con marginales reales ⭐ (25–40 h; el prototipo ya está hecho) |
| 9 | Validación del IPF: marginales cuadran, convergencia y reescalado registrados |
| 10 | **Un modelo `incremental`** como ejercicio deliberado, con su trampa reproducida y arreglada ([ADR-013](02-arquitectura.md#adr-013--todos-los-modelos-dbt-son-table)) |
| 11 | **Cuaderno SQL nº 2**: funciones de ventana sobre los datos propios |
| 12 | `dbt docs generate` → revisar el grafo de linaje; batería de tests verde |

**Criterio de "hecho":**
- [ ] `dbt build` verde de punta a punta
- [ ] `dbt docs` con el linaje completo (**captura para el README**)
- [ ] ≥25 tests declarados
- [ ] Ningún nombre de tabla escrito a pelo: todo con `ref()` / `source()`
- [ ] **El IPF converge y sus marginales cumplen la tolerancia declarada**, con el
      factor de reescalado registrado
- [ ] Los tres supuestos del IPF escritos en el README
- [ ] Autoevaluación del Ciclo 2 respondida por escrito

> ⚠️ **El IPF es el cuello de botella real del proyecto.** Depende de tres fuentes
> y todo lo posterior cuelga de él. Su fallo es **silencioso**: converge a un
> resultado, y el resultado puede ser malo. Si se atasca, para y resuélvelo; no
> avances con un IPF que "más o menos" converge.

---

## Ciclo 3A · Simulador determinista (semanas 20–23)

**Objetivo: transacciones sintéticas suficientes para cerrar el MVP.**

Aquí **solo** las etapas 1 y 2 de [`06-simulador.md`](06-simulador.md): flujos
mensuales anclados y desagregación mes → día → hora con perfiles normalizados.
**Sin** Poisson, sin log-normal, sin ruido estructurado y sin inyección de
tipologías AML.

**Por qué partido en dos.** El simulador completo era el muro del proyecto: el
tramo más largo sin ninguna salida visible, con un modo de fallo sin tiempo
acotado (la reconciliación da 3,7 % en vez de 0,5 % y no hay un siguiente paso
obvio), prohibido rodear, y con todo el esfuerzo puesto en una competencia que
ninguna oferta de empleo pide. Partirlo mete una publicación en medio y convierte
el mayor riesgo del plan en dos bloques manejables.

| Paso | Tarea |
|---|---|
| 1 | Etapa 1: flujos mensuales separados `COMPRA_DIVISA` y `VENTA_DIVISA` |
| 2 | `config/parametros_simulador.yml` con **todos** los parámetros comentados, incluidos `ticket_medio` y la σ de la log-normal |
| 3 | Etapa 2: desagregación mes → día → hora con perfiles normalizados |
| 4 | Política de generación para el mes en curso, que **no tiene ancla oficial publicada** |
| 5 | Test de reconciliación integrado en `dbt build`, con **tolerancia numérica declarada en un solo sitio** |

**Criterio de "hecho":** el de [`06-simulador.md §9`](06-simulador.md#9-criterios-de-hecho),
limitado a las etapas 1 y 2.

---

## Ciclo 4 · Gold, Power BI y publicación del MVP (semanas 24–31)

**Objetivo: el primer entregable completo.**

| Paso | Tarea |
|---|---|
| 1 | `fct_transacciones`, con todos los tests de integridad |
| 2 | `fct_flujos_diarios` — compras y ventas separadas, **con ceros explícitos** |
| 3 | Tabla diaria de tipos de valoración: sin ella no hay saldo en euros ni KPI |
| 4 | `fct_saldo_diario` con una política heurística inicial (la que se va a batir) |
| 5 | `fct_calidad_datos`, alimentada por la OP-12 del Ciclo 1 |
| 6 | Exportación de parquet para Power BI |
| 7 | Modelo semántico: relaciones, `dim_fecha` marcada, tabla `_Medidas` |
| 8 | Medidas base + inteligencia de tiempo (15–25 h: es el primer contacto con DAX, y las **semi-aditivas** son de lo más difícil que tiene) |
| 9 | Páginas 1–3 del informe |
| 10 | Páginas 4–6, incluida la de **calidad del dato** |
| 11 | Guardar en formato **PBIP**, capturas, README actualizado |

**Criterio de "hecho":** el de [`07-powerbi.md §9`](07-powerbi.md#9-criterios-de-hecho).

### 🚩 Hito: PUBLICAR EL MVP

Aunque pares el proyecto aquí, tienes un pipeline serio, un modelo dimensional
testeado y un dashboard. Es más de lo que presenta la mayoría de candidatos
junior.

---

## Ciclo 3B · Simulador estocástico (semanas 32–34)

Se retoma **después** de publicar. Ahora sí: atomización, ruido con estructura y
tipologías AML.

| Paso | Tarea |
|---|---|
| 1 | Etapa 3: atomización (Poisson + log-normal + redondeo + denominación) |
| 2 | Corregir los **dos sesgos multiplicativos**: imponer `exp(μ+σ²/2) = ticket_medio` y compensar (o declarar) el sesgo del redondeo |
| 3 | **Ruido con estructura**: autocorrelado, heterocedástico, con shocks — generado a nivel de mes con semilla del periodo, no por día |
| 4 | Calibración separada de compras y ventas |
| 5 | **Una validación no tautológica** contra una serie externa retenida de la calibración |
| 6 | Inyección de tipologías AML en tabla de etiquetas separada |

> ⚠️ **La validación V1 no demuestra lo que dice demostrar.** La etapa 2 normaliza
> dividiendo por la suma de pesos, así que el total mensual se conserva **por
> construcción**; y la etapa 1 calcula las compras a partir de FRONTUR. Reagregar
> solo puede devolver lo que se metió. V1 mide el ruido de muestreo, no la
> fidelidad. Hace falta al menos una serie externa contra la que el simulador
> **pueda fallar de verdad**.

---

## Extensión A · Forecasting y tesorería

**La extensión que convierte predicción en decisión.** Ver
[`08-forecasting.md`](08-forecasting.md).

**Alcance recortado desde el principio, no cuando falle el tiempo.** El alcance
anterior («5 días») era de 80–140 h reales. Este es de ~40 h y **sigue produciendo
el número que vende el proyecto**.

| Paso | Tarea |
|---|---|
| 1 | Clasificación Syntetos–Boylan, **recalculada dentro de cada ventana** de entrenamiento |
| 2 | Los **4 baselines**, incluido el cuantil empírico rodante, que es el rival de verdad |
| 3 | Ingeniería de variables (calendario, rezagos con `t-364`, ventanas, externas **desfasadas por su retraso real de publicación**) |
| 4 | Armazón de validación deslizante con gap de horizonte, y decisión declarada entre estrategia directa o recursiva |
| 5 | LightGBM cuantílico global (4 cuantiles) |
| 6 | Verificación de **cobertura empírica** sobre la demanda acumulada al horizonte de reposición, y corrección de cruces de cuantiles |
| 7 | Modelo de costes `h`/`p` con la dimensión correcta, y política base-stock sobre la **necesidad neta** (ventas − compras) |
| 8 | **Simulación de la política y comparativa en euros a igual servicio** |
| 9 | Frontera de eficiencia, sensibilidad a `p/h` **y a la dispersión diaria**, con intervalos por bootstrap por bloques |

**Fuera de esta primera pasada** (y por eso el alcance cabe): reconciliación
jerárquica MinT —que además no es válida tal cual sobre cuantiles, porque los
cuantiles no son aditivos— y Croston/TSB para las intermitentes.

**Criterio de "hecho":** el de [`08-forecasting.md §9`](08-forecasting.md#9-criterios-de-hecho).

### 🚩 Hito: PUBLICAR LA EXTENSIÓN

- [ ] README con **el número** en la primera pantalla, con sus tres condiciones
      (rival correcto, igual servicio, rango de dispersión) y su intervalo
- [ ] La frontera de eficiencia como imagen de portada
- [ ] Capturas del dashboard y del linaje de dbt
- [ ] Sección de honestidad sobre los datos sintéticos
- [ ] Sección de equivalencia con AWS
- [ ] Limitaciones declaradas
- [ ] **Post en LinkedIn** explicando el problema y el hallazgo

> 💡 **El post multiplica el alcance más que el propio código.** Escribe sobre el
> **problema y el hallazgo** —el newsvendor, por qué el p90 y no la media, cuánto
> se ahorra—, no sobre las herramientas que usaste. A nadie le interesa tu
> `pyproject.toml`; a mucha gente le interesa «por qué predecir la media es la
> respuesta equivocada».

---

## Extensión B · AML

Ver [`09-aml.md`](09-aml.md). **Estimación realista: 80–120 h**, no dos semanas.

| Paso | Tarea |
|---|---|
| 1 | Descargar SAML-D, explorar, entender las tipologías |
| 2 | Motor de reglas parametrizado (8 reglas) |
| 3 | Variables de comportamiento por cliente, con entropías |
| 4 | Isolation Forest + LOF |
| 5 | **Precisión @ k**, AUC-PR, curva completa |
| 6 | Construcción del grafo con NetworkX, con el peso de las aristas **normalizado por la co-ocurrencia esperada** |
| 7 | Comunidades, centralidad, k-core → estructuras detectadas |
| 8 | Score compuesto y priorización |
| 9 | SHAP + generación de explicaciones en lenguaje natural |
| 10 | Comparativa incremental (reglas → +anomalía → +grafo) y cola de alertas |

> ⚠️ **Tres correcciones de diseño antes de empezar.**
> **(a)** El protocolo de validación externa no es ejecutable tal como está
> escrito: SAML-D son transferencias cuenta→cuenta y aquí no hay contraparte, así
> que no existe ningún «detector calibrado» transferible entre ambos. Son dos
> evaluaciones **independientes**, y hay que reescribirlo así.
> **(b)** Las aristas cliente↔cliente por coincidencia de oficina y ventana
> generan del orden de 10⁴–10⁵ aristas espurias por oficina y día en un hub. Sin
> normalizar por la tasa base, Louvain devuelve «gente que cambió dinero un martes
> en la T4».
> **(c)** El supuesto que sostiene todo —que cada operación identifica al
> cliente— es falso justo en el tramo donde vive el *structuring*. Hace falta un
> `nivel_identificacion` en `fct_transacciones` con cobertura realista, o la
> precisión es irreal por construcción.

**Criterio de "hecho":** el de [`09-aml.md §7`](09-aml.md#7-criterios-de-hecho).

---

## Extensión C · RAG normativo

Ver [`10-rag-normativo.md`](10-rag-normativo.md). **El conjunto dorado son 15–25 h
por sí solo**, no un día: exige leer y verificar la norma artículo a artículo. Es
el activo más valioso de la fase y el único que no se puede delegar.

| Paso | Tarea |
|---|---|
| 1 | Descarga y parseo estructural del corpus (artículo/apartado) |
| 2 | Estrategias de troceado, con una ruta aparte para guías y circulares, que **no tienen estructura de artículo** |
| 3 | **Conjunto dorado: 50 preguntas**, con 5 negativas ← lo más laborioso |
| 4 | Indexación vectorial + BM25 + fusión RRF + reranker |
| 5 | Generación con Ollama y prompt de citación obligatoria |
| 6 | Armazón de evaluación con RAGAS, y los experimentos |
| 7 | Análisis de resultados y contraste de hipótesis |

> ⚠️ **Con 50 preguntas los experimentos son exploratorios, no concluyentes.** Una
> diferencia de ±6 puntos de *hit rate* es ruido. O se amplía el conjunto a ~150 o
> se declaran como exploratorios y se reportan con test pareado e intervalos.

> ⚠️ **El objetivo de latencia y el stack elegido no son compatibles.** Embeddings
> + BM25 + *cross-encoder* sobre 20 candidatos + generación con un modelo de 7–8B
> en un portátil sin GPU son decenas de segundos. O se declara el objetivo como no
> cumplido —que es honesto y aceptable— o se cambia el objetivo.

**Criterio de "hecho":** el de [`10-rag-normativo.md §9`](10-rag-normativo.md#9-criterios-de-hecho).

---

## Reglas de disciplina

1. **Ninguna fase empieza sin que la anterior cumpla sus criterios de "hecho".**
   Un proyecto con cinco fases al 70 % no vale nada; uno con tres al 100 %, sí.
2. **Cada sesión deja una entrada de bitácora con su `Tiempo:`.** Es el único
   instrumento que tienes para saber si el plan se está desviando.
3. **Al cerrar cada ciclo, si costó más de 1,5× lo previsto, se recorta el
   alcance del siguiente ANTES de empezarlo.** No durante, y no al final.
4. **Una rama y un pull request por operación**, aunque trabajes solo. La
   descripción del PR es la mini-ADR de esa operación.
5. **La documentación se actualiza en el mismo commit que el código.** Si la spec
   y el código divergen, el proyecto ha dejado de ser fiable.
6. **Si algo tarda el doble de lo previsto, recorta alcance, no calidad.** Menos
   oficinas, menos divisas, menos años. La arquitectura no cambia.
7. **Al cerrar cada ciclo, responde la autoevaluación por escrito** y añade una
   pregunta nueva por cada ADR nuevo.

## Si el tiempo se reduce

Orden de recorte, de menos a más doloroso:

1. Extensión C (RAG) → fuera
2. Extensión B (AML) → solo reglas + Isolation Forest evaluados, sin grafo
3. Ciclo 3B (simulador estocástico) → se queda en determinista y se declara
4. Páginas 5 y 6 de Power BI → fuera
5. Reducir a 5 oficinas × 8–10 divisas

**Lo que NO se recorta nunca:** la idempotencia del pipeline, la escritura
atómica, la verificación de procedencia de las fuentes y la métrica en euros. Esos
cuatro son los diferenciales reales del proyecto; lo demás es superficie.

**Y no se recorta en años de histórico.** El forecast usa `t-364`, ventanas de 91
días y orígenes rodantes: con 24 meses el primer año entero se va en calentamiento
y no queda nada evaluable. Si hay que recortar, se recorta en oficinas y divisas.

---

Siguiente: [`12-runbook.md`](12-runbook.md)
