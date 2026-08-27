# 18 — Itinerario profesional: datos e IA aplicado a este proyecto

> **Propósito.** Este documento convierte `fx-aeropuertos` en un plan de
> aprendizaje. El objetivo no es acumular herramientas, sino poder construir,
> explicar, operar y mejorar un sistema de datos de extremo a extremo.

## 1. Qué hace cada perfil (y qué comparte)

Los títulos cambian entre empresas. Las fronteras útiles son estas:

| Perfil | Pregunta que responde | Entregable típico | Parte de este proyecto |
|---|---|---|---|
| **Data Analyst / BI** | ¿Qué ha pasado y por qué? | Modelo semántico, métricas y dashboard | Gold, Power BI, DAX y narrativa de negocio |
| **Analytics Engineer** | ¿Cómo convertimos datos fiables en métricas reutilizables? | Modelos dbt, tests, documentación | Bronze → silver → gold y modelo dimensional |
| **Data Engineer** | ¿Cómo llegan, se transforman y se sirven datos fiables cada día? | Pipelines, contratos, observabilidad, infraestructura | Ingesta, Parquet, DuckDB, Dagster, CI y runbook |
| **Data Scientist** | ¿Qué ocurrirá o qué decisión es mejor bajo incertidumbre? | Experimentos, modelos, evaluación | Forecast por cuantiles y política newsvendor |
| **ML / AI Engineer** | ¿Cómo llevamos un modelo o LLM a un producto evaluable y seguro? | Servicio, evaluación, trazas, despliegue | AML y RAG normativo |

**Prioridad de este proyecto:** Data Engineer → Analytics Engineer/BI → Data
Science aplicada → AI Engineering. No intentes ser especialista de todo antes
de terminar el núcleo: un pipeline pequeño, fiable y explicable vale más que
cinco demos de IA desconectadas.

Piensa en un perfil en **T**: la barra vertical es ingeniería de datos; la
horizontal permite colaborar con analítica, ciencia de datos e IA. Para este
proyecto las prioridades son:

| Prioridad | Competencia | Evidencia |
|---|---|---|
| **P0** | SQL, Python, Git, terminal y estadística básica | Consultas, tests y scripts que explicas sin notas |
| **P1** | Modelado, Parquet, dbt, calidad y orquestación | Bronze → silver → gold recuperable |
| **P2** | CI, observabilidad, cloud y comunicación | Runbook, linaje y dashboard |
| **P3** | Forecasting, AML, RAG y MLOps/LLMOps | Extensiones medidas tras publicar el núcleo |

**Fuera del alcance de este proyecto, y por tanto fuera de esta tabla:**
inferencia y A/B testing, estructuras de datos y complejidad algorítmica, y redes
neuronales desde dentro. Son competencias reales; simplemente este proyecto no
las ejercita, y tenerlas listadas sin evidencia produce falsa tranquilidad. Si
interesan, se estudian aparte y se dice que se estudiaron aparte.

## 2. Orden de aprendizaje recomendado

Cada bloque tiene una evidencia concreta. No pases al siguiente porque hayas
visto vídeos: pásalo cuando puedas producir y defender su evidencia.

| Bloque | Qué aprender | Dónde se practica | Evidencia aquí |
|---|---|---|---|
| A. Fundamentos | Terminal, Git, Python, entornos, HTTP, JSON/CSV/Parquet, SQL | Ciclo 0.5 | Ingesta de una fuente con test y commit legible |
| B. Ingeniería de datos | Modelado, calidad, idempotencia, particiones, backfill, orquestación | Ciclos 1 y 2 | Pipeline reproducible y operado |
| C. Analítica | Estrella, grano, DAX, visualización y comunicación | Ciclo 0.5 (primer contacto) y Ciclo 4 | Dashboard Power BI que responde preguntas de negocio |
| D. Estadística y forecasting | Distribuciones, series temporales, validación temporal, coste de error | Ciclo 3B y Extensión A | Baselines y política de inventario evaluada en euros |
| E. ML clásico | Features, desbalanceo, clasificación/anomalía, explicabilidad | Extensión B | Detector AML con métricas adecuadas |
| F. IA generativa | Embeddings, RAG, evaluación, seguridad y observabilidad | Extensión C | RAG que cita fuentes y sabe abstenerse |
| G. Producción cloud | IAM, secretos, almacenamiento, coste, CI/CD e IaC | **Sin ciclo asignado — ver aviso** | Una migración pequeña y documentada a cloud o LocalStack |

