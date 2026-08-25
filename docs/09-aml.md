# 09 — Detección de operaciones sospechosas (AML)

## 1. El contexto real

Una operadora de cambio de divisa es **sujeto obligado** bajo la Ley 10/2010 de
prevención del blanqueo de capitales. Debe monitorizar operaciones, aplicar
diligencia debida y comunicar operativa sospechosa al **SEPBLAC**.

**Y aquí está el punto que casi todos los proyectos de portfolio no entienden:**

> El problema no es *detectar*. El problema es la **tasa de falsos positivos**.

Un sistema que genera 5.000 alertas al día colapsa a un equipo de cumplimiento de
seis personas, que acabará ignorándolas — y entonces el sistema es peor que no
tenerlo, porque además genera una falsa sensación de control. Un sistema que
genera pocas incumple la obligación legal.

**La métrica real del negocio es:** *de las N alertas que mi equipo puede revisar
hoy, ¿cuántas merecen la pena?*

> 🎯 **Entrevista**
> «Lo enfoqué como un problema de priorización con capacidad limitada, no de
> clasificación. La métrica que optimizo es precisión @ k, donde k es la
> capacidad diaria de revisión del equipo. Un modelo con AUC 0,95 puede ser
> inútil si sus 100 primeras alertas son todas falsas.»

## 2. Arquitectura en tres niveles

Se apilan, no se sustituyen. Cada nivel captura lo que el anterior no ve.

```
Transacciones
     │
     ├─→ NIVEL 1: Reglas deterministas      → alertas tipificadas
     ├─→ NIVEL 2: Anomalía no supervisada   → alertas por comportamiento
     └─→ NIVEL 3: Análisis de grafo          → alertas por estructura de red
                     │
                     ▼
          Score compuesto + priorización
                     │
                     ▼
          Explicación (SHAP + regla disparada)
                     │
                     ▼
          Cola de revisión ordenada
```

### Nivel 1 — Reglas deterministas

Aburrido, imprescindible, y **es lo que hay en producción en la industria real**.
Un candidato que llega directo a los modelos y salta las reglas demuestra que no
conoce el dominio.

| Regla | Lógica | Tipología |
|---|---|---|
| `R01_STRUCTURING` | Mismo cliente, ≥3 operaciones en 7 días, cada una entre el 80 % y el 99 % del umbral de reporte, suma > umbral | Fraccionamiento |
| `R02_VELOCITY` | ≥5 operaciones en 24 h | Rapidez inusual |
| `R03_DIVISA_ATIPICA` | Divisa con < 0,1 % de cuota histórica en esa oficina | Incoherencia |
| `R04_HORARIO` | Operación fuera del percentil 1–99 del perfil horario de la oficina | Anomalía operativa |
| `R05_IMPORTE_UMBRAL` | Importe en la franja del 95–99,9 % del umbral | Just-under |
| `R06_MULTIOFICINA` | Mismo cliente en ≥3 oficinas distintas en 48 h | Dispersión geográfica |
| `R07_PAIS_RIESGO` | Cliente de jurisdicción de alto riesgo GAFI + importe elevado | Riesgo geográfico |
| `R08_ROUND_TRIP` | Compra y venta de la misma divisa por el mismo cliente en poco tiempo | Sin lógica económica |

> ⚠️ **Estas son heurísticas de simulación, no umbrales legales verificados ni
> una política lista para producción.** Los valores se calibran en el dataset de
> aprendizaje y se etiquetan como sintéticos. Antes de citar una obligación o
> importe se consulta la versión vigente de la norma; el modelo solo prioriza
> revisión humana y nunca determina que exista delito.

> 💡 **Cada regla debe ser configurable** (`config/reglas_aml.yml`), no estar
> escrita a fuego. En la vida real los umbrales se ajustan constantemente según
> la carga del equipo y los criterios del supervisor. Un motor de reglas
> parametrizado es lo que se espera de un sistema profesional.

### Nivel 2 — Anomalía no supervisada

Captura lo que las reglas no anticiparon.

**Variables, agregadas por cliente y ventana temporal:**

| Grupo | Variables |
|---|---|
| Volumen | Importe total, medio, máximo; nº de operaciones |
| Dispersión | Desviación típica y CV de los importes |
| Diversidad | Nº de divisas distintas, **entropía** de la distribución de divisas |
| Temporal | Entropía horaria, intervalo medio entre operaciones, ráfaga máxima |
| Geográfico | Nº de oficinas, distancia máxima entre ellas |
| Comportamiento | Ratio compra/venta, proporción de importes redondos |

