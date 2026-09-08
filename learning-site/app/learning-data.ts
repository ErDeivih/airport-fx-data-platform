export type ModuleStatus = 'completed' | 'active' | 'planned';

export type LearningModule = {
  id: string;
  eyebrow: string;
  title: string;
  summary: string;
  status: ModuleStatus;
  duration: string;
  objective: string;
  concepts: { term: string; explanation: string }[];
  steps: { title: string; detail: string; evidence: string }[];
  tools: { name: string; job: string; why: string; alternative: string }[];
  pitfalls: { symptom: string; hiddenCause: string; defense: string }[];
  code?: {
    path: string;
    language: string;
    lines: { code: string; note?: string }[];
  };
  checkpoint: {
    question: string;
    options: string[];
    answer: number;
    explanation: string;
  };
};

export const layers = [
  {
    id: 'sources',
    name: 'FUENTES',
    detail: 'API · JSON · XLSX',
    preserves: 'Lo que el organismo realmente publica.',
    changes: 'Nada: primero se entiende grano, unidad, revisión y licencia.',
    forbidden: 'Asumir que HTTP 200 significa dato correcto o completo.',
    example: 'Frankfurter, INE, AENA, Eurostat',
  },
  {
    id: 'raw',
    name: 'RAW',
    detail: 'bytes + URL + hash',
    preserves: 'La respuesta exacta y la prueba de cuándo llegó.',
    changes: 'Solo añade metadatos externos; el payload no se limpia.',
    forbidden: 'Sobrescribir, corregir nombres o convertir nulos en ceros.',
    example: 'data/raw/frankfurter/.../sha256.json',
  },
  {
    id: 'bronze',
    name: 'BRONZE',
    detail: 'tabular + tipado + fiel',
    preserves: 'Significado y granularidad de una única fuente.',
    changes: 'Aplana JSON, declara tipos y separa fecha pedida/efectiva.',
    forbidden: 'Cruzar fuentes, imputar o aplicar reglas de negocio.',
    example: 'Una fila por proveedor, divisa y fecha efectiva',
  },
  {
    id: 'silver',
    name: 'SILVER',
    detail: 'limpio + canónico',
    preserves: 'El hecho observado y su linaje hasta raw.',
    changes: 'Deduplica, normaliza códigos y elige el vintage correcto.',
    forbidden: 'Ocultar filas rechazadas o hacer JOIN sin validar el grano.',
    example: 'ISO2, IATA, claves naturales y SCD2',
  },
  {
    id: 'gold',
    name: 'GOLD',
    detail: 'negocio + métricas',
    preserves: 'Trazabilidad y separación real/estimado/sintético.',
    changes: 'Cruza fuentes y calcula hechos, dimensiones y KPI.',
    forbidden: 'Publicar una estimación como observación o sumar divisas.',
    example: 'Fill rate, inventario, coste y dashboard',
  },
];

