# 14 — Glosario

Cada término en una o dos frases. Si algo del proyecto suena a chino, empieza
aquí.

## Ingeniería de datos

**Activo (asset).** Un dataset que el pipeline produce. Los orquestadores
modernos razonan sobre activos ("¿está fresco el dato?") en vez de sobre tareas
("¿corrió el script?").

**Aditividad.** Si una métrica se puede sumar por todas las dimensiones
(aditiva), por todas menos el tiempo (semi-aditiva, como un saldo) o por ninguna
(no aditiva, como un tipo de cambio).

**Backfill.** Rellenar el histórico ejecutando el pipeline sobre fechas pasadas,
con el mismo código que la ejecución diaria.

**Bronze / Silver / Gold.** Las tres capas del medallón: crudo inmutable → limpio
por fuente → modelo de negocio.

**Clave natural (NK).** El identificador de negocio del origen (el código de
oficina). Puede cambiar o reutilizarse.

**Clave subrogada (SK).** Un entero sin significado de negocio, generado por ti.
Estable, rápido en joins, y necesario para las SCD 2.

**Contrato de datos.** La especificación de qué garantiza una tabla: columnas,
tipos, unicidad, frescura. Permite construir encima con confianza.

**dbt.** Herramienta que convierte `SELECT`s en tablas, gestiona dependencias,
ejecuta tests y genera linaje. El estándar de la capa de transformación.

**ELT / ETL.** Cargar-y-transformar vs. transformar-y-cargar. ELT es el paradigma
actual: el almacenamiento es barato y los motores columnares son rápidos.

**Esquema en estrella.** Modelo con una tabla de hechos rodeada de dimensiones.
Lo que Power BI espera.

**Fuga de datos (leakage).** Usar información que no estaba disponible en el
momento de la predicción. Métricas fantásticas, producción desastrosa.

**Grano.** Qué representa exactamente una fila de una tabla de hechos. Se declara
antes de crear la tabla.

**Idempotencia.** Ejecutar N veces = ejecutar una vez. La propiedad que hace
seguros el backfill y el reproceso.

**JSON-stat.** Formato estándar para datos estadísticos con dimensiones. Lo usa
Eurostat.

**Late-arriving data.** Datos que llegan después de que su periodo se haya
cerrado, o que se revisan. Obliga a recargar ventanas móviles.

**Linaje.** El grafo de dependencias entre datasets. Sirve para depurar hacia
atrás y para análisis de impacto hacia delante.

**Medallón.** La arquitectura de tres capas bronze/silver/gold.

**Partición.** Subdivisión física de un dataset, normalmente por fecha, en
carpetas `columna=valor`. Unidad de reescritura y de poda de lecturas.

**Parquet.** Formato columnar, comprimido y tipado. El estándar del
almacenamiento analítico.

**Particionado Hive.** La convención `columna=valor` en los nombres de carpeta,
que los motores interpretan como columnas.

**Poda de particiones (partition pruning).** Descartar ficheros sin abrirlos
gracias al nombre de la carpeta. Lo que abarata Athena.

**Predicate pushdown.** Empujar el filtro hasta el nivel de lectura para saltarse
bloques de datos. Parquet lo permite con sus estadísticas por *row group*.

**SCD (Slowly Changing Dimension).** Cómo se trata un atributo dimensional que
cambia. Tipo 1 sobrescribe; **tipo 2** crea una fila nueva con vigencias y
conserva la historia.

**Small files problem.** Miles de ficheros diminutos: el coste de abrirlos domina
sobre el de leerlos.

**Snapshot (dbt).** Mecanismo de dbt que implementa SCD tipo 2 automáticamente.

**Vintage.** La versión de un dato tal como se conocía en una fecha. Necesario
para entrenar modelos sin fuga por revisiones.

**IPF (Iterative Proportional Fitting).** También *raking* o algoritmo RAS.
Reconstruye una tabla de contingencia cuando conoces sus marginales pero no la
conjunta, ajustando alternativamente filas y columnas sobre una semilla. Es cómo
este proyecto obtiene la distribución de turistas por país y aeropuerto.

**Marginal.** El total de una fila o de una columna de una tabla cruzada. Las
marginales se conocen; la conjunta, a menudo no.

**Semilla (seed) del IPF.** La matriz inicial que aporta la *estructura*
(qué celdas pesan más entre sí). El IPF conserva esa estructura y ajusta la
escala hasta cumplir las marginales.

**Secreto estadístico.** Supresión por parte del instituto estadístico de valores
con muestra insuficiente. **No son ceros**: tratarlos como tales bloquea esas
celdas en el IPF.

## Modelado y ML

**Backtesting.** Evaluar un modelo simulando cómo habría funcionado en el pasado,
respetando el orden temporal.

**Baseline.** Método simple contra el que se compara. Si el modelo no lo gana, no
aporta.

**Cobertura empírica.** Proporción real de observaciones por debajo del cuantil
predicho. Debe acercarse al nominal; si no, el modelo está mal calibrado.

**CRPS.** Métrica de calidad de una predicción probabilística completa.

**Croston / SBA / TSB.** Métodos específicos para demanda intermitente: modelan
por separado la frecuencia y el tamaño de la demanda. **SBA** (*Syntetos–Boylan
Approximation*) corrige el sesgo al alza del Croston original.

**Cuantil.** El valor por debajo del cual cae una proporción dada de la
distribución. El p90 deja el 90 % de los casos por debajo.

