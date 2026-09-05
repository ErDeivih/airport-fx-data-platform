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

**Atomicidad / durabilidad.** Atómico: la operación ocurre entera o no ocurre
(un `os.replace` publica un nombre de una vez). Duradero: una vez confirmada,
sobrevive a un corte de corriente, lo que exige `fsync`. Son propiedades
**distintas**: lo atómico puede perderse si no es duradero.

**Bronze / Silver / Gold.** Las tres capas por responsabilidad: bronze refleja la
fuente sin lógica de negocio; silver limpia y tipa **una fuente por tabla**; gold
cruza fuentes y modela el negocio. Lo que las separa es **qué está prohibido en
cada una**, no dónde están los ficheros.

**Clave natural (NK).** El identificador de negocio del origen (el código de
oficina). Puede cambiar o reutilizarse.

**Clave subrogada (SK).** Un identificador sin significado de negocio, generado
por ti. Estable, rápido en joins y necesario para las SCD 2. Suele ser un entero;
en modelos distribuidos (Data Vault) se usan hashes, precisamente para no depender
de una secuencia central.

**Contrato de datos.** Qué garantiza una tabla —columnas, tipos, unicidad,
frescura— **más** quién la posee, quién la consume, cómo se versiona y cómo se
deprecia un cambio. Sin esas cuatro últimas cosas no es un contrato: es un
`schema.yml`.

**Data interval (fecha lógica).** El periodo que procesa una ejecución, distinto
de la hora en la que arranca: la ejecución del día D procesa D-1. Confundir
"fecha de ejecución" con "fecha del dato" es el error clásico de orquestación, y
el motivo de que Airflow renombrara `execution_date` a `logical_date`.

**Dimensión conformada.** La misma dimensión, con las mismas claves, compartida
por varios hechos o *marts*. Es lo que permite comparar métricas entre modelos.

**Dimensión degenerada.** Un identificador de negocio que vive **en la tabla de
hechos y no tiene tabla de dimensión**: el número de factura, de ticket o de
transacción. Si tiene tabla y clave foránea, no es degenerada.

**dbt.** Herramienta que convierte `SELECT`s en tablas, gestiona dependencias,
ejecuta tests y genera linaje. El estándar de la capa de transformación.

**ELT / ETL.** Cargar-y-transformar vs. transformar-y-cargar. ELT es el paradigma
actual: el almacenamiento es barato y los motores columnares son rápidos.

**Effectively-once.** Reintentar una operación **idempotente** tantas veces como
haga falta (*at-least-once*) produce el mismo efecto que haberla hecho exactamente
una vez. Es la respuesta correcta a "¿cómo garantizas que no se duplica?".

**Esquema en estrella.** Una tabla de hechos rodeada de dimensiones
**desnormalizadas** (un solo salto de join). Si las dimensiones se normalizan en
sub-tablas, es un copo de nieve.

**Fuga de datos (leakage).** Que el modelo vea información que no debería. La
variante **temporal** es usar algo no disponible en el momento de la predicción;
la variante de **objetivo** es una variable derivada de la propia etiqueta, sin
componente temporal. Métricas fantásticas, producción desastrosa.

**Grano.** Qué representa exactamente una fila de una tabla. Se declara antes de
crear la tabla, en una frase y en presente.

**Iceberg / Delta / Hudi.** Formatos de **tabla**: una capa de metadatos encima de
los parquet que confirma los cambios mediante un manifiesto. Aportan
transacciones ACID, viaje en el tiempo y evolución de esquema, y resuelven el
problema de publicar atómicamente una partición de varios ficheros. Este proyecto
prescinde de ellos porque cada partición es un solo fichero (ADR-012).

**Idempotencia vs. determinismo.** Idempotente: repetir la operación deja el
mismo estado. Determinista respecto a la entrada: la misma entrada produce la
misma salida. Cuando la fuente **revisa** un dato, reejecutar produce un estado
nuevo: eso no es perder idempotencia, es **convergencia a la fuente**.

**Idempotencia.** Ejecutar N veces = ejecutar una vez. La propiedad que hace
seguros el backfill y el reproceso.

**JSON-stat.** Formato estándar para datos estadísticos con dimensiones. Lo usan
el INE y Eurostat.

**Late-arriving data.** Datos que llegan después de que su periodo se haya
cerrado. Ojo: en vocabulario Kimball un *late-arriving fact* obliga a apuntarlo a
la versión SCD 2 **vigente en su fecha de evento**, no a la actual. Es un problema
distinto de la **revisión** de una cifra ya publicada, que se resuelve con
ventanas móviles y vintages.

**Medallón.** El nombre que da Databricks a la organización por capas de
responsabilidad creciente. En dbt se llama *staging / intermediate / marts*; en
otras casas, *landing / cleansed / curated*.

