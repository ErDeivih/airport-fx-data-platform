# 10 — Asistente de normativa (RAG evaluado)

## 1. El caso de uso

Un empleado en una oficina de aeropuerto necesita saber, en el momento y con el
cliente delante: **¿esta operación exige identificar al cliente? ¿qué umbral
aplica? ¿qué documentación pido?**

La normativa está dispersa entre ley española, su reglamento, circulares del
supervisor y normativa europea. Con operativa en decenas de países, cada uno con
su transposición, el problema es real y no se resuelve con un PDF en una carpeta
compartida.

## 2. Por qué RAG y no fine-tuning

| | RAG | Fine-tuning |
|---|---|---|
| **Cita la fuente** | Puede devolver fragmento y URL; la cita se valida | No incorpora procedencia por sí solo |
| Actualización | Reingerir y reindexar el corpus | Reentrenar y reevaluar |
| Coste | Depende del corpus, modelo y tráfico | Depende de datos, entrenamiento y servicio |
| Alucinación | Sigue siendo posible: recuperación o cita pueden fallar | Sigue siendo posible |
| Auditabilidad | Mejor: deja evidencia recuperada y trazas | Los pesos no explican la fuente del conocimiento |

> 💡 **En cumplimiento normativo la trazabilidad no es una mejora, es el
> requisito.** Una respuesta que no puede citar el artículo que la respalda es
> inservible: nadie va a tomar una decisión regulatoria basándose en la palabra
> de un modelo. Esto no es una preferencia técnica, es lo que hace viable el
> producto.

## 3. El corpus

Todo público, descargable del BOE y EUR-Lex:

| Documento | Contenido |
|---|---|
| **Ley 10/2010** | Prevención del blanqueo y de la financiación del terrorismo |
| **RD 304/2014** | Reglamento de desarrollo |
| **Reglamento (UE) 2023/1113** | Transferencias de fondos y criptoactivos; sustituyó al 2015/847 el 30-12-2024 |
| **Paquete AML 2024** | Reglamento 2024/1624, Directiva 2024/1640 y Reglamento 2024/1620, etiquetados con sus fechas de aplicación/transposición |
| Normas europeas anteriores | Solo para preguntas históricas, con vigencia explícita; nunca mezcladas con el corpus “actual” |
| Circulares y guías del **SEPBLAC** | Criterios del supervisor |

**Estructura del corpus, y por qué importa.** Los textos legales vienen ya
divididos en **títulos → capítulos → artículos → apartados**. Son unidades
semánticas naturales, con identificador propio. Eso convierte el corpus en el
banco de pruebas ideal para comparar estrategias de troceado — que es el núcleo
experimental de esta fase.

> ⚠️ **La vigencia forma parte del dato.** El corpus actual fija una fecha de
> corte y conserva la versión. A 24-08-2026, el BOE muestra una actualización de
> la Ley 10/2010 publicada el 21-03-2026; su texto consolidado es informativo y
> debe enlazar también la publicación oficial. Una norma futura, derogada o en
> transposición no entra como si estuviera plenamente aplicable.

## 4. La arquitectura

```
PDFs/HTML del BOE
      │  parseo estructural (título, capítulo, artículo, apartado)
      ▼
  Chunks con metadatos ricos
      │
      ├──→ Embeddings  ──→ ChromaDB        (búsqueda semántica)
      └──→ Tokens      ──→ BM25            (búsqueda léxica)
      │
      ▼  fusión (RRF)
  Candidatos (k=20)
      │
      ▼  reranking (cross-encoder)
  Contexto final (k=5)
      │
      ▼  LLM local (Ollama) con prompt de citación obligatoria
  Respuesta + citas verificables
      │
      ▼
  EVALUACIÓN  ← el corazón de esta fase
```

**Metadatos por chunk** (no opcionales — habilitan el filtrado y la citación):

```json
{
  "norma": "Ley 10/2010",
  "titulo": "II", "capitulo": "I",
  "articulo": "7", "apartado": "1",
  "epigrafe": "Aplicación de las medidas de diligencia debida",
  "url_boe": "https://www.boe.es/buscar/act.php?id=BOE-A-2010-6737#a7",
  "vigente_desde": "2010-05-01",
  "vigente_hasta": null,
  "estado_vigencia": "vigente_en_fecha_corte",
  "fecha_corte": "2026-08-24",
  "hash_documento": "sha256:...",
  "jerarquia": "ley"
}
```

> 💡 **`jerarquia` no resuelve conflictos por sí sola.** También importan
> competencia, especialidad, fecha, vigencia y primacía del Derecho de la UE. El
> sistema usa esos metadatos para filtrar y mostrar el conflicto; no deja que el
> LLM decida qué norma prevalece.

## 5. La evaluación: lo que diferencia este proyecto

