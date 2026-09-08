# Índice de documentación

Empieza por el [estado real del proyecto](../ESTADO-DEL-PROYECTO.md). Cada
documento es autocontenido, pero están escritos para leerse en secuencia la
primera vez.

| # | Documento | Qué responde | Cuándo leerlo |
|---|---|---|---|
| 00 | [Visión y negocio](00-vision-y-negocio.md) | ¿Qué problema resolvemos y por qué le importa a alguien? | Antes de tocar nada |
| 01 | [Conceptos fundamentales](01-conceptos-fundamentales.md) | Idempotencia, particionado, backfill, late data, medallón, esquema en estrella… | **Antes de la primera línea de código** |
| 02 | [Arquitectura](02-arquitectura.md) | Qué pieza hace qué, por qué esa y no otra, equivalencia AWS | Antes de la Fase 1 |
| 03 | [Stack y entorno](03-stack-y-entorno.md) | Instalación, versiones, estructura del repo | Al montar el entorno |
| 04 | [Fuentes de datos](04-fuentes-de-datos.md) | Endpoints exactos, esquemas, frecuencias, trampas de cada fuente | Fase 1 |
| 05 | [Modelo de datos](05-modelo-de-datos.md) | Contratos bronze/silver/gold, DDL, esquema en estrella | Fases 1–4 |
| 06 | [Simulador](06-simulador.md) | Cómo se generan las transacciones y cómo se demuestra que son válidas | Fase 3 |
| 07 | [Power BI](07-powerbi.md) | Modelo semántico, medidas DAX, buenas prácticas | Fase 4 |
| 08 | [Forecasting y tesorería](08-forecasting.md) | Newsvendor, cuantiles, backtesting, métricas de negocio | Fase 5 |
| 09 | [AML / detección](09-aml.md) | Reglas + anomalía + grafo, desbalanceo, explicabilidad | Fase 6 |
| 10 | [RAG normativo](10-rag-normativo.md) | Corpus, chunking, recuperación híbrida, evaluación | Fase 7 |
| 11 | [Roadmap](11-roadmap.md) | Ciclos de un MVP estimado en ~30 semanas, con criterios de "hecho" | Al planificar |
| 12 | [Runbook](12-runbook.md) | Cómo se ejecuta, cómo se hace backfill, qué hacer cuando falla | En operación |
| 13 | [Convenciones](13-convenciones.md) | Nombres, git, tests, estructura de módulos | Continuamente |
| 14 | [Glosario](14-glosario.md) | Cada término técnico en una frase | Cuando algo suene a chino |
| 15 | [Preparación](15-preparacion.md) | **Qué tienes que hacer tú** para que todo esté listo, y los riesgos abiertos | **Ahora mismo** |
| 16 | [Catálogo de operaciones](16-catalogo-operaciones.md) | Cada operación del sistema: entradas, salidas, contrato, fallos, dependencias | Antes de programar |
| 17 | [Estado de verificación](17-estado-de-verificacion.md) | **Qué está verificado, qué es supuesto y qué queda abierto.** Con el registro de correcciones | Antes de la fase 1, y al cerrar cada fase |
| 18 | [Itinerario profesional: datos e IA](18-itinerario-profesional-datos-e-ia.md) | Qué aprender para Data Engineer, Analyst, Science y AI Engineering; matemáticas, RAG, fine-tuning y *harnesses* | Antes de planificar o añadir una fase de IA |
| 19 | [Arnés de agentes y DeepSeek](19-arnes-de-agentes-y-deepseek.md) | Permisos, coste, evaluación y control humano para usar IA al programar | Solo después del MVP o en una prueba aislada |
| 20 | [Calidad, limpieza y trazabilidad](20-calidad-y-limpieza.md) | Qué se limpia en raw/bronze/silver, controles por fuente y definición de listo | Antes de implementar cada ingesta |
| 21 | [Prearranque operativo](21-prearranque-operativo.md) | Configuración segura, estados, recuperación y puertas antes de tocar datos | Justo antes de OP-01 |
| 22 | [Contrato de la guía de aprendizaje](22-contrato-guia-aprendizaje.md) | Qué debe enseñar cada cambio y cómo se evita que la guía mienta o quede obsoleta | Antes de implementar cualquier operación |
| — | [Estado real del proyecto](../ESTADO-DEL-PROYECTO.md) | Qué existe, qué es diseño futuro y cuál es la siguiente tarea | **Siempre primero** |
| — | [`scripts/validar_diseno.py`](../scripts/validar_diseno.py) | **Validación ejecutable**: 23 comprobaciones sobre idempotencia, IPF, particionado, newsvendor y reproducibilidad | Ejecútalo el día 1 |
| — | [`scripts/validar_documentacion.py`](../scripts/validar_documentacion.py) | Enlaces, numeración y contradicciones críticas de la documentación | Después de cambiar cualquier Markdown |
| — | [`scripts/validar_guia.py`](../scripts/validar_guia.py) | Alineación automática entre módulos, evidencias y estado real | Después de cambiar código o guía |
| — | [Guía interactiva](../learning-site/README.md) | Recorrido visual, código comentado, fallos silenciosos y checkpoints | Durante todo el proyecto |
| — | [Bitácora](bitacora/README.md) | Cómo se construye el proyecto sesión a sesión, y la convención de comentado | Continuamente |

---

## Cómo usar esta documentación

**No es un tutorial que se lee de principio a fin y luego se guarda.** Está
pensada como documentación viva de un proyecto real:

1. **Los `spec` son contratos.** Los documentos 04, 05 y 06 definen esquemas y
   comportamientos concretos. Si el código no cumple la spec, el que está mal es
   el código — o la spec hay que actualizarla conscientemente, en un commit
   propio con su justificación.
2. **Las secciones "Por qué" son el examen de la entrevista.** Cada decisión de
   arquitectura está justificada. Si no sabes reproducir la justificación con tus
   palabras, no has terminado esa fase.
3. **Las secciones "Trampas" son cicatrices anticipadas.** Documentan los fallos
   que este tipo de proyecto produce siempre. Léelas antes, no después.
4. **El estado se actualiza.** La tabla del README raíz y los criterios de
   "hecho" del roadmap se marcan a medida que avanzas. Un proyecto con doc que no
   refleja el estado real es peor que uno sin doc.
5. **La herramienta no es el objetivo.** Antes de añadir Spark, cloud, un LLM o
   un framework, define el problema, el contrato, la métrica y la evidencia que
   demostrará que la elección aporta algo.

## Convención de avisos

> ⚠️ **Trampa** — error que casi todo el mundo comete aquí.

> 💡 **Por qué** — la justificación de una decisión de diseño.

> 🎯 **Entrevista** — cómo se cuenta esto en 30 segundos ante un hiring manager.

> 🔒 **Verificado** — dato comprobado contra la fuente en la fecha indicada.
