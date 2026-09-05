# 007 — Revalidar granos y cerrar la limpieza antes de desarrollar

**Fecha:** 2026-09-05
**Fase:** 1 (diseño previo)
**Operaciones tocadas:** OP-01, OP-03, OP-04, OP-06, OP-20
**Tiempo:** ~3 h

---

## 1. Objetivo

Revisar fuentes, limpieza, técnicas y herramientas antes de continuar OP-01,
sin implementar todavía el cliente HTTP. La pregunta principal fue: «¿qué dato
real mide cada fuente, con qué grano, y qué podríamos estimar sin decirlo?».

## 2. Qué se hizo

- Se verificó la ficha oficial de EGATUR 24746: es anual y agrupada.
- Se abrió un XLSX mensual real de AENA y se identificaron hojas, bloques,
  totales y las secciones española, brasileña y británica.
- Se fijó ETR 12497 como total mensual emisor y Eurostat `tour_dem_ttw` como
  estructura anual de destino.
- Se separó raw inmutable de bronze tabular y se aclaró el uso de decimal nativo
  en Parquet.
- Se creó `20-calidad-y-limpieza.md` con controles por fuente, política de nulos,
  reconciliaciones, observabilidad y definición de listo.
- EGP pasó a `pendiente_verificar`: identificar CBE no basta para aprobar la
  serie sin perfilar calendario, cobertura y revisiones.

## 3. Lo que salió mal ⭐

| Problema | Por qué no daba error | Corrección |
|---|---|---|
| EGATUR 24746 figuraba como CCAA × país × mes | El IPF acepta cualquier matriz numérica y habría producido resultados plausibles | Semilla anual agrupada; expansión marcada estimada y con sensibilidad |
| AENA figuraba como pasajeros internacionales | La columna de pasajeros totales existe y suma correctamente | Filtrar España, usar total como proxy y reconciliar con el total español del libro |
| ETR parecía aportar destino extranjero mensual | “Extranjera” se podía interpretar como dimensión país | ETR fija el total mensual; Eurostat aporta pesos anuales |
| Bronze tenía dos significados | Todos los archivos podían guardarse sin excepción | Raw conserva bytes; bronze normaliza forma; silver limpia significado |
| EGP estaba aprobado con una nota “pendiente” | La configuración era válida y los tests la aceptaban | Fallo cerrado: pendiente hasta tener evidencia |
| Newsvendor mezclaba coste diario y coste por ciclo | La fórmula devolvía un cuantil plausible | `h_ciclo`, horizonte explícito y baseline, no solución final |
| MinT se proponía directamente sobre cuantiles | Cada p90 podía parecer coherente por separado | MinT para medias; distribuciones mediante trayectorias reconciliadas |
| La custodia se acumulaba por evento | Más transacciones multiplicaban el coste sin pasar tests | Integrar coste por tiempo entre eventos |
| Semillas diarias y ruido autocorrelado coexistían | Ambas propiedades se describían en secciones separadas | Ruido por mes, semilla del periodo y vector diario versionado |

**Señal que lo habría detectado antes:** escribir para cada fuente una fila con
grano, periodicidad, unidad, cobertura y una muestra real antes de diseñar las
tablas. Verificar que una fuente existe no verifica que mida el fenómeno deseado.

## 4. Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Mantener IPF con semilla anual agrupada | Eliminar IPF | Sigue enseñando reconstrucción y reconciliación si sus límites son visibles |
| AENA total como proxy temporal | Llamarlo internacional | El XLS abierto no permite esa afirmación; un proxy honesto es preferible a una precisión falsa |
| ETR mensual + Eurostat anual | Inventar país a partir de ETR | Conserva dos agregados reales y hace explícita la estimación |
| Raw antes de bronze | Llamar bronze tanto al binario como a la tabla | Replay, evolución de esquema y auditoría necesitan los bytes originales |
| No añadir Spark/Kafka ahora | Inflar el stack | El volumen es pequeño y batch; esas herramientas se aprenderán con un proyecto de streaming |

## 5. Conceptos aplicados

- **Grano:** qué representa exactamente una fila.
- **Reconciliación:** comprobar que un detalle transformado conserva un total
  autoritativo, sin confundirlo con validación del reparto interno.
- **Data contract:** forma, semántica, periodicidad, unidad y reacción ante fallo.
- **Vintage:** versión de un dato revisable conocida en un instante concreto.
- **Data leakage:** usar una revisión o publicación que todavía no existía al
  hacer una predicción histórica.
- **Análisis de sensibilidad:** variar semillas y supuestos para medir cuánto
  depende de ellos la conclusión.

## 6. Estado y pendientes

**Hecho:** contratos documentales corregidos; matriz de limpieza creada; política
FX cerrada con 8 divisas aprobadas y 3 pendientes. Pasan 65 tests, ruff, mypy
estricto, el validador documental y 23/23 comprobaciones de diseño.

**Pendiente antes de cada implementación:** snapshot Frankfurter; fixture AENA;
muestras INE/Eurostat; ids FRONTUR CCAA/vía; reglas de expansión de grupos;
códigos de festivos verificados. Ninguno impide empezar el siguiente incremento
acotado de OP-01.

## 7. Para la entrevista 🎯

> «La API y los tests estaban verdes, pero al abrir las fuentes descubrí que
> había diseñado tres granos inexistentes: una tabla anual como mensual, un total
> de pasajeros como internacional y un agregado “extranjero” como país. Corregí
> los contratos antes de desarrollar, separé raw de bronze y añadí
> reconciliaciones. La lección fue que validar el esquema no valida el significado
> económico del dato.»