**MERGE (upsert).** Insertar lo nuevo y actualizar lo existente en una sola
operación, por clave. Es la alternativa al overwrite de partición cuando el
almacén admite escrituras.

**Linaje.** El grafo de dependencias entre datasets. Sirve para depurar hacia
atrás y para análisis de impacto hacia delante.

**Partición.** Subdivisión de un dataset por el valor de una o varias columnas,
de forma que cada trozo se puede leer o reescribir por separado. No exige
carpetas: puede ser lógica (rangos en PostgreSQL, `PARTITION BY` en BigQuery).

**Parquet.** Formato **híbrido** (PAX): filas agrupadas en *row groups*, y dentro
de cada uno los datos por columnas, en páginas. Comprimido y tipado. Esa
estructura es la que explica el salto de bloques.

**Particionado Hive.** La convención `columna=valor` en los nombres de carpeta,
que los motores interpretan como columnas.

**Poda de particiones (partition pruning).** Descartar ficheros sin abrirlos
gracias al nombre de la carpeta. Lo que abarata Athena.

**Predicate pushdown.** Empujar el filtro hasta la capa de lectura, en vez de
leerlo todo y filtrar después. Es general (también lo hacen JDBC o Spark contra su
fuente). En Parquet su consecuencia es el ***row-group skipping***: descartar
bloques gracias a las estadísticas, **siempre que los datos estén ordenados por
esa columna al escribir**.

**Projection pushdown.** Leer solo las columnas necesarias. La ventaja principal
del formato columnar, y la que más se nota.

**Reconciliación (contra una fuente externa).** Comprobar que un agregado propio
coincide con una cifra publicada por un tercero. Es el control de calidad más
potente que existe, porque valida contra algo que no controlas.

**SCD (Slowly Changing Dimension).** Cómo se trata un atributo dimensional que
cambia. Tipo 1 sobrescribe; **tipo 2** crea una fila nueva con vigencias y
conserva la historia.

**Small files problem.** Miles de ficheros diminutos: el coste de abrirlos domina
sobre el de leerlos.

**Snapshot (dbt).** Mecanismo de dbt que materializa una SCD tipo 2. Con dos
avisos: solo captura lo que ve **cuando se ejecuta** (un cambio que va y vuelve
entre ejecuciones no existe), y es el único artefacto con estado acumulativo, es
decir, el único que no se reconstruye borrando y reejecutando.

**Tabla puente (bridge).** Tabla que resuelve una relación muchos-a-muchos entre
un hecho y una dimensión, o entre dos dimensiones: `br_festivo_ccaa` (fecha ×
CCAA) evita meter en `dim_fecha` una columna que no es del grano del día.

**Vintage.** La versión de un dato tal como se conocía en una fecha. Necesario
para entrenar modelos sin fuga por revisiones, y exige conservar los snapshots
descargados, no sobrescribirlos.

**Watermark (high-water mark).** Marca del último dato procesado, para pedir solo
lo posterior. No sirve con fuentes que **revisan sin cambiar el timestamp**, que
es el caso del INE: de ahí que aquí se use una ventana móvil de 18 meses.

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
particiones aleatorias. Rápido y sin supuesto de forma de la distribución, pero
sí con supuestos: que las anomalías son **pocas y globalmente distintas**. Degrada
con anomalías locales y con muchas variables irrelevantes.

**Kaggle / M5.** La competición de forecasting de referencia; de ahí sale la
práctica del modelo global con LightGBM.

**MASE.** Error absoluto medio escalado por el del naive (declara cuál: simple o
estacional) **medido dentro de la muestra de entrenamiento**. Independiente de la
escala y admite ceros en el numerador, a diferencia de MAPE. ⚠️ Queda
**indefinido** si la serie de entrenamiento es constante o todo ceros — el caso
justo de una divisa exótica en un aeropuerto regional.

**MinT.** Método de reconciliación jerárquica que reparte los residuos
minimizando la traza de la matriz de covarianzas.

**Modelo global.** Un único modelo entrenado sobre todas las series, con
identificadores como variables. Gana al modelo-por-serie cuando hay **muchas
series relacionadas** que comparten patrón (el régimen de M5). Con pocas series
heterogéneas o histórico corto puede perder: no es una regla universal.

**Newsvendor.** Problema clásico de decidir una cantidad bajo demanda incierta
con costes asimétricos. Su solución es un cuantil.

**Pinball loss.** Función de pérdida de la regresión cuantílica; también la
métrica para evaluarla.

**Precisión @ k.** De las k predicciones con mayor score, cuántas son correctas.
La métrica operativa cuando la capacidad de revisión es limitada.

**Quantile crossing.** Que el p80 predicho supere al p90 por entrenarlos por
separado. Se corrige ordenando.

**Ratio crítico.** `p/(p+h_ciclo)` en el newsvendor de un periodo: cuantil que
minimiza el coste simplificado cuando ambos costes están referidos al mismo ciclo.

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