> 💡 **La entropía es la variable estrella.** Un turista cambia una divisa, una
> vez, en un aeropuerto: entropía baja. Un patrón de blanqueo distribuye entre
> divisas, horarios y oficinas para no destacar: **entropía alta**. La misma
> estrategia que oculta cada operación individual delata al conjunto.

**Modelos:**
- **Isolation Forest**: rápido, robusto, sin supuestos de distribución. El punto
  de partida.
- **LOF (Local Outlier Factor)**: detecta anomalías locales; útil cuando hay
  grupos de comportamiento muy distintos (turistas vs. clientes recurrentes).
- **Autoencoder**: solo si los anteriores se quedan cortos. No añadas complejidad
  sin justificarla con métricas — y decir «lo probé y no mejoró» es una respuesta
  excelente.

### Nivel 3 — Análisis de grafo

**Aquí está lo interesante, y es lo que menos gente hace.**

El blanqueo es, por naturaleza, un fenómeno **de red**. Una operación aislada
parece normal; la estructura no. Un detector que solo mira transacciones
individuales es ciego por construcción a las tipologías más relevantes.

**Construcción del grafo.** Con transacciones de cambio de divisa no hay
transferencias entre cuentas, así que las aristas son **de co-ocurrencia**:

| Arista | Peso |
|---|---|
| Cliente ↔ Cliente | Coincidencia en oficina + ventana temporal estrecha |
| Cliente ↔ Cliente | Similitud de importes y de patrón horario |
| Cliente ↔ Oficina | Frecuencia de operativa |
| Cliente ↔ Divisa | Volumen operado |

**Qué se busca:**

| Estructura | Qué sugiere | Algoritmo |
|---|---|---|
| Componentes densos | Red de *smurfs* coordinada | Detección de comunidades (Louvain) |
| Nodos puente | Coordinador entre grupos | *Betweenness centrality* |
| Ciclos | Circularidad sin lógica económica | Detección de ciclos |
| Núcleos densos | Grupo con actividad conjunta anómala | *k-core decomposition* |
| Estrella | Un nodo central con muchos periféricos | Distribución de grado |

**Herramienta:** NetworkX es suficiente para estos tamaños. Si escalas al dataset
de IBM (millones de aristas), `igraph` o `cuGraph`.

**GNN (opcional, y solo al final).** Un `GraphSAGE` o `GAT` con PyTorch Geometric
sobre el dataset de IBM. **Solo después de que los tres niveles anteriores
funcionen y estén evaluados.** Un GNN sin baseline de reglas es un proyecto que
no se puede defender: no sabes si aporta.

## 3. El problema técnico central: desbalanceo extremo

Menos del **0,1 %** de las operaciones son sospechosas. Consecuencias:

> ⚠️ **La accuracy es inútil.** Un modelo que dice "todo limpio" acierta el
> 99,9 %. Mencionar accuracy en un proyecto de AML es una señal de alarma para
> quien entrevista.

> ⚠️ **AUC-ROC engaña.** Con clases muy desbalanceadas da valores altos y
> optimistas, porque los verdaderos negativos —que son casi todo— inflan la
> métrica. **Usa AUC-PR** (precisión-exhaustividad), que es sensible al
> desbalanceo.

### Las métricas correctas

| Métrica | Definición | Por qué |
|---|---|---|
| **Precisión @ k** | De las k alertas con mayor score, ¿cuántas son reales? | **La métrica operativa**: k = capacidad diaria del equipo |
| **Recall @ k** | De las sospechosas reales, ¿cuántas están en el top-k? | Cobertura del riesgo |
| **AUC-PR** | Área bajo precisión-exhaustividad | Robusta al desbalanceo |
| **Lift @ k** | Cuántas veces mejor que el azar | Fácil de comunicar al negocio |
| **Alertas por analista y día** | Carga operativa | Restricción real |
| **Tiempo medio de investigación** | Coste por alerta | Si se estima |

**Reporta la curva completa de precisión @ k** para k de 10 a 500. Le permite al
negocio elegir su punto según la plantilla disponible. Un solo número esconde la
decisión.

### Tratamiento del desbalanceo

- `scale_pos_weight` en LightGBM, o `class_weight='balanced'`.
- **SMOTE con mucha precaución**: genera ejemplos sintéticos interpolando, lo que
  en AML puede crear operaciones imposibles. **Nunca lo apliques antes de dividir
  train/test** — es una fuga de datos clásica y grave.