> Muchas demos de RAG enseñan unas pocas preguntas favorables sin un conjunto de
> evaluación. Este proyecto se define por medir también fallos y abstenciones.

### 5.1 El conjunto dorado

**50 preguntas** con su respuesta correcta y el artículo que la respalda.
Escritas por ti, leyendo la ley.

Es laborioso y es una parte central del valor de esta fase. Sin conjunto dorado no puedes
comparar nada y todo lo demás es opinión.

> ⚠️ **Los números de artículo del ejemplo de abajo son ilustrativos del
> FORMATO, no del contenido.** No los des por buenos ni los copies al conjunto
> dorado real: no han sido verificados contra el texto de la norma. Buscar el
> artículo correcto leyendo la ley **es** el trabajo de esta fase, y es
> precisamente lo que le da valor al conjunto dorado. Un conjunto dorado con
> citas inventadas no evalúa nada: convierte tu métrica de exactitud de citas en
> ruido.

```yaml
- id: Q001
  pregunta: "¿Qué umbral de importe obliga a identificar al cliente en una operación ocasional de cambio de divisa?"
  respuesta_esperada: "..."
  articulos: ["Ley 10/2010 art. 4.1"]
  dificultad: facil
  tipo: umbral

- id: Q017
  pregunta: "Un cliente realiza tres operaciones de 800 € en la misma semana. ¿Se consideran vinculadas?"
  respuesta_esperada: "..."
  articulos: ["Ley 10/2010 art. 4.1", "RD 304/2014 art. 5"]
  dificultad: dificil
  tipo: razonamiento_multisalto
```

**Distribución recomendada:**

| Tipo | Nº | Qué mide |
|---|---|---|
| Búsqueda de hecho (umbral, plazo) | 20 | Recuperación básica |
| Multi-salto (requiere 2+ artículos) | 15 | Recuperación compleja |
| De aplicación (caso práctico) | 10 | Razonamiento |
| **Negativas** (la respuesta no está en el corpus) | 5 | **¿Sabe decir "no lo sé"?** |

> 💡 **Las 5 preguntas negativas son las más informativas de todo el conjunto.**
> Un RAG que inventa una respuesta plausible cuando el corpus no la contiene es
> mucho peor que uno que dice «no encuentro respaldo normativo para esto». En un
> contexto legal, esa distinción es la diferencia entre útil y peligroso. Casi
> nadie las incluye.

### 5.2 Métricas

**De recuperación** (¿trae el fragmento correcto?):

| Métrica | Definición |
|---|---|
| **Hit rate @ k** | ¿Está el chunk correcto entre los k recuperados? |
| **MRR** | Posición del primer acierto (1/rango) |
| **nDCG @ k** | Calidad del orden completo |
| **Recall @ k** | En preguntas multi-salto, ¿trae *todos* los necesarios? |

**De generación** (¿la respuesta es buena?):

| Métrica | Definición | Herramienta |
|---|---|---|
| **Faithfulness** | ¿La respuesta se apoya en el contexto o se lo inventa? | RAGAS |
| **Answer relevancy** | ¿Responde a lo que se preguntó? | RAGAS |
| **Context precision** | ¿Qué proporción del contexto era relevante? | RAGAS |
| **Exactitud de la cita** | ¿El artículo citado es el correcto? | Test propio |

> 💡 **Faithfulness es la métrica más importante aquí.** Mide alucinación
> directamente. Una respuesta puede ser relevante y estar bien redactada y ser
> **falsa**.

**Operativas:**

| Métrica | Por qué |
|---|---|
| **Latencia p50 / p95** | Un empleado con un cliente delante no espera 20 s |
| **Coste por consulta** | Aunque sea local, el coste computacional es real |
| Tokens de contexto | Impacta latencia y coste |

### 5.3 Los experimentos

Cada uno con su tabla comparativa. **Esto es el entregable de la fase**, no la
demo.

| Experimento | Alternativas |
|---|---|
| **E1 · Troceado** | Tamaño fijo 512 / 1024, con y sin solape · **por artículo** · por apartado · jerárquico |
| **E2 · Recuperación** | Solo vectorial · solo BM25 · **híbrido (RRF)** |
| **E3 · Reranking** | Sin reranker · con cross-encoder |
| **E4 · Embeddings** | Multilingüe genérico · uno específico de español · uno de dominio legal |
| **E5 · Tamaño de contexto** | k = 3 / 5 / 10 chunks |

**Hipótesis a contrastar** (declararlas *antes* de medir es buena práctica
científica y queda muy bien en el informe):

> **H1.** El troceado **por artículo** ganará al de tamaño fijo, porque la ley ya
> viene dividida en unidades semánticas completas y partirla por caracteres corta
> definiciones a la mitad.