**Demanda intermitente.** Series con muchos ceros y picos ocasionales. Los
modelos estándar fallan con ellas.

**Drift.** Que la relación entre variables y objetivo cambie con el tiempo. Es la
razón de reentrenar.

**Isolation Forest.** Detector de anomalías que aísla los puntos raros con
particiones aleatorias. Rápido y sin supuestos de distribución.

**Kaggle / M5.** La competición de forecasting de referencia; de ahí sale la
práctica del modelo global con LightGBM.

**MASE.** Error absoluto medio escalado por el del naive. Independiente de la
escala y **funciona con ceros**, a diferencia de MAPE.

**MinT.** Método de reconciliación jerárquica que reparte los residuos
minimizando la traza de la matriz de covarianzas.

**Modelo global.** Un único modelo entrenado sobre todas las series, con
identificadores como variables. Gana casi siempre al modelo-por-serie.

**Newsvendor.** Problema clásico de decidir una cantidad bajo demanda incierta
con costes asimétricos. Su solución es un cuantil.

**Pinball loss.** Función de pérdida de la regresión cuantílica; también la
métrica para evaluarla.

**Precisión @ k.** De las k predicciones con mayor score, cuántas son correctas.
La métrica operativa cuando la capacidad de revisión es limitada.

**Quantile crossing.** Que el p80 predicho supere al p90 por entrenarlos por
separado. Se corrige ordenando.

**Ratio crítico.** `p/(p+h)` en el newsvendor: el cuantil que hay que pedir.

**Reconciliación jerárquica.** Ajustar predicciones de distintos niveles para que
sumen de forma coherente.

**Regresión cuantílica.** Predecir un cuantil concreto en vez de la media.
LightGBM la soporta con `objective='quantile'`.

**Syntetos–Boylan.** Criterio para clasificar series en suaves, erráticas,
intermitentes o grumosas según su intermitencia y variabilidad.

**SHAP.** Método de atribución que reparte la predicción entre las variables.
Imprescindible cuando hay que justificar una decisión.

**Validación deslizante (walk-forward).** Entrenar con el pasado y evaluar con el
futuro inmediato, repitiendo el proceso desplazando la ventana.

## AML y regulación

**AML / PBC.** *Anti-Money Laundering* / Prevención del Blanqueo de Capitales.

**AUC-PR.** Área bajo la curva precisión-exhaustividad. La métrica correcta con
clases muy desbalanceadas; AUC-ROC engaña.

**Diligencia debida.** Obligación de identificar y conocer al cliente.

**GAFI / FATF.** Organismo internacional que fija estándares AML y publica listas
de jurisdicciones de alto riesgo.

**PEP.** Persona con Responsabilidad Pública. Sujeta a diligencia reforzada.

**SEPBLAC.** El supervisor español en materia de prevención del blanqueo.

**Structuring / smurfing.** Fraccionar una cantidad grande en operaciones
pequeñas para no superar el umbral de reporte.

**Sujeto obligado.** Entidad legalmente obligada a aplicar medidas de prevención
del blanqueo. Las casas de cambio lo son.

**Tipología.** Un patrón conocido de blanqueo.

## RAG e IA

**BM25.** Algoritmo clásico de recuperación léxica. Excelente con términos
exactos, que es donde la búsqueda semántica flojea.

**Chunking (troceado).** Dividir documentos en fragmentos indexables. La decisión
más determinante de la calidad de un RAG.

**Conjunto dorado (golden set).** Preguntas con respuesta correcta conocida, para
evaluar objetivamente.

**Cross-encoder.** Modelo que puntúa la relevancia de un par (consulta,
fragmento) leyéndolos juntos. Preciso pero lento: se usa para reordenar unos
pocos candidatos.

**Embedding.** Vector que representa el significado de un texto. Textos parecidos
quedan cerca en el espacio vectorial.

**Faithfulness.** Grado en que la respuesta se apoya en el contexto recuperado.
Mide alucinación.

**Hit rate @ k.** Si el fragmento correcto está entre los k recuperados.

**Búsqueda híbrida.** Combinar recuperación vectorial y léxica. Casi siempre
mejor que cualquiera de las dos por separado.

**MRR.** *Mean Reciprocal Rank*: la inversa de la posición del primer acierto.
Mide si lo relevante sale arriba.

**RAG.** *Retrieval-Augmented Generation*: recuperar fragmentos relevantes y
generar la respuesta a partir de ellos. Permite citar la fuente.

**RAGAS.** Librería de evaluación de RAG (fidelidad, relevancia, precisión del
contexto).

**Reranking.** Reordenar los candidatos recuperados con un modelo más caro y
preciso.

**RRF.** *Reciprocal Rank Fusion*: forma simple y robusta de combinar dos
rankings.

## AWS

**Athena.** Consultas SQL sobre ficheros en S3, sin servidor. Se paga por byte
escaneado. El equivalente cloud de DuckDB en este proyecto.

**Bedrock.** Servicio gestionado de modelos de IA.

**EMR.** Clústeres gestionados de Spark/Hadoop.

**Glue.** ETL gestionado. Incluye el **Data Catalog** (metadatos de las tablas) y
los **crawlers** (que infieren esquemas).

**LocalStack.** Emulador de servicios AWS en Docker. Permite practicar sin
cuenta y sin factura.

**MWAA.** Airflow gestionado por AWS.

**Redshift.** Almacén de datos analítico columnar.

**S3.** Almacenamiento de objetos. Donde vive el *data lake*.

---

Volver al [índice](README.md).