export const modules: LearningModule[] = [
  {
    id: '00',
    eyebrow: 'ANTES DEL CÓDIGO',
    title: 'Pensar como Data Engineer',
    summary:
      'Contrato, grano, linaje e idempotencia antes de escribir una petición.',
    status: 'completed',
    duration: '45–60 min',
    objective:
      'Poder explicar qué significa un dato, cómo demostrar su origen y qué puede salir mal sin lanzar una excepción.',
    concepts: [
      {
        term: 'Grano',
        explanation:
          'Qué representa exactamente una fila. Toda clave, test y JOIN depende de esta frase.',
      },
      {
        term: 'Contrato',
        explanation:
          'Forma y significado que aceptamos: columnas, tipos, unidades, cobertura e invariantes.',
      },
      {
        term: 'Linaje',
        explanation:
          'Cadena que permite volver desde un KPI hasta el payload, URL, hash y código que lo produjo.',
      },
      {
        term: 'Idempotencia',
        explanation:
          'Ejecutar dos veces produce el mismo estado lógico, no dos copias del dato.',
      },
    ],
    steps: [
      {
        title: 'Define el fenómeno',
        detail:
          '“Tipo EUR/GBP de ECB observado en una fecha” es mejor que “cotización del día”.',
        evidence: 'docs/04-fuentes-de-datos.md',
      },
      {
        title: 'Escribe el fallo silencioso',
        detail:
          'Divisa omitida, proveedor mezclado, fecha anterior o tasa con otra metodología.',
        evidence: 'docs/21-prearranque-operativo.md',
      },
      {
        title: 'Convierte la decisión en puerta',
        detail:
          'Configuración cerrada, excepción específica y test que falla antes de publicar.',
        evidence: 'tests/unit/test_fx_policy.py',
      },
    ],
    tools: [
      {
        name: 'YAML',
        job: 'Política versionable',
        why: 'Se revisa como código y evita números mágicos.',
        alternative:
          'Variables de entorno: solo para secretos o diferencias de despliegue.',
      },
      {
        name: 'pytest',
        job: 'Evidencia ejecutable',
        why: 'Impide que un caso ya aprendido reaparezca.',
        alternative:
          'Comprobación manual: útil para explorar, débil para regresión.',
      },
    ],
    pitfalls: [
      {
        symptom: 'La API responde 200 y faltan monedas.',
        hiddenCause: 'El proveedor no cubre una quote y la omite.',
        defense: 'Comparar conjunto pedido frente a recibido.',
      },
      {
        symptom: 'El dashboard parece razonable pero está invertido.',
        hiddenCause:
          'Se confundió turismo entrante con demanda de venta de divisa.',
        defense: 'Escribir dirección del inventario antes del modelo.',
      },
    ],
    code: {
      path: 'src/fx/ingest/fx_policy.py',
      language: 'python',
      lines: [
        {
          code: 'faltan = sorted(set(pedidas) - recibidas)',
          note: 'Diferencia de conjuntos: detecta omisiones silenciosas.',
        },
        {
          code: 'sobran = sorted(recibidas - set(pedidas))',
          note: 'También rechazamos datos no solicitados.',
        },
        {
          code: 'if faltan or sobran:',
          note: 'Un HTTP 200 no basta; el contenido tiene contrato.',
        },
        {
          code: '    raise EsquemaInvalidoError(...)',
          note: 'Fallar cerrado evita publicar algo ambiguo.',
        },
      ],
    },
    checkpoint: {
      question:
        '¿Por qué no debemos corregir un nombre de aeropuerto directamente en raw?',
      options: [
        'Porque raw debe conservar la evidencia exacta',
        'Porque Parquet no admite texto',
        'Porque dbt no puede leer JSON',
      ],
      answer: 0,
      explanation:
        'La corrección pertenece a silver mediante un mapa versionado. Raw permite reproducir y auditar el origen.',
    },
  },
  {
    id: '01',
    eyebrow: 'OP-01 · SIGUIENTE',
    title: 'Extraer sin confiar ciegamente',
    summary:
      'HTTP, timeouts, retries, fechas efectivas y atribución de proveedor.',
    status: 'active',
    duration: '2–3 sesiones',
    objective:
      'Construir un cliente que guarde evidencia antes de transformar y distinga errores transitorios de errores semánticos.',
    concepts: [
      {
        term: 'Timeout',
        explanation:
          'Límite por fase de red; sin él un proceso puede quedar colgado indefinidamente.',
      },
      {
        term: 'Backoff',
        explanation:
          'Espera creciente entre reintentos para no agravar una caída o rate limit.',
      },
      {
        term: 'Fecha efectiva',
        explanation:
          'Día real de la observación; puede ser anterior a la fecha solicitada.',
      },
      {
        term: 'Fail closed',
        explanation:
          'Si no podemos demostrar procedencia o significado, no publicamos.',
      },
    ],
    steps: [
      {
        title: 'Preflight',
        detail:
          'Contrasta política, snapshot, entorno y metadatos remotos sin descargar tasas.',
        evidence: 'scripts/preflight.py',
      },
      {
        title: 'Guardar raw',
        detail: 'Persistir bytes, URL, SHA-256 y run_id antes del parseo.',
        evidence: 'Pendiente del siguiente incremento',
      },
      {
        title: 'Normalizar y validar',
        detail: 'Decimal, proveedor único, rate_type, cobertura y rango.',
        evidence: 'frankfurter_normalize.py + fx_policy.py',
      },
      {
        title: 'Publicar siete días',
        detail: 'Solo después: Parquet atómico, relectura y reejecución.',
        evidence: 'Puerta definida; aún no ejecutada',
      },
    ],
    tools: [
      {
        name: 'httpx',
        job: 'Cliente HTTP',
        why: 'Timeouts granulares, pooling y API clara.',
        alternative:
          'requests: válido, menos cómodo para async y timeouts por fase.',
      },
      {
        name: 'tenacity',
        job: 'Retries acotados',
        why: 'Expresa backoff, jitter y condiciones sin bucles caseros.',
        alternative:
          'Bucle manual: menos dependencia, más fácil de implementar mal.',
      },
      {
        name: 'Decimal',
        job: 'Representar tasas',
        why: 'Evita ruido binario de float en valores monetarios.',
        alternative:
          'float: rápido, pero introduce representaciones no exactas.',
      },
    ],
    pitfalls: [
      {
        symptom: 'El backfill crea una partición de 2018 al pedir desde 2019.',
        hiddenCause: 'La API devuelve una observación de contexto anterior.',
        defense:
          'Conservar en raw y recortar una sola fecha previa antes de bronze.',
      },
      {
        symptom: 'Reintentar nunca soluciona el error.',
        hiddenCause: 'Se está reintentando un 422 o un esquema incompatible.',
        defense: 'Retry solo para conexión, timeout, 429 y 5xx seleccionados.',
      },
      {
        symptom:
          'MAD parece cubierto por ECB pero desaparece en años recientes.',
        hiddenCause: 'El catálogo expresa cobertura histórica, no continuidad.',
        defense: 'Perfilar la serie real por proveedor y rango.',
      },
    ],
    code: {
      path: 'src/fx/ingest/frankfurter_normalize.py',
      language: 'python',
      lines: [
        {
          code: 'if efectiva < desde:',
          note: 'Detectamos la fila previa que devuelve el proveedor.',
        },
        {
          code: '    fechas_previas.add(efectiva)',
          note: 'Registramos qué fecha quedaría fuera.',
        },
        {
          code: '    continue',
          note: 'Raw la conserva; bronze no la materializa.',
        },
        {
          code: 'if len(fechas_previas) > 1:',
          note: 'Más de una fecha indica cambio de contrato.',
        },
        {
          code: '    raise EsquemaInvalidoError(...)',
          note: 'No adivinamos cómo interpretar una forma nueva.',
        },
      ],
    },
    checkpoint: {
      question: '¿Cuál de estos fallos se debe reintentar automáticamente?',
      options: [
        'Un 422 por parámetro inválido',
        'Un cambio de rate_type',
        'Un timeout de conexión',
      ],
      answer: 2,
      explanation:
        'El timeout puede ser transitorio. Los otros dos necesitan corregir o revisar el contrato; repetirlos solo genera carga.',
    },
  },
  {
    id: '02',
    eyebrow: 'CAPAS DE DATOS',
    title: 'Raw, Bronze y Parquet',
    summary: 'De bytes inmutables a una tabla columnar fuente-fiel.',
    status: 'planned',
    duration: '2 sesiones',
    objective:
      'Entender qué transformación pertenece a cada capa y cómo publicar una partición sin dejar estados parciales.',
    concepts: [
      {
        term: 'Parquet',
        explanation:
          'Formato columnar tipado: comprime bien y lee solo columnas/bloques necesarios.',
      },
      {
        term: 'Partición Hive',
        explanation:
          'La ruta codifica filtros como provider=ECB/fecha=2026-09-08.',
      },
      {
        term: 'Atomicidad',
        explanation:
          'El destino aparece completo o permanece el anterior; nunca una mitad visible.',
      },
      {
        term: 'Schema evolution',
        explanation:
          'Cambiar columnas o tipos es una migración de contrato, no un detalle del parser.',
      },
    ],
    steps: [
      {
        title: 'Raw por contenido',
        detail:
          'SHA-256 deduplica evidencia idéntica sin perder cuándo se pidió.',
        evidence: 'Contrato en docs/21',
      },
      {
        title: 'Bronze con Decimal',
        detail: 'Una fila por observación efectiva y metadatos de linaje.',
        evidence: 'Contrato en docs/05',
      },
      {
        title: 'Publicación atómica',
        detail: 'Temporal en el mismo volumen, fsync, replace y relectura.',
        evidence: 'src/fx/io.py',
      },
    ],
    tools: [
      {
        name: 'Polars',
        job: 'DataFrames tipados',
        why: 'Motor Arrow, expresiones y escritura Parquet eficiente.',
        alternative:
          'pandas: excelente ecosistema, menos estricto/columnar para este aprendizaje.',
      },
      {
        name: 'Pandera',
        job: 'Esquema en límites',
        why: 'Hace ejecutables tipos, nulabilidad y checks de columnas.',
        alternative:
          'Solo asserts: útiles, pero dispersos y menos declarativos.',
      },
      {
        name: 'PyArrow',
        job: 'Tipos Parquet',
        why: 'Permite decimal128 y metadatos físicos precisos.',
        alternative: 'CSV: legible, sin tipos ni pushdown columnar.',
      },
    ],
    pitfalls: [
      {
        symptom: 'Power BI lee un fichero parcial.',
        hiddenCause: 'Se escribió directamente sobre el destino.',
        defense: 'Temporal + fsync + replace atómico.',
      },
      {
        symptom: 'Una tasa termina como texto.',
        hiddenCause:
          'Se preservó Decimal en Python pero no en el esquema Arrow.',
        defense: 'Declarar decimal nativo y comprobar el schema tras releer.',
      },
    ],
    checkpoint: {
      question: '¿Dónde normalizamos un código de aeropuerto literal a IATA?',
      options: ['Raw', 'Bronze', 'Silver'],
      answer: 2,
      explanation:
        'Silver aplica mapas canónicos. Bronze conserva la forma fuente-fiel y el literal original.',
    },
  },
  {
    id: '03',
    eyebrow: 'TRANSFORMACIÓN',
    title: 'dbt: de Silver a Gold',
    summary: 'SQL modular, tests, documentación y linaje sobre DuckDB.',
    status: 'planned',
    duration: '3–4 sesiones',
    objective:
      'Construir modelos por grano, probar relaciones y separar limpieza de reglas de negocio.',
    concepts: [
      {
        term: 'ELT',
        explanation:
          'Carga primero y transforma dentro del motor analítico; preserva el origen y facilita recalcular.',
      },
      {
        term: 'Modelo incremental',
        explanation:
          'Procesa solo lo nuevo/cambiado; necesita estrategia explícita para late data y reejecución.',
      },
      {
        term: 'SCD2',
        explanation:
          'Conserva historia de cambios dimensionales mediante intervalos de vigencia.',
      },
      {
        term: 'Esquema estrella',
        explanation:
          'Hechos en un grano estable conectados a dimensiones descriptivas.',
      },
    ],
    steps: [
      {
        title: 'Sources y staging',
        detail: 'Declarar bronze, freshness y renombrado fuente-fiel.',
        evidence: 'Futuro transform/models/staging',
      },
      {
        title: 'Silver',
        detail: 'Códigos canónicos, deduplicación as-of y rechazo trazable.',
        evidence: 'Futuro stg_*',
      },
      {
        title: 'Gold',
        detail: 'Hechos y dimensiones con métricas de negocio.',
        evidence: 'Futuro fct_* y dim_*',
      },
    ],
    tools: [
      {
        name: 'dbt',
        job: 'Transformación analítica',
        why: 'ref, tests, docs y DAG convierten SQL en producto mantenible.',
        alternative:
          'SQL suelto: rápido al principio, difícil de ordenar y probar.',
      },
      {
        name: 'DuckDB',
        job: 'Motor OLAP local',
        why: 'Consulta Parquet directamente y enseña planes columnarios sin servidor.',
        alternative:
          'Postgres: útil para OLTP, menos directo para un lakehouse local.',
      },
    ],
    pitfalls: [
      {
        symptom: 'Un JOIN duplica importes sin error.',
        hiddenCause: 'La tabla derecha no era única en la clave usada.',
        defense:
          'Declarar grano y test unique antes del JOIN; reconciliar después.',
      },
      {
        symptom: 'El backtest ve una revisión futura.',
        hiddenCause:
          'Silver eligió “último actual” en vez del vintage disponible as-of.',
        defense: 'Snapshot_date y join point-in-time.',
      },
    ],
    checkpoint: {
      question:
        '¿Qué prueba evita que una FK apunte a una dimensión inexistente?',
      options: ['not_null', 'relationships', 'accepted_values'],
      answer: 1,
      explanation:
        'relationships detecta huérfanos; not_null solo comprueba que haya algún valor.',
    },
  },
  {
    id: '04',
    eyebrow: 'ORQUESTACIÓN',
    title: 'Dagster: operar el pipeline',
    summary: 'Assets, particiones, schedules, sensores y observabilidad.',
    status: 'planned',
    duration: '2–3 sesiones',
    objective:
      'Pasar de scripts que funcionan a un sistema reejecutable, observable y recuperable.',
    concepts: [
      {
        term: 'Asset',
        explanation:
          'Dato materializado como producto, con dependencias y metadatos; no solo una tarea.',
      },
      {
        term: 'Partición',
        explanation: 'Unidad independiente de cálculo, reejecución y fallo.',
      },
      {
        term: 'Schedule',
        explanation:
          'Dispara por tiempo; solo se activa después de observar manualmente la publicación.',
      },
      {
        term: 'Sensor',
        explanation:
          'Reacciona a un evento o cambio comprobable, como un nuevo fichero.',
      },
    ],
    steps: [
      {
        title: 'Asset de siete días',
        detail: 'Materializar un bloque controlado con metadatos.',
        evidence: 'Futuro definitions.py',
      },
      {
        title: 'Backfill reanudable',
        detail: 'Usar manifiestos y particiones; no repetir desde cero.',
        evidence: 'config/pipeline.yml',
      },
      {
        title: 'Schedule observado',
        detail:
          'Activar tras conocer ventana real y procedimiento de incidencia.',
        evidence: 'Puerta de docs/21',
      },
    ],
    tools: [
      {
        name: 'Dagster',
        job: 'Orquestación',
        why: 'Modela assets, particiones y linaje con interfaz operativa.',
        alternative:
          'cron: dispara comandos, pero no entiende datos, dependencias o backfills.',
      },
    ],
    pitfalls: [
      {
        symptom: '2.500 peticiones simultáneas bloquean la API.',
        hiddenCause:
          'Se confundieron particiones lógicas con concurrencia de red.',
        defense: 'Endpoint de rango, bloques y max_concurrent=1.',
      },
      {
        symptom: 'El schedule publica datos antiguos cada mañana.',
        hiddenCause: 'Corre antes de la publicación del proveedor.',
        defense: 'Perfilar hora efectiva antes de activar.',
      },
    ],
    checkpoint: {
      question: '¿Por qué no activamos ya el schedule diario?',
      options: [
        'Dagster no funciona en Windows',
        'Primero debemos observar publicación y recuperación',
        'Porque Parquet no admite schedules',
      ],
      answer: 1,
      explanation:
        'Automatizar un flujo no observado convierte un fallo puntual en un fallo recurrente.',
    },
  },
  {
    id: '05',
    eyebrow: 'ALGORITMOS',
    title: 'IPF y simulación defendible',
    summary: 'Reconstruir agregados sin fingir que observamos el interior.',
    status: 'planned',
    duration: '4–5 sesiones',
    objective:
      'Entender restricciones, convergencia, ceros estructurales y diferencia entre reconciliar y validar.',
    concepts: [
      {
        term: 'IPF',
        explanation:
          'Escala filas y columnas alternadamente para ajustar una matriz semilla a marginales conocidos.',
      },
      {
        term: 'Cero estructural',
        explanation:
          'Una celda imposible que nunca debe recibir masa; no es lo mismo que dato ausente.',
      },
      {
        term: 'Sensibilidad',
        explanation:
          'Muestra cuánto cambia el resultado al variar supuestos no observables.',
      },
      {
        term: 'Monte Carlo',
        explanation:
          'Genera muchos escenarios aleatorios reproducibles para estimar distribución, no una verdad única.',
      },
    ],
    steps: [
      {
        title: 'Perfilar marginales',
        detail: 'Unidades, totales, grupos y revisiones.',
        evidence: 'FRONTUR + EGATUR',
      },
      {
        title: 'Ajustar y reconciliar',
        detail: 'Error relativo por marginal; nunca reescalar sin registrarlo.',
        evidence: 'scripts/validar_diseno.py',
      },
      {
        title: 'Validar fuera del generador',
        detail: 'Señal retenida, sensibilidad y techo teórico.',
        evidence: 'docs/06-simulador.md',
      },
    ],
    tools: [
      {
        name: 'NumPy',
        job: 'Álgebra y simulación',
        why: 'Vectores, matrices y generadores reproducibles.',
        alternative:
          'Bucles Python: educativos al inicio, lentos y más verbosos.',
      },
      {
        name: 'IPF',
        job: 'Reconciliar marginales',
        why: 'Mantiene la estructura relativa de una semilla bajo restricciones.',
        alternative:
          'Reparto proporcional simple: no satisface dos marginales simultáneamente.',
      },
    ],
    pitfalls: [
      {
        symptom: 'El test de totales siempre pasa.',
        hiddenCause: 'La conservación está impuesta por construcción.',
        defense:
          'No llamarlo validación externa; añadir una señal no usada al generar.',
      },
      {
        symptom: 'Una celda ausente queda siempre a cero.',
        hiddenCause: 'IPF no crea masa donde la semilla tiene cero.',
        defense:
          'Distinguir cero estructural de secreto/ausencia y justificar smoothing.',
      },
    ],
    checkpoint: {
      question:
        'Si IPF reproduce exactamente los marginales usados para construirlo, ¿qué demuestra?',
      options: [
        'Que el interior es verdadero',
        'Que el ajuste matemático funciona',
        'Que el forecast será preciso',
      ],
      answer: 1,
      explanation:
        'Reconciliación no es validación del interior estimado. La conjunta puede seguir siendo incierta.',
    },
  },
  {
    id: '06',
    eyebrow: 'DATA SCIENCE + OR',
    title: 'Forecast y decisión de inventario',
    summary: 'Backtesting temporal, cuantiles, servicio y coste.',
    status: 'planned',
    duration: '5–7 sesiones',
    objective:
      'Evaluar predicciones sin fuga temporal y convertir incertidumbre en una política de inventario bidireccional.',
    concepts: [
      {
        term: 'Forecast cuantílico',
        explanation:
          'Predice umbrales de una distribución; p90 no es lo mismo que fill rate 90%.',
      },
      {
        term: 'Backtesting',
        explanation:
          'Simula decisiones pasadas usando únicamente información disponible entonces.',
      },
      {
        term: 'Newsvendor',
        explanation:
          'Baseline de un periodo; el sistema final necesita inventario periódico y entradas orgánicas.',
      },
      {
        term: 'MASE',
        explanation:
          'Error escalado frente a naive; no está definido si el denominador naive es cero.',
      },
    ],
    steps: [
      {
        title: 'Baseline primero',
        detail: 'Naive estacional y cuantil empírico rodante antes de ML.',
        evidence: 'docs/08-forecasting.md',
      },
      {
        title: 'Ventanas temporales',
        detail:
          'Entrenar, validar y probar sin mirar el futuro ni revisiones posteriores.',
        evidence: 'Orígenes rodantes',
      },
      {
        title: 'Decisión iso-servicio',
        detail: 'Comparar capital y coste a igual nivel de servicio.',
        evidence: 'Frontera de eficiencia',
      },
    ],
    tools: [
      {
        name: 'LightGBM',
        job: 'Modelo tabular',
        why: 'Captura no linealidades y cuantiles con pocos datos.',
        alternative:
          'Red neuronal: más coste y menos justificable para ~1.000 series cortas.',
      },
      {
        name: 'Optuna',
        job: 'Búsqueda de hiperparámetros',
        why: 'Explora de forma reproducible sin grid explosivo.',
        alternative:
          'Ajuste manual: válido para baseline, sesgado para comparar modelos.',
      },
    ],
    pitfalls: [
      {
        symptom: 'Métrica excelente, política cara.',
        hiddenCause: 'Se optimizó RMSE en vez del coste de decisión.',
        defense:
          'Evaluar coste, fill rate, ruptura y efectivo a igual servicio.',
      },
      {
        symptom: 'El modelo aprende las rupturas del stock anterior.',
        hiddenCause: 'Entrena sobre ventas atendidas, demanda censurada.',
        defense: 'Objetivo = demanda solicitada antes de aplicar inventario.',
      },
    ],
    checkpoint: {
      question: '¿Por qué un p90 no garantiza fill rate del 90%?',
      options: [
        'Porque son magnitudes diferentes',
        'Porque p90 usa float',
        'Porque solo funciona con redes neuronales',
      ],
      answer: 0,
      explanation:
        'Cobertura de cuantil, probabilidad sin ruptura y proporción de demanda atendida son métricas distintas.',
    },
  },
  {
    id: '07',
    eyebrow: 'ANALYTICS ENGINEERING',
    title: 'Power BI y modelo semántico',
    summary:
      'Medidas, contexto de filtro y visualizaciones que permiten decidir.',
    status: 'planned',
    duration: '3–4 sesiones',
    objective:
      'Construir una capa semántica que no duplique lógica ni permita comparaciones económicamente inválidas.',
    concepts: [
      {
        term: 'Medida DAX',
        explanation:
          'Cálculo evaluado según el contexto de filtros; no es una columna precalculada.',
      },
      {
        term: 'Semi-aditividad',
        explanation:
          'Un saldo se suma entre entidades, pero no a través del tiempo.',
      },
      {
        term: 'Contexto de filtro',
        explanation:
          'Conjunto de filas visible para una medida tras segmentadores y relaciones.',
      },
      {
        term: 'Modelo semántico',
        explanation:
          'Definiciones compartidas de métricas, relaciones, formatos y jerarquías.',
      },
    ],
    steps: [
      {
        title: 'Estrella antes del gráfico',
        detail: 'Relaciones uno-a-muchos y dirección de filtro controlada.',
        evidence: 'docs/07-powerbi.md',
      },
      {
        title: 'Medidas de negocio',
        detail: 'Fill rate, coste, stock y calidad con definición visible.',
        evidence: 'Futuro PBIP',
      },
      {
        title: 'Página de calidad',
        detail: 'Dato real/estimado/sintético y alertas navegables.',
        evidence: 'fct_calidad_datos',
      },
    ],
    tools: [
      {
        name: 'Power BI',
        job: 'BI y capa semántica',
        why: 'DAX, relaciones y distribución empresarial.',
        alternative:
          'Streamlit: flexible en Python, menos representativo del trabajo BI corporativo.',
      },
      {
        name: 'DuckDB',
        job: 'Diagnóstico de gold',
        why: 'Permite comprobar fuera de DAX si el número ya nace mal.',
        alternative:
          'Depurar solo en el visual: confunde dato, modelo y filtro.',
      },
    ],
    pitfalls: [
      {
        symptom: 'El saldo anual es gigantesco.',
        hiddenCause: 'Se sumaron snapshots diarios.',
        defense: 'Usar último saldo del periodo, no SUM en tiempo.',
      },
      {
        symptom: 'MAD parece tener mejor margen que GBP.',
        hiddenCause: 'Se comparan familias de referencia distintas.',
        defense: 'Bloquear o segmentar ranking por reference_family.',
      },
    ],
    checkpoint: {
      question: '¿Cómo agregamos un saldo diario a nivel mensual?',
      options: [
        'SUM de todos los días',
        'Último saldo válido del mes',
        'Promedio de todas las divisas',
      ],
      answer: 1,
      explanation:
        'El saldo es semi-aditivo: el cierre de mes representa el estado, sumar estados diarios no tiene sentido.',
    },
  },
  {
    id: '08',
    eyebrow: 'IA APLICADA',
    title: 'AML, RAG y arneses de agentes',
    summary: 'IA con evaluación, límites y supervisión humana.',
    status: 'planned',
    duration: 'Extensión',
    objective:
      'Usar IA donde aporta señal o acceso, sin convertirla en autoridad sobre dinero, cumplimiento o datos.',
    concepts: [
      {
        term: 'RAG',
        explanation:
          'Recupera evidencia antes de generar; se evalúan recuperación, respuesta y citas por separado.',
      },
      {
        term: 'Embeddings',
        explanation:
          'Vectores de similitud semántica; aproximan relevancia, no veracidad.',
      },
      {
        term: 'Anomalía',
        explanation:
          'Rareza estadística, no prueba de fraude. Requiere revisión y coste de falsos positivos.',
      },
      {
        term: 'Harness',
        explanation:
          'Entorno que limita herramientas, presupuesto, permisos, pruebas y trazabilidad de un agente.',
      },
    ],
    steps: [
      {
        title: 'Baseline no-IA',
        detail: 'Reglas AML y búsqueda lexical antes del modelo complejo.',
        evidence: 'docs/09 y docs/10',
      },
      {
        title: 'Evaluación etiquetada',
        detail: 'Dataset externo, conjunto retenido y errores por categoría.',
        evidence: 'Extensión posterior',
      },
      {
        title: 'Control humano',
        detail: 'El modelo propone; una persona decide acciones sensibles.',
        evidence: 'AGENTS.md + docs/19',
      },
    ],
    tools: [
      {
        name: 'scikit-learn',
        job: 'Baselines ML',
        why: 'Modelos clásicos explicables y pipelines reproducibles.',
        alternative:
          'LLM: no es el instrumento adecuado para anomalía tabular.',
      },
      {
        name: 'pgvector/Qdrant',
        job: 'Índice vectorial',
        why: 'Recuperación semántica del corpus normativo.',
        alternative:
          'BM25: excelente baseline lexical y parte de una búsqueda híbrida.',
      },
      {
        name: 'LLM local/API',
        job: 'Síntesis con citas',
        why: 'Convierte fragmentos recuperados en una respuesta utilizable.',
        alternative: 'Plantillas: más seguras para preguntas cerradas.',
      },
    ],
    pitfalls: [
      {
        symptom: 'El RAG cita un artículo real que no responde.',
        hiddenCause: 'Se midió si había cita, no si respaldaba la afirmación.',
        defense: 'Evaluar entailment de cada afirmación contra su fragmento.',
      },
      {
        symptom: 'El detector marca turistas como delincuentes.',
        hiddenCause: 'Anomalía se presentó como culpabilidad.',
        defense:
          'Lenguaje de riesgo, explicaciones y revisión humana obligatoria.',
      },
    ],
    checkpoint: {
      question: '¿Qué demuestra una puntuación alta de anomalía?',
      options: [
        'Que existe fraude',
        'Que el patrón es raro según el modelo',
        'Que debe bloquearse la transacción',
      ],
      answer: 1,
      explanation:
        'Es una señal para priorizar revisión; no una decisión jurídica ni prueba causal.',
    },
  },
];

export const glossary = [
  [
    'ETL',
    'Extraer → transformar → cargar. Útil cuando hay que limpiar antes del destino.',
  ],
  [
    'ELT',
    'Extraer → cargar → transformar. Preserva raw y aprovecha el motor analítico.',
  ],
  [
    'OLTP',
    'Sistema de transacciones: muchas escrituras pequeñas y consistentes.',
  ],
  ['OLAP', 'Sistema analítico: escaneos, agregaciones y lectura columnar.'],
  [
    'Pushdown',
    'Mover filtros/proyecciones al lector para no escanear datos innecesarios.',
  ],
  ['Data drift', 'Cambio en la distribución; no siempre implica schema drift.'],
  [
    'Late data',
    'Dato que llega después de procesar su periodo y exige una estrategia de revisión.',
  ],
  [
    'Leakage',
    'Información futura o del objetivo que se filtra al entrenamiento.',
  ],
];