> ⚠️ **Una competencia sin ciclo asignado es una competencia que no se adquiere**
> El bloque G y el SQL avanzado estaban declarados como prioritarios y no tenían
> ni una sola tarea en el roadmap. Dos correcciones, ya aplicadas en
> [`11-roadmap.md`](11-roadmap.md):
> - **SQL avanzado** tiene ahora un *cuaderno SQL* por ciclo: diez consultas sobre
>   los datos propios con su `EXPLAIN` leído y comentado. Empieza por la más
>   natural del proyecto: `fct_saldo_diario` es un saldo acumulado, o sea **una
>   función de ventana de libro de texto**, y hasta ahora no se nombraba como tal.
> - **Cloud** sigue sin ciclo, y por eso hay que decidirlo explícitamente: o entra
>   como un bloque de 15–25 h después de publicar el MVP (una tabla gold en S3 o
>   MinIO, una consulta Athena, y un documento de IAM, coste y vuelta atrás), o se
>   declara fuera de alcance. Lo que no puede seguir es figurar como P2 sin que
>   nadie la haga.

### El mínimo viable para buscar prácticas o un puesto junior

Termina **A–C** y publica una versión honesta del proyecto. Añade D para una
historia diferencial de negocio. E y F son extensiones valiosas, pero no son un
requisito para que el pipeline sea serio.

El primer mínimo publicable puede ser aún menor: Frankfurter y una fuente
mensual, bronze particionado, dos o tres modelos dbt, tests, un backfill corto,
una ejecución por fecha y una página de Power BI. Después se amplía.

## 3. Fundamentos que debes dominar de verdad

### Programación y software

- **Python:** funciones pequeñas, tipos, excepciones, ficheros, paquetes,
  `pytest`, logging y depuración. Aprende `pandas` para leer código ajeno y
  **Polars** para este proyecto; la idea importante es el dato tabular, no la
  marca de la librería.
- **SQL (prioridad máxima):** `SELECT`, `JOIN`, `GROUP BY`, CTE, funciones de
  ventana, fechas, `CASE`, `NULL`, planes de consulta e índices/particiones.
  Escribe primero la consulta que responde a la pregunta antes de usar Python.
- **Git y GitHub:** ramas cortas, commits que expliquen el motivo, pull request,
  revisión y CI. No subas secretos, datos personales ni ficheros generados.
- **Linux/consola y redes:** rutas, procesos, variables de entorno, HTTP,
  códigos de estado, paginación, reintentos, *timeouts* y límites de API.
- **Pruebas:** prueba una función, un contrato de datos y el pipeline completo.
  En dbt, los *data tests* expresan qué filas no deberían existir.

### Datos e ingeniería

- **Modelado:** grano antes que columnas; claves naturales y subrogadas;
  dimensiones, hechos, SCD y relaciones 1:*.
- **Fiabilidad:** idempotencia, escritura atómica, deduplicación, *late data*,
  evolución de esquema, linaje, frescura, volumen y alertas.
- **Lakehouse:** objeto/archivo crudo inmutable → Parquet tipado y particionado
  → tablas de consumo. Bronze/silver/gold describe responsabilidades, no tres
  carpetas mágicas.
- **Operación:** orquestador, dependencias, reintentos con límite, backfill,
  runbook, coste y recuperación ante un fallo.
- **Cloud:** domina los conceptos antes que un proveedor. Después elige AWS o
  Azure según ofertas objetivo: almacenamiento (S3/ADLS), SQL analítico
  (Athena/Synapse/BigQuery), identidades, secretos, monitorización e IaC
  (Terraform). No necesitas Spark hasta que haya una razón de volumen o
  latencia; DuckDB + dbt es la elección correcta aquí.
- **Bases operacionales:** DuckDB enseña OLAP. Aprende también PostgreSQL a
  nivel básico —transacciones, índices, permisos y concurrencia— para entender
  por qué una base OLTP y un almacén analítico resuelven problemas diferentes.

## 4. Matemáticas, estadística y algoritmos: qué sí y qué no

No necesitas ser matemático para Data Engineering. Sí necesitas interpretar
resultados, detectar un mal experimento y no aplicar una métrica incorrecta.

