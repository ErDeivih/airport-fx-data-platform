# 11 — Roadmap

**Ritmo:** 10–15 h/semana si estás aprendiendo; 20 h/semana solo si ya dominas
Python, SQL y Git.
**Objetivo:** MVP publicable (fases 1–4) en **12–16 semanas de aprendizaje**.
Forecasting, AML y RAG se añaden después como extensiones evaluadas.

> ⚠️ **La regla que más importa de todo el documento: publica al cerrar el MVP.**
> Un proyecto terminado al 80 % y publicado vale infinitamente más que uno al
> 100 % que nunca sale. Las fases 6 y 7 se añaden *después*, sobre un proyecto
> que ya existe y ya se está enseñando.

---

## Semana 0 — Preparación (½ día)

- [ ] **Completar [`15-preparacion.md`](15-preparacion.md)** — instalaciones,
      verificaciones B1–B5 y material D1–D3. Es lo que evita las sorpresas
- [ ] Leer [`16-catalogo-operaciones.md`](16-catalogo-operaciones.md) para tener
      el mapa de operaciones en la cabeza
- [ ] Leer [`01-conceptos-fundamentales.md`](01-conceptos-fundamentales.md) entero
- [ ] Responder la [autoevaluación](01-conceptos-fundamentales.md#autoevaluación) sin mirar
- [ ] Leer [`02-arquitectura.md`](02-arquitectura.md) y entender cada ADR
- [ ] Montar el entorno ([`03-stack-y-entorno.md`](03-stack-y-entorno.md))
- [ ] Crear el repo en GitHub, **público desde el día uno**

> 💡 **Público desde el día uno.** El historial de commits que muestra la
> evolución del proyecto es parte del portfolio. Un repo que aparece de golpe con
> un único commit "initial commit" con 200 ficheros levanta sospechas
> razonables.

---

## Ciclo 1 · Fundamentos e ingesta (semanas 1–4)

**Objetivo: datos reales en disco, con un pipeline idempotente.**

| Día | Tarea | Entregable |
|---|---|---|
| 1 | `config/fx_sources.yml` + ingesta Frankfurter + esquema Pandera | ECB/proveedor único por divisa; rango pequeño en parquet |
| 1 | Backfill 2019→hoy con el endpoint de rango | ~2.500 días particionados |
| 2 | `src/fx/ingest/ine.py` con **paginación** y descubrimiento de tablas | FRONTUR en bronze |
| 2 | Ingesta de EGATUR (semilla del IPF), id verificado y ventana de 18 meses | Gasto CCAA × país en bronze |
| 2 | Descubrir y perfilar la tabla de **ETR/FAMILITUR** para viajes de residentes al exterior | Contrato emisor congelado en `config/ine_tablas.yml` |
| 3 | **Parser del XLS de AENA** ← medio día, no te frustres | Pasajeros por aeropuerto en bronze |
| 3 | Ingesta de Dataestur con las URLs de `config/` (clima, gasto) | Snapshots por hash |
| 4 | Calendario de festivos (ES por CCAA + países emisores) | Semillas + `holidays` |
| 4 | Envolver todo en assets de Dagster con particiones | `dagster dev` funcionando |
| 5 | Asset checks, reintentos, escritura atómica | Pipeline verde |
| 5 | **Verificación**: borrar una partición, relanzar, comprobar que reproduce | Prueba de idempotencia |

**Criterio de "hecho":**
- [ ] `dagster dev` muestra el grafo de assets con sus particiones
- [ ] Backfill completo ejecutado sin errores
- [ ] Reejecutar un día **no** duplica filas (verificado con un `COUNT`)
- [ ] Todos los esquemas validados con Pandera `strict=True`
- [ ] FRONTUR/EGATUR y ETR/FAMILITUR tienen ids, variables, unidades y fecha de verificación guardados
- [ ] Commit por fuente, con mensajes legibles

> ⚠️ **Las dos trampas de la semana 1.**
> **(a) La paginación del INE**: 500 resultados por página, sin aviso. Comprueba
> el número de filas contra lo que muestra la web del INE para ese periodo.
> **(b) El XLS de AENA**: filas de título, cabeceras en dos niveles, totales
> intercalados. Está presupuestado medio día. Control cruzado: la suma nacional
> debe parecerse a Eurostat `avia_paoc`.

---

## Ciclo 2 · Transformación y modelo analítico (semanas 5–8)

**Objetivo: datos limpios, modelados y testeados.**

| Día | Tarea |
|---|---|
| 1 | Proyecto dbt, `sources.yml` con freshness, primer modelo staging |
| 1–2 | Un modelo silver por fuente, con tests de unicidad, nulos y dominio |
| 2 | Diccionario de países → ISO2, con **test de cobertura al 100 %** |
| 3 | `dim_fecha` completa (2018–2027) con todas las variables de calendario |
| 3 | Tablas puente `br_festivo_ccaa` y `br_festivo_pais` |
| 4 | `dim_oficina`, `dim_divisa`, `dim_pais` — con `dbt snapshot` para las SCD 2 |
| 4 | Catálogo de oficinas: 20–25 oficinas en aeropuertos españoles reales, con su tipo de tráfico |
| 5 | **OP-20: el IPF** — reconstrucción país × aeropuerto ⭐ |
| 5 | Validación del IPF: marginales cuadran, convergencia registrada |
| 5 | `dbt docs generate` → revisar el grafo de linaje; batería de tests verde |

**Criterio de "hecho":**
- [ ] `dbt build` verde de punta a punta
- [ ] `dbt docs` con el linaje completo (**captura para el README**)
- [ ] ≥25 tests declarados
- [ ] Ningún nombre de tabla escrito a pelo: todo con `ref()` / `source()`
- [ ] **IPF converge y sus marginales coinciden con FRONTUR al 0,01 %**
- [ ] Los tres supuestos del IPF escritos en el README

> ⚠️ **El IPF (OP-20) es el cuello de botella real del proyecto.** Depende de tres
> fuentes y todo lo posterior cuelga de él. Si se atasca, para y resuélvelo: no
> avances a la semana 3 con un IPF que "más o menos" converge.

---

## Ciclo 3 · Simulador y validación (semanas 9–11)

**La semana más delicada.** Ver [`06-simulador.md`](06-simulador.md).

| Día | Tarea |
|---|---|
| 1 | Etapa 1: flujos mensuales separados `COMPRA_DIVISA` y `VENTA_DIVISA` |
| 1 | `config/parametros_simulador.yml` con **todos** los parámetros comentados |
| 2 | Etapa 2: desagregación mes→día→hora con perfiles normalizados |
| 3 | Etapa 3: atomización (Poisson + log-normal + redondeo + denominación) |
| 3 | Semilla derivada de la fecha → idempotencia de la aleatoriedad |
| 4 | Calibración separada: compras ↔ FRONTUR/EGATUR; ventas ↔ ETR/FAMILITUR |
| 4 | **Ruido con estructura**: autocorrelado, heterocedástico, con shocks |
| 5 | Las pruebas de validación vigentes + `03_validacion_simulador.ipynb` |
| 5 | Test de reconciliación integrado en `dbt build` |

**Criterio de "hecho":** el de [`06-simulador.md §9`](06-simulador.md#9-criterios-de-hecho).

> ⚠️ **No pases al Ciclo 4 sin que la validación pase.** Todo lo que viene
> después se apoya en estos datos. Si el simulador no reconcilia, el forecast y
> el AML no significan nada. Es la única dependencia dura del roadmap.

---

## Ciclo 4 · Gold, Power BI y publicación (semanas 12–16)

**Objetivo: el primer entregable enseñable.**

| Día | Tarea |
|---|---|
| 1 | `fct_transacciones`, con todos los tests de integridad |
| 1 | `fct_flujos_diarios` — compras y ventas separadas, **con ceros explícitos** |
| 2 | `fct_saldo_diario` con una política heurística inicial (la que se va a batir) |
| 2 | Exportación de parquet para Power BI |
| 3 | Modelo semántico: relaciones, `dim_fecha` marcada, tabla `_Medidas` |
| 3 | Medidas base + inteligencia de tiempo + concentración + semi-aditivas |
| 4 | Páginas 1–3 del informe |
| 5 | Páginas 4–6, incluida la de **calidad del dato** |
| 5 | Guardar en formato **PBIP**, capturas, README actualizado |

**Criterio de "hecho":** el de [`07-powerbi.md §9`](07-powerbi.md#9-criterios-de-hecho).

> 🎯 **Aquí ya tienes algo que enseñar.** Aunque pares el proyecto en este punto,
> tienes un pipeline serio, un modelo dimensional testeado y un dashboard. Es más
> de lo que presenta la mayoría de candidatos junior.

---

## Extensión A · Forecasting y tesorería

**La extensión que convierte predicción en decisión.** Ver
[`08-forecasting.md`](08-forecasting.md).

| Día | Tarea |
|---|---|
| 1 | Clasificación Syntetos–Boylan de las ~1.000 series del alcance completo |
| 1 | Los **4 baselines** implementados y evaluados |
| 2 | Ingeniería de variables (calendario, rezagos con `t-364`, ventanas, externas desfasadas) |
| 2 | Armazón de validación deslizante con gap de horizonte |
| 3 | LightGBM cuantílico global (4 cuantiles) + Croston/TSB en las intermitentes |
| 3 | Verificación de **cobertura empírica** y corrección de cruces de cuantiles |
| 4 | Reconciliación jerárquica (MinT) |
| 4 | Modelo de costes `h`/`p` y política newsvendor |
| 5 | **Simulación de la política y comparativa en euros** |
| 5 | Frontera de eficiencia + sensibilidad a `p/h` + gráficos finales |

**Criterio de "hecho":** el de [`08-forecasting.md §9`](08-forecasting.md#9-criterios-de-hecho).

### 🚩 Hito: PUBLICAR LA EXTENSIÓN

- [ ] README con **el número** en la primera pantalla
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

Ver [`09-aml.md`](09-aml.md).

| Día | Tarea |
|---|---|
| S6·1 | Descargar SAML-D, explorar, entender las 28 tipologías |
| S6·2 | Motor de reglas parametrizado (8 reglas) |
| S6·3 | Variables de comportamiento por cliente, con entropías |
| S6·4 | Isolation Forest + LOF, evaluados en SAML-D |
| S6·5 | **Precisión @ k**, AUC-PR, curva completa |
| S7·1 | Construcción del grafo con NetworkX |
| S7·2 | Comunidades, centralidad, k-core → estructuras detectadas |
| S7·3 | Score compuesto y priorización |
| S7·4 | SHAP + generación de explicaciones en lenguaje natural |
| S7·5 | Comparativa incremental (reglas → +anomalía → +grafo) y cola de alertas |

**Criterio de "hecho":** el de [`09-aml.md §7`](09-aml.md#7-criterios-de-hecho).

---

## Extensión C · RAG normativo

Ver [`10-rag-normativo.md`](10-rag-normativo.md).

| Día | Tarea |
|---|---|
| 1 | Descarga y parseo estructural del corpus (artículo/apartado) |
| 1 | Estrategias de troceado (5 variantes) |
| 2 | **Conjunto dorado: 50 preguntas**, con 5 negativas ← lo más laborioso |
| 3 | Indexación vectorial + BM25 + fusión RRF + reranker |
| 3 | Generación con Ollama y prompt de citación obligatoria |
| 4 | Armazón de evaluación con RAGAS, y los 5 experimentos |
| 5 | Análisis de resultados, contraste de hipótesis, integración con las alertas AML |

**Criterio de "hecho":** el de [`10-rag-normativo.md §9`](10-rag-normativo.md#9-criterios-de-hecho).

---

## Reglas de disciplina

1. **Ninguna fase empieza sin que la anterior cumpla sus criterios de "hecho".**
   Un proyecto con cinco fases al 70 % no vale nada; uno con tres al 100 %, sí.
2. **Commits diarios, con mensajes que expliquen el porqué**, no el qué.
3. **La documentación se actualiza en el mismo commit que el código.** Si la spec
   y el código divergen, el proyecto ha dejado de ser fiable.
4. **Si algo tarda el doble de lo previsto, recorta alcance, no calidad.** Menos
   oficinas, menos divisas, menos años. La arquitectura no cambia.
5. **Publica el MVP al cerrar el Ciclo 4, pase lo que pase.**

## Si el tiempo se reduce

Orden de recorte, de menos a más doloroso:

1. Fase 7 (RAG) → fuera
2. Fase 6 (AML) → solo el nivel de reglas + Isolation Forest, sin grafo
3. Reconciliación jerárquica → fuera (predice solo a nivel oficina × divisa)
4. Páginas 5 y 6 de Power BI → fuera
5. Reducir a 5 oficinas × 8–10 divisas × 24 meses

**Lo que NO se recorta nunca:** la idempotencia del pipeline, la validación del
simulador, los baselines del forecast, y la métrica en euros. Eso es el proyecto;
lo demás es superficie.

---

Siguiente: [`12-runbook.md`](12-runbook.md)