> **H2.** La búsqueda **híbrida** ganará a la puramente vectorial, porque las
> consultas legales contienen términos exactos («artículo 7», «1.000 euros»,
> «diligencia reforzada») que la búsqueda semántica difumina y BM25 clava.

> **H3.** El **reranking** mejorará más el MRR que el hit rate — reordena mejor,
> no encuentra más.

**Demostrarlo con números es el proyecto.** Si alguna hipótesis falla, mejor
todavía: un resultado inesperado bien explicado es más interesante que uno
esperado.

## 6. El stack, sin coste

| Componente | Herramienta | Nota |
|---|---|---|
| Parseo | `pypdf` + parser propio de estructura legal | El parser estructural es trabajo real |
| Troceado | `langchain-text-splitters` + splitter propio por artículo | |
| Embeddings | `sentence-transformers` (multilingüe) | Local, gratis |
| Vectorial | **ChromaDB** | Local, sin servidor |
| Léxico | `rank_bm25` | |
| Fusión | **RRF** (*reciprocal rank fusion*) | Simple y muy eficaz |
| Reranker | Cross-encoder de `sentence-transformers` | |
| Generación | **Ollama** (Llama o Qwen) | Local, coste 0 |
| Evaluación | **RAGAS** | |
| Trazas | **Phoenix** (Arize) o Langfuse | Local |

> ⚠️ **RAGAS usa un LLM como juez.** Si lo apuntas a una API de pago, evaluar 50
> preguntas × 5 configuraciones × 4 métricas cuesta dinero. **Apúntalo al modelo
> local de Ollama.** Y declara en el informe qué modelo hace de juez: un juez
> pequeño es menos fiable, y decirlo es parte del rigor.

**Equivalencia AWS** (para el README, sin desplegar): Bedrock como generador,
OpenSearch Serverless con k-NN como almacén vectorial, Bedrock Knowledge Bases
como orquestación gestionada.

## 7. El prompt

El prompt es parte del sistema y se versiona como código.

```
Eres un asistente de consulta normativa para empleados de una oficina de
cambio de divisa. Respondes ÚNICAMENTE con base en los fragmentos normativos
proporcionados.

REGLAS:
1. Cita SIEMPRE la norma y el artículo concreto: (Ley 10/2010, art. 7.1).
2. Si los fragmentos no contienen la respuesta, di exactamente:
   "No encuentro respaldo normativo para esta consulta en el corpus disponible."
   NUNCA completes con conocimiento general.
3. Si hay conflicto, distinta fecha de vigencia o dudas sobre qué norma aplica,
   expón los fragmentos y di que requiere revisión jurídica. No resuelvas el
   conflicto solo por una etiqueta de jerarquía.
4. No des asesoramiento jurídico: expón lo que dice la norma.
5. Sé breve. El empleado tiene un cliente delante.

FRAGMENTOS:
{contexto}

CONSULTA: {pregunta}
```

> 💡 **La regla 2 es la que se evalúa con las preguntas negativas.** Y es la que
> más cuesta hacer cumplir: los modelos tienden a ser serviciales y a rellenar
> huecos. Medir la tasa de abstención correcta es una métrica que casi nadie
> reporta.

## 8. Combinación con la Fase 6

Las dos fases de IA se complementan y juntas forman **un sistema de apoyo al
cumplimiento**, que es una historia mucho mejor que dos demos sueltas:

```
Transacción → detector AML → alerta con tipología
                                   │
                                   ▼
                       consulta automática al RAG:
                  "¿qué obligaciones genera esta tipología?"
                                   │
                                   ▼
              Ficha de alerta: qué pasó + por qué + qué dice la norma
```

> 🎯 **Entrevista**
> «El detector prioriza la cola de revisión y el asistente normativo enriquece
> cada alerta con la obligación legal aplicable y su cita. El analista recibe una
> ficha con el patrón detectado, la explicación y el artículo, en vez de una fila
> en un CSV.»

## 9. Criterios de "hecho"

- [ ] Corpus parseado con estructura legal (artículo/apartado) preservada
- [ ] Conjunto dorado de 50 preguntas, **incluidas 5 negativas**
- [ ] Los 5 experimentos ejecutados, con tabla comparativa cada uno
- [ ] Hipótesis declaradas **antes** de medir, y contrastadas después
- [ ] Métricas de recuperación **y** de generación **y** operativas
- [ ] Tasa de abstención correcta medida
- [ ] Exactitud de las citas verificada (no basta con que suene bien)
- [ ] Trazas instrumentadas (Phoenix/Langfuse)
- [ ] Configuración ganadora justificada con datos, no con intuición
- [ ] Coste y latencia reportados

---

Siguiente: [`11-roadmap.md`](11-roadmap.md)