| Tema | Nivel objetivo | Aplicación directa |
|---|---|---|
| Aritmética, porcentajes, álgebra | **Imprescindible** | ratios, márgenes, coste, DAX, normalización |
| Estadística descriptiva | **Imprescindible** | media, mediana, cuantiles, varianza, sesgo, outliers |
| Probabilidad y distribuciones | **Imprescindible para DS/ML** | Poisson, log-normal, incertidumbre y simulador |
| Inferencia y experimentación | **Importante** | intervalos, hipótesis, tamaño muestral, A/B tests |
| Álgebra lineal | **Importante para ML/IA** | vectores, matrices, producto escalar, embeddings, IPF |
| Cálculo | **Útil, no bloqueo inicial** | intuición de derivada, gradiente y optimización |
| Optimización | **Útil para DS/IA** | calibración y función de coste |
| Estructuras de datos y complejidad | **Importante en software** | listas, diccionarios, colas, árboles, grafos, Big-O |
| Redes neuronales | **Fundamento conceptual para IA** | pesos, activaciones, pérdida, gradiente, sobreajuste |

**Árboles binarios:** aprende qué son y la intuición de complejidad; no son una
prioridad para este proyecto. En cambio, los **árboles de decisión / gradient
boosting** sí lo son porque LightGBM aparece en forecasting. Los **grafos** sí
son relevantes en AML porque representan clientes y transacciones conectadas.

### Ruta práctica de estadística

1. Describe una serie sin modelarla: distribución, ceros, estacionalidad,
   autocorrelación y valores anómalos.
2. Compara siempre con un baseline y separa tiempo de entrenamiento y prueba.
3. Traduce el error a coste. Un MAPE bonito no basta si causa rupturas de stock.
4. Distingue correlación, causalidad y fuga temporal. Un modelo predictivo no
   demuestra que una variable cause otra.

## 5. IA moderna aplicada a datos

### RAG, fine-tuning y agentes no son sinónimos

| Técnica | Úsala cuando | No la uses para |
|---|---|---|
| **RAG** | El conocimiento cambia, debe citarse o vive en documentos | Memorizar una norma que puede actualizarse |
| **Fine-tuning** | Quieres un comportamiento/formato muy consistente y tienes ejemplos evaluados | "Meter documentos" en el modelo |
| **Prompting + herramientas** | El modelo debe consultar datos o ejecutar acciones con permisos controlados | Dar acceso libre a producción |
| **Embeddings** | Necesitas representar significado para buscar, agrupar o recomendar | Sustituir pruebas de recuperación |
| **Modelo predictivo clásico** | Predices una cifra, clase o riesgo a partir de datos tabulares | Generar texto o razonar sobre documentación |

**Regla de decisión:** primero define la tarea, una métrica y un conjunto de
evaluación; después escoge RAG, fine-tuning o ninguna de las dos. Para la
normativa de este proyecto, RAG con citas es la primera opción. Fine-tuning no
es una fase necesaria: solo se justificaría si, tras evaluar, el modelo no
cumple de forma estable el formato o la política de abstención.

### Qué es un *AI harness*

Un *harness* no es un modelo; es el armazón de ingeniería que hace que un modelo
sea utilizable y comprobable. Para este proyecto incluye:

1. entrada validada y contexto mínimo;
2. recuperación con filtros, permisos y versiones del corpus;
3. prompt y herramientas versionados;
4. límites de coste, tiempo y permisos;
5. trazas de consulta → documentos recuperados → respuesta;
6. evaluación automática y revisión humana de casos fallidos;
7. mecanismos de abstención y escalado.

En un sistema AML, el LLM **no decide** que una operación sea delito ni bloquea
clientes. Puede resumir una alerta y enlazar artículos recuperados; la decisión
sigue siendo humana y auditable.

### Fundamentos de LLM que debes entender

- Tokens, ventana de contexto, temperatura y salida estructurada.
- Embeddings y similitud coseno; por qué la búsqueda híbrida suma términos
  exactos (BM25) y significado (vectorial).
- Transformer a nivel conceptual: atención, capas, pesos y predicción del
  siguiente token. No hace falta implementar uno desde cero al principio.
- Entrenamiento, validación, sobreajuste, instrucciones de sistema, inyección
  de prompt, datos sensibles, evaluación y observabilidad.
- Restricciones: alucinación, documentos obsoletos, sesgos, coste y latencia.

## 6. Cambios de alcance para que el proyecto enseñe de verdad

1. **El MVP son los ciclos 0.5 a 4 de [`11-roadmap.md`](11-roadmap.md), ~30
   semanas a 12,5 h/semana.** Forecasting, AML y RAG son extensiones separadas que
   se publican aparte. Y hay una publicación **antes**: la rebanada vertical de la
   semana 3.