- **Aprendizaje de una sola clase**: entrena solo con lo normal y mide la
  desviación. Encaja mejor conceptualmente con el problema.

## 4. Explicabilidad: no es opcional

En un entorno regulado, **«el modelo dijo que sí» no es una justificación
válida**. Hay que poder explicar por qué se ha marcado una operación, tanto al
analista que la investiga como, llegado el caso, al supervisor.

**Qué produce el sistema por cada alerta:**

```json
{
  "alerta_id": "A-2026-08-19-0042",
  "cliente_sk": 184532,
  "score": 0.87,
  "prioridad": 3,
  "tipologia": "STRUCTURING",
  "reglas_disparadas": ["R01_STRUCTURING", "R05_IMPORTE_UMBRAL"],
  "explicacion": "4 operaciones en 6 días, todas entre el 92 % y el 98 % del umbral de reporte, en 2 oficinas del mismo aeropuerto. Suma total 2,3× el umbral.",
  "factores_shap": [
    {"variable": "n_ops_7d", "contribucion": 0.31},
    {"variable": "ratio_importe_umbral", "contribucion": 0.28},
    {"variable": "entropia_horaria", "contribucion": -0.09}
  ],
  "operaciones": ["T-...", "T-...", "T-...", "T-..."]
}
```

> 💡 **El campo `explicacion` en lenguaje natural es lo que convierte esto en un
> producto.** Se genera con plantillas a partir de las reglas disparadas y los
> factores SHAP dominantes. Un analista de cumplimiento no lee valores SHAP; lee
> frases. Ese detalle de producto es lo que diferencia un notebook de un sistema.

## 5. Evaluación con datasets etiquetados

Tus transacciones simuladas tienen etiquetas *que tú mismo inyectaste*, así que
evaluar solo contra ellas es circular. **Por eso se valida también contra
datasets externos con etiquetas independientes:**

| Dataset | Tamaño | Uso |
|---|---|---|
| **SAML-D** | 12 variables, **28 tipologías**, con países e instrumentos de riesgo | Benchmark principal |
| **IBM AML** | De ~700 k nodos / 7 M aristas (HI-Small) a ~180 M aristas | Parte de grafos / GNN |

**Protocolo de evaluación:**

1. Calibrar y evaluar el detector en **SAML-D** (etiquetas independientes).
2. Aplicar el detector calibrado a las transacciones del dominio.
3. Comprobar que recupera las tipologías inyectadas.
4. **Reportar ambos resultados por separado**, sin mezclarlos.

> ⚠️ **La trampa circular.** Si el simulador inyecta *structuring* con una regla
> y el detector busca *structuring* con la misma regla, la detección es perfecta
> y no significa nada. **Mitigación:** el simulador genera los patrones con
> parámetros aleatorizados dentro de rangos amplios, y **el detector no ve esos
> parámetros**. Además, se inyectan variantes que ninguna regla cubre, para medir
> qué recuperan los niveles 2 y 3.

## 6. Lo que este proyecto NO es

- ❌ **No es un sistema de cumplimiento real.** Es una demostración técnica. Va
  dicho explícitamente en el README.
- ❌ **No detecta blanqueo.** Detecta **patrones estadísticamente anómalos** que
  merecen revisión humana. La diferencia no es retórica: es la diferencia entre
  un sistema defendible y uno que promete lo que no puede cumplir.
- ❌ **No usa datos personales reales.** Solo identificadores numéricos.

> 🎯 Decir esto explícitamente **suma**, no resta. Demuestra que entiendes el
> límite entre una herramienta de priorización y una decisión con consecuencias
> legales — que es exactamente la sensibilidad que se busca en alguien que vaya a
> trabajar en un entorno regulado.

## 7. Criterios de "hecho"

- [ ] 8 reglas implementadas y parametrizadas en YAML
- [ ] Isolation Forest sobre variables de comportamiento, con entropías
- [ ] Grafo construido y ≥3 estructuras detectadas
- [ ] Evaluación en SAML-D con **precisión @ k** y **AUC-PR** (nunca accuracy)
- [ ] Curva de precisión @ k para k ∈ [10, 500]
- [ ] SHAP integrado, con explicación en lenguaje natural por alerta
- [ ] Comparativa: reglas solas vs. +anomalía vs. +grafo (**el incremento debe ser
      medible o el nivel no se justifica**)
- [ ] Cola de alertas priorizada como entregable, no solo métricas
- [ ] Limitaciones y alcance declarados en el README

---

Siguiente: [`10-rag-normativo.md`](10-rag-normativo.md)