2. **Empieza pequeño:** 5 aeropuertos, 8–10 divisas y 24 meses. Amplía solo
   cuando el pipeline sea reproducible. El volumen no es una señal de calidad.
3. **Convierte cada fase en una pregunta de entrevista.** Escribe una breve
   nota: problema, decisión, evidencia, limitación y siguiente mejora.
4. **Separa lo real, estimado y sintético en cada tabla, visual y resultado.**
   La transparencia ya es un punto fuerte del diseño y debe mantenerse.
5. **Observabilidad desde el Ciclo 1, con operación propia (OP-12):** número de
   filas, fecha máxima, porcentaje de nulos, cobertura de países/divisas y enlace
   a fallos, **escritos a una tabla en cada ejecución**. La página de calidad de
   Power BI sale de esos datos, no de texto manual. Antes esto estaba declarado
   como requisito y no lo producía ninguna operación: la página de calidad no
   habría tenido de dónde salir.
6. **No implementes cloud por decoración.** Cuando el MVP sea estable, migra
   una ingesta y una tabla a un entorno de prueba o LocalStack; documenta IAM,
   coste, secretos y cómo volver atrás.

## 7. Definición de éxito y portfolio

Al publicar debes poder responder sin leer apuntes:

- ¿Cuál es el grano de cada tabla y qué evita duplicados?
- ¿Qué ocurre si una API cambia el esquema, llega tarde o falla a mitad?
- ¿Qué parte del resultado procede de datos observados y cuál de supuestos?
- ¿Por qué un cuantil determinado por costes puede ser mejor que la media, y
  cómo se comprueba que cumple el objetivo de servicio?
- ¿Cómo se valida que forecast, detector y RAG no se están engañando?
- ¿Cómo trasladarías el diseño local a un proveedor cloud y qué cambiaría?

El README final debe incluir: diagrama, una captura del dashboard, el resultado
cuantificado, arquitectura, instrucciones reproducibles, calidad/linaje,
limitaciones, coste y una demo corta. Eso demuestra más madurez que listar todas
las librerías.

### Qué se aplaza conscientemente

- Spark, Kafka, Flink y streaming mientras el caso siga siendo batch y pequeño.
- Kubernetes, microservicios, data mesh, multi-cloud y Terraform avanzado.
- Deep learning desde cero, agentes autónomos y fine-tuning sin evaluación.
- Certificaciones como sustituto de SQL, depuración y entrega real.

### Rutina para aprender mientras construyes

1. Antes de una operación, escribe entrada, salida, grano, fallos y prueba.
2. Durante el cambio, alterna código, consulta SQL y lectura de la evidencia.
3. Al cerrar, revisa el diff, ejecuta el criterio de hecho y escribe bitácora.
4. Al cerrar cada ciclo, **graba dos minutos de audio** diciendo la sección «Para
   la entrevista» de tu última entrada de bitácora, sin leerla. No hay que
   publicarlo: escucharlo una vez es el ejercicio. Un hábito que no deja artefacto
   no se puede saber si se hizo, y por eso se deja de hacer.
5. Cada dos semanas, mejora una evidencia visible del portfolio.

## 8. Fuentes de aprendizaje primarias

- [Documentación de dbt sobre data tests](https://docs.getdbt.com/docs/build/data-tests): los tests son consultas que devuelven filas que incumplen un contrato.
- [Documentación de asset checks de Dagster](https://docs.dagster.io/guides/test/asset-checks): controles de calidad ligados a los activos del pipeline.
- [Guía de recuperación de OpenAI](https://developers.openai.com/api/docs/guides/retrieval) y [guía de evaluaciones](https://developers.openai.com/api/docs/guides/evals): recuperación y evaluación antes de optimizar un sistema LLM.
- [Documentación de optimización de modelos de OpenAI](https://developers.openai.com/api/docs/guides/model-optimization): fine-tuning es una opción de optimización, no el punto de partida.
- [Proyectos PBIP de Microsoft](https://learn.microsoft.com/es-es/power-bi/developer/projects/projects-overview): formato versionable de Power BI; sigue en vista previa, así que conserva también instrucciones de recuperación/exportación.

---

Siguiente recomendado: vuelve a [`11-roadmap.md`](11-roadmap.md) y ejecuta
solamente la semana/fase que corresponda a tu nivel actual.
