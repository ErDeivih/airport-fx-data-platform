# 17 — Estado de verificación

> Auditoría inicial del 19 de agosto, consolidación del 25 de agosto y
> revalidación de grano y ficheros reales del **5 de septiembre de 2026**.
>
> Este documento existe para responder a una sola pregunta: **¿qué puedo dar por
> cierto y qué no?** Nada de lo que hay aquí es opinión: cada fila está
> verificada contra la fuente, calculada, o marcada explícitamente como supuesto.

## Semáforo

| | Significado |
|---|---|
| 🟢 | **Verificado** contra la fuente, con llamada real o documento oficial |
| 🟡 | **Razonado**: derivado de un cálculo o de conocimiento estándar del campo |
| 🟠 | **Supuesto declarado**: no verificable, asumido a propósito y documentado |
| 🔴 | **Abierto**: hace falta comprobarlo antes o durante la fase que lo usa |

---

## 1. Fuentes de datos

| Elemento | Estado | Evidencia |
|---|---|---|
| Frankfurter v2 responde y cubre divisas exóticas | 🟢 | Llamada real: `MAD`, `ARS`, `THB` devueltos |
| Frankfurter v1 omite exóticas **sin error** | 🟢 | Llamada real: `MAD` pedido, no devuelto, HTTP 200 |
| v1 = 30 divisas vigentes en la revisión | 🟢 | `/v1/currencies` enumerado; BGN ya no aparece tras adopción del euro |
| `/v2/currencies` = 165 vigentes; `scope=all` = 201 | 🟢 | Revalidado 24-08-2026; conteos pueden evolucionar |
| v2 blended mezcla proveedores y calendarios | 🟢 | Domingo difiere de viernes; con `providers=ECB` solo hay días publicados |
| `expand=providers` permite conservar atribución | 🟢 | Documentación oficial de Frankfurter v2 |
| `providers=<key>` sin expansión no incluye atribución en el JSON | 🟢 | Llamadas reales ECB/BAM del 25-08-2026 |
| La fecha efectiva puede ser anterior a la solicitada | 🟢 | MAD/BAM pedida el 14 devolvió fecha 13; ECB/GBP del domingo 16 devolvió viernes 14 |
| Blended del domingo puede calcular un valor distinto del ECB del viernes | 🟢 | GBP 16-08: blended 0,85511 frente a ECB efectivo 14-08: 0,8545 |
| EUR/GBP blended 14-08-2026 mezcló 74 proveedores | 🟢 | Llamada real: fechas 31-07…14-08; rango 0,83103…0,88121 |
| ECB devuelve GBP y THB, no MAD; BAM cubre MAD | 🟢 | Llamadas reales + catálogo `/v2/providers`; BAM declara `transfer rate` |
| `rate_type` difiere y puede ser nulo | 🟢 | Catálogo: ECB reference, BAM transfer, BOJA counter; RBA/CBU nulo, entre otros |
| ECB reference rate es informativo, no precio transaccional | 🟢 | Metodología oficial ECB; desaconseja uso transaccional |
| Endpoint de rango `from`/`to` funciona | 🟢 | Llamada real |
| Patrón de URL de la API del INE | 🟢 | Documentación oficial (cid=1100) |
| Funciones y parámetros del INE (`nult`, `tv`, `tip`, `date`, `page`) | 🟢 | Documentación oficial |
| Paginación del INE a 500 filas | 🟢 | Documentación oficial |
| Tabla 10822 = turistas por país de residencia | 🟢 | INE + datos.gob.es |
| Tabla 13864 = turistas por motivo del viaje | 🟢 | INE |
| **Tabla 24746 = gasto anual por grupos de CCAA × grupos de país** | 🟢 | Ficha y tabla oficial INE; no es mensual ni 25×17 |
| **FRONTUR NO desglosa por aeropuerto** | 🟢 | Página de últimos datos del INE |
| **Retraso de publicación: ~34 días** | 🟢 | Junio 2026 → publicado 3 ago 2026 |
| **Revisión anual: en marzo del año siguiente** | 🟢 | Texto literal de la nota de prensa |
| AENA publica XLS mensual abierto por aeropuerto | 🟢 | Fichero julio 2026 inspeccionado: rankings mensual/acumulado y bloques pasajeros/operaciones/carga |
| El XLS abierto AENA mezcla red española, brasileña y británica | 🟢 | Totales/secciones identificados; hay que filtrar aeropuertos españoles |
| El XLS abierto AENA aporta pasajeros totales, no internacionales | 🟢 | Cabecera y nota del fichero: pasajeros embarcados o desembarcados |
| Dataestur transporte aéreo = **PDF, ForwardKeys, muestra** | 🟢 | Portal + blog de Dataestur |
| Eurostat `avia_paoc` responde (JSON-stat 2.0) | 🟢 | Llamada real, dimensiones enumeradas |
| Eurostat `avia_par_es` da timeout por API | 🟢 | Dos intentos independientes, con y sin filtros |
| OpenSky: sin histórico para usuarios normales desde mar-2026 | 🟢 | Documentación de OpenSky |
| `holidays` cubre España por CCAA | 🟢 | Documentación de la librería |
| **Códigos de subdivisión de `holidays` ≠ ISO 3166-2** | 🔴 | **Verificar en ejecución el día 1** |
| URLs concretas de la API de Dataestur | 🔴 | Solo se obtienen con el generador del portal |
| Estructura interna del XLS de AENA | 🟢 | Perfilado con el informe oficial de julio de 2026; falta convertirlo en fixture/test |
| Ids de las tablas de FRONTUR por CCAA y vía de acceso | 🔴 | `TABLAS_OPERACION` pendiente de ejecutar |
| ETR/FAMILITUR publica viajes de residentes, incluidos viajes al extranjero | 🟢 | Página oficial del INE; última publicación verificada 29-06-2026 |
| ETR 12497 da viajes/pernoctaciones/duración/gasto por tipo de destino | 🟢 | Tabla oficial mensual; `Extranjera` es agregado, no país |
| ETR 76188 desglosa destino principal anualmente pero mantiene `Extranjero` agregado | 🟢 | Ficha oficial |
| Eurostat `tour_dem_ttw` aporta viajes por país/región de destino | 🟢 | Metodología y catálogo oficiales; periodicidad anual |
| Variables/unidades exactas de ETR 12497 y Eurostat para el parser | 🔴 | Grano e ids fijados; falta congelar y perfilar muestras |

## 2. Normativa (fase 7)

| Elemento | Estado | Evidencia |
|---|---|---|
| Ley 10/2010, de 28 de abril, de prevención del blanqueo | 🟢 | Título confirmado |
| RD 304/2014, de 5 de mayo (Reglamento) | 🟢 | BOE-A-2014-4742 |
| Reglamento (UE) 2023/1113 sustituyó al 2015/847 | 🟢 | EUR-Lex: aplicable desde 30-12-2024; art. 39–40 |
| Ley 10/2010 consolidada: actualización publicada 21-03-2026 | 🟢 | BOE; el consolidado es informativo, se conserva versión y publicación oficial |
| Paquete AML 2024 requiere metadatos de aplicación/transposición | 🟢 | EUR-Lex 2024/1624, 2024/1640 y 2024/1620 |
| SEPBLAC como supervisor español | 🟢 | Conocimiento estándar del sector |
| **Números de artículo concretos citados como ejemplo** | 🟠 | Son **ilustrativos**. El conjunto dorado se construye leyendo la ley, no copiando estos ejemplos |

> ⚠️ Los artículos que aparecen en el ejemplo de conjunto dorado de
> [`10-rag-normativo`](10-rag-normativo.md) **son inventados como formato, no
> como contenido**. No los des por buenos: el trabajo de la fase 7 es
> precisamente leer la norma y escribir las 50 preguntas con su artículo real.

## 3. Técnicas y métodos

| Elemento | Estado | Nota |
|---|---|---|
| **Umbrales Syntetos–Boylan: ADI 1,32 · CV² 0,49** | 🟢 | Verificado; las 4 categorías correctamente asignadas |
| Baseline newsvendor `q* = F⁻¹(p/(p+h_ciclo))` | 🟡 | Válido cuando ambos costes corresponden al mismo ciclo |
| MAPE inservible con ceros | 🟡 | Consecuencia matemática directa |
| MASE admite demanda cero, pero no denominador naive cero | 🟡 | Ese subconjunto se marca no aplicable o usa otra escala |
| AUC-PR preferible a AUC-ROC con desbalanceo | 🟡 | Consenso establecido |
| IPF converge con marginales consistentes | 🟡 | Propiedad conocida del algoritmo |
| LightGBM con `objective='quantile'` | 🟡 | Funcionalidad documentada de la librería |
| Croston/SBA/TSB en `statsforecast` | 🟡 | Disponibles en la librería |
| MinT en `hierarchicalforecast` para medias | 🟡 | Cuantiles requieren trayectorias; no son aditivos |
| `t-364` preserva el día de la semana | 🟢 | 364 = 52 × 7 |
| **`LASTNONBLANKVALUE` en vez de `LASTNONBLANK(fecha, 1)`** | 🟢 | Corregido en esta auditoría |

## 4. Supuestos del modelo — 🟠 declarados a propósito

Ninguno es verificable. Todos van al README del proyecto.

| # | Supuesto | Dónde | Riesgo si falla |
|---|---|---|---|
| S1 | La estructura **anual agrupada** de gasto aproxima la estructura mensual detallada de turistas | IPF | Sesgo por estacionalidad, expansión de grupos y gasto medio desigual |
| S2 | Dentro de una CCAA, los turistas se reparten según el tráfico **total** AENA | IPF | Mezcla doméstico, salidas, llegadas, conexiones y rutas concentradas |
| S3 | La CCAA de **destino principal** aproxima la CCAA de **entrada** | IPF | Falso para quien vuela a Madrid y viaja a otra comunidad |
| S4 | Propensión a cambiar divisa por país (0,05–0,45) | Simulador | Afecta al nivel, no a la forma. Se calibra |
| S5 | Proporción de efectivo decreciente en el tiempo | Simulador | Si se omite, se inventa una tendencia falsa |
| S6 | Coste de ruptura ≫ coste de mantener (`p/h` ≈ 9) | Newsvendor | **Por eso se hace análisis de sensibilidad en vez de fijar un número** |
| S7 | Los importes siguen una log-normal con redondeo psicológico | Simulador | Si falla, la evaluación del detector AML no vale |
| S8 | Viajes/gasto de ETR aproximan exposición a `VENTA_DIVISA` y FRONTUR/EGATUR a `COMPRA_DIVISA` | Simulador | Ninguna encuesta observa efectivo cambiado; exige calibración y sensibilidad |
| S9 | ETR mensual × mezcla anual Eurostat aproxima el país/divisa de destino; AENA reparte aeropuerto | Simulador | Puede sesgar estacionalidad/localización aunque el total cuadre |

## 5. Correcciones aplicadas en esta auditoría

| # | Qué estaba mal | Corrección | Gravedad |
|---|---|---|---|
| C1 | La ventana móvil de recarga era de **12 meses** | El INE revisa en **marzo del año siguiente** → el peor caso son **14 meses**. Subida a **18 meses** + recarga anual en marzo | **Alta**: con 12 meses las revisiones de enero–febrero **nunca** se habrían recogido |
| C2 | `02-arquitectura` no reflejaba el IPF ni AENA | Diagrama, flujo diario y contratos actualizados; **ADR-008 (IPF)** y **ADR-009 (AENA)** añadidos | **Alta**: el documento de arquitectura no describía la decisión más importante |
| C3 | `/v2/currencies` tratado como catálogo de divisas operables | Se usa catálogo versionado; el endpoint solo valida/enriquece. Revalidado: 165 vigentes y 201 con `scope=all` | Media |
| C4 | `LASTNONBLANK(dim_fecha[fecha], 1)` | → `LASTNONBLANKVALUE` | Media: devolvía vacío en periodos que acaban sin datos |
| C5 | `fct_transacciones` estimada en 30–60 M | Recalculado: 60 M implica ~820 operaciones por oficina y día, irreal. Bajado a **15–30 M** + tabla de distribución esperada por tipo de oficina | Media |
| C6 | Retraso de FRONTUR «~5–6 semanas» | Medido: **~34 días** | Baja |
| C7 | Capacidad aérea atribuida a Dataestur en el forecast | Reclasificada; tráfico aéreo → AENA | Media |
| C8 | Variables mensuales sin criterio de uso en modelo diario | Añadido: **no repartir el mes entre días** (crea escalones artificiales el día 1) | Media |
| C9 | Croston sin mencionar su corrección de sesgo | Añadido **SBA** | Baja |
| C10 | `p` como nombre del intervalo de demanda | → **ADI**, terminología estándar | Baja |
| C11 | Códigos de CCAA de `holidays` dados por buenos | Aviso: verificar en ejecución; **Canarias es crítica** | Media |
| C12 | Runbook sugería `dbt snapshot` semanal aparte | `dbt build` ya ejecuta snapshots | Baja |
| C13 | Celdas suprimidas del INE no contempladas | Añadido: el secreto estadístico **no es un cero**; hay que hacer *smoothing* antes del IPF | **Alta**: un cero estructural bloquea esa celda para siempre |

## 5 bis. Segunda pasada de auditoría — documentos no revisados en la primera

La primera auditoría cubrió fuentes y coherencia entre documentos, pero **no
abrió** el runbook, las convenciones ni el glosario. Esta segunda pasada sí, y
encontró cuatro cosas más.

| # | Qué estaba mal | Corrección | Gravedad |
|---|---|---|---|
| C14 | **El `.gitignore` no versionaba las semillas.** El patrón `data/**` + `!data/seeds/**` **no funciona**: Git no puede reincluir un fichero si su directorio padre está excluido | Patrón corregido reincluyendo el directorio antes que su contenido, con el comando de comprobación | **Alta** |
| C15 | **`holidays` no estaba declarado** en `pyproject.toml` pese a ser fuente del calendario. Faltaban también `nbstripout`, `detect-secrets` y `pyjstat` | Añadidos, `pyjstat` como extra opcional | **Alta** |
| C16 | La tabla de alcance de `15-preparacion` seguía diciendo ~40 M transacciones | Alineada con el recálculo (~15–30 M) y explicada la asimetría hub/regional | Media |
| C17 | Los artículos de ejemplo del conjunto dorado del RAG podían tomarse por verificados | Aviso explícito **en el propio documento 10**, no solo aquí | Media |
| C18 | El runbook daba por estable la CLI de Dagster | Aviso de confirmar la sintaxis de la versión instalada | Baja |

> 🔒 **C14 se verificó empíricamente**, no por lectura de la documentación: se
> creó un repo de prueba, se aplicaron los dos patrones y se comprobó con
> `git ls-files` cuál versiona `data/seeds/festivos.csv`. El patrón intuitivo da
> **0 ficheros**; el corregido, **1**.
>
> 💡 Y esta es la lección de las dos auditorías juntas: **los errores que
> sobreviven son los que no dan error**. Ni el `.gitignore` ni la v1 de
> Frankfurter ni la ventana de 12 meses habrían fallado nunca en rojo. Habrían
> funcionado, en silencio, mal.

## 5 ter. Tercera pasada — validación EJECUTABLE

Las dos primeras pasadas fueron documentales: comprobaron que lo escrito era
correcto y coherente. La tercera hace algo distinto: **ejecuta las afirmaciones
de las que depende el diseño** con `scripts/validar_diseno.py`.

**Resultado de la versión reforzada, reejecutada el 24-08: 23 comprobaciones, 0
fallos.** Se ejecutó en un entorno efímero con `uv`; el 24-08 se reforzó también
V1 para rechazar un proveedor distinto del mapa aprobado.

| Bloque | Comprobaciones | Resultado |
|---|---|---|
| **V1 · Ingesta idempotente** (OP-01) | 4 ejecuciones → mismo recuento; sin duplicados; sin `.tmp`; una divisa ausente o proveedor no aprobado **hacen fallar** | 🟢 4/4 |
| **V2 · Particionado Hive** | La columna se infiere de la carpeta; el filtro por partición devuelve solo ese día; el plan muestra poda | 🟢 3/3 |
| **V3 · IPF** (OP-20) | Converge en **10 iteraciones**; máximo relativo 6,31·10⁻⁵; sin NaN; marginales inconsistentes **lanzan error**; el cero estructural bloquea la celda; el smoothing la desbloquea | 🟢 8/8 |
| **V4 · Newsvendor** | Ratio crítico = 0,90; el q90 cuesta **−37,4 %** que la media; el óptimo empírico coincide con el teórico al 0,2 % | 🟢 4/4 |
| **V5 · Volatilidad** | Una serie rellenada altera la volatilidad; no usar imputados | 🟢 1/1 |
| **V6 · Reproducibilidad** | Misma fecha → mismo output; regenerar un día no altera los demás | 🟢 3/3 |

### Tres hallazgos que la revisión documental no podía dar

| # | Hallazgo | Acción |
|---|---|---|
| C19 | **La constante de *smoothing* es un parámetro de modelado, no un épsilon.** Con `mínimo × 0,01`, la celda suprimida recibía **0,2 turistas al mes**: en la práctica seguía siendo cero | Documentado en [`06-simulador §3.0`](06-simulador.md#30-etapa-0--reconstrucción-de-la-conjunta-país--aeropuerto-ipf): usar la mitad del umbral de publicación, con análisis de sensibilidad |
| C20 | La subestimación al rellenar era cualitativa | El prototipo midió ~16 % en su simulación; no es una constante de Frankfurter ni del mercado |
| C21 | La ventaja del cuantil sobre la media era teórica | Medida en el escenario simulado: **−37,4 % de coste**, y la media da **61,8 % de probabilidad sin ruptura**. Tabla en `08-forecasting §2` |

> 💡 **Por qué esta pasada era necesaria y las anteriores no bastaban.** Los tres
> hallazgos son invisibles leyendo. El pipeline habría corrido, el IPF habría
> convergido y el forecast habría dado un número — solo que algunas celdas
> habrían valido cero sin motivo y el riesgo de divisa habría estado
> infravalorado. **Ninguno habría dado error.**

El script queda en el repo como **evidencia y como test de regresión**: sale con
código ≠ 0 si algo falla, así que entra en la CI sin tocar nada. El detalle está
en [`bitacora/001`](bitacora/001-validacion-ejecutable-del-diseno.md).

## 5 quater. Consolidación del 24-08-2026

La revisión completa encontró nuevas contradicciones que tampoco habrían roto
el pipeline:

| # | Qué podía quedar mal en silencio | Corrección |
|---|---|---|
| C22 | El informe externo describía un ZIP con `src/`, tests y tooling que no estaba aplicado | `ESTADO-DEL-PROYECTO.md` separa lo que existe de lo que solo está diseñado |
| C23 | Había dos documentos número 18 y el índice omitía el arnés | Planes de aprendizaje fusionados; numeración 18/19 única |
| C24 | Frankfurter v2 se describía como BCE y se ignoraba la mezcla de proveedores | `expand=providers`, política por divisa y separación de observado frente a imputado |
| C25 | Se usaban 26.000 series del caso sectorial al describir un proyecto de 25 × 40 | Alcance corregido a 1.000; MVP 5 × 8–10 |
| C26 | “Nivel de servicio” mezclaba probabilidad sin ruptura, cobertura del cuantil y fill rate | Tres métricas separadas; p90 no promete 97,5 % de demanda atendida |
| C27 | El catálogo de operaciones seguía ejecutando OP-02 con ventana de 12 meses | Corregido a 18 meses |
| C28 | AENA se trataba como si pasajeros fueran turistas que llegan | Proxy y sesgos declarados; se exige verificar el campo exacto del XLS |
| C29 | El error del IPF se dividía por el total y podía ocultar un mal ajuste en marginales pequeñas | Error relativo por cada fila/columna y detección de soporte nulo |
| C30 | El corpus incluía el Reglamento 2015/847 como vigente y simplificaba conflictos por jerarquía | Sustituido por 2023/1113; vigencia versionada y conflictos escalados a revisión jurídica |
| C31 | FRONTUR receptor se trataba como “demanda” de moneda extranjera; para la oficina es `COMPRA_DIVISA` y **aumenta** stock | Modelo bidireccional: FRONTUR/EGATUR anclan compras; ETR/FAMILITUR ancla ventas; saldos y servicio conservan ambos flujos |
| C32 | Conservar los 74 proveedores del blended se consideraba suficiente para usar el valor | ECB por defecto cuando cubre; proveedor único aprobado por exótica; blended solo `VALUATION_ONLY`, nunca volatilidad/margen |
| C33 | `reference rate` se podía interpretar como medio de mercado ejecutable y todos los tipos institucionales como comparables | `rate_type: null` rechazado; familias metodológicas; spread vs referencia separado de margen contable y comparado solo dentro de familia |

La consecuencia metodológica es importante: un test verde solo demuestra la
propiedad exacta que prueba. No demuestra que la fuente se haya interpretado
bien ni que la métrica corresponda al concepto de negocio.

## 5 quinquies. Revisión del primer repositorio público — 25-08-2026

| # | Hallazgo | Corrección |
|---|---|---|
| C34 | Normalizador y política tenían tests aislados, pero no se probaba su contrato compartido | Cuatro tests recorren fixture cruda → normalización → política |
| C35 | El workflow externo ejecutaba la prueba numérica sin instalar DuckDB, Polars ni NumPy | Grupo `design` bloqueado en `uv.lock`; local y CI usan las mismas versiones |
| C36 | La CI propuesta usaba versiones antiguas/movibles de Actions | Acciones oficiales fijadas por SHA y permisos mínimos de lectura |
| C37 | `fsync` sobre archivo abierto `rb` falló en Windows | Apertura `rb+`, probada en Windows; el error dejó intacto el destino anterior |
| C38 | El vocabulario permitía descubrir `OPERATIVO` solo al fallar durante la cadena | Tres usos cerrados, validados en configuración y documentados en OP-01 |

La CI detecta un push rojo, pero no puede impedir por sí sola que llegue a
`main`. Para bloquear merges o pushes sin puertas verdes hace falta una regla de
protección/ruleset del repositorio, decisión separada de permisos y flujo Git.

## 5 sexies. Revalidación de grano y limpieza — 05-09-2026

| # | Qué estaba mal | Corrección | Gravedad |
|---|---|---|---|
| C39 | EGATUR 24746 figuraba como CCAA × país × mes | Es anual y agrupada; se conserva como semilla lenta y toda expansión es estimada | **Crítica** |
| C40 | AENA abierto figuraba como tráfico internacional | El XLS da pasajeros totales y contiene redes de tres países; filtro España, exclusión de totales y reconciliación interna | **Crítica** |
| C41 | ETR se trataba como destino extranjero mensual detallado | ETR 12497 ancla el total mensual; Eurostat `tour_dem_ttw` aporta la mezcla anual | **Alta** |
| C42 | Bronze significaba a veces payload exacto y a veces tabla normalizada | Zona raw inmutable para bytes; bronze fuente-fiel y tipado; silver canónico | Alta |
| C43 | El normalizador evitaba float, pero la spec podía almacenar tasas como texto | Texto/`Decimal` en JSON; decimal nativo en Parquet | Media |
| C44 | EGP/CBE estaba aprobado sin perfilar calendario y revisiones | Pasa a `pendiente_verificar`; quedan 8 divisas aprobadas y 3 pendientes | Alta |
| C45 | Ratio newsvendor mezclaba `p` por ciclo con `h` diario | Se usa `h_ciclo`; el modelo de un periodo queda solo como baseline | Alta |
| C46 | MinT se proponía directamente sobre cuantiles | MinT para medias; cuantiles mediante trayectorias reconciliadas | Alta |
| C47 | Custodia se acumulaba una vez por evento | Se integra por tiempo entre eventos | Alta |
| C48 | Semilla diaria contradecía ruido autocorrelado | El ruido se genera y versiona por mes | Alta |
| C49 | MASE/cobertura podían bloquear series discretas degeneradas | Denominador cero y cobertura alcanzable tienen tratamiento explícito | Media |
| C50 | Un rango iniciado en festivo devuelve una fila anterior y el guardián la rechazaba | Raw la conserva; se recorta una sola fecha de contexto antes de validar/publicar bronze | Alta |
| C51 | `currencies` de ECB incluye MAD, pero su cobertura efectiva termina en 2020 | Catálogo y cobertura real se validan por separado; BAM continúa aprobado para MAD | Alta |
| C52 | El runbook medía frescura en horas y usaba umbrales globales no perfilados | Días hábiles por proveedor; volumen/cobertura solo bloquean tras perfilado | Alta |

Estas correcciones no invalidan el normalizador, la política, la E/S atómica ni
los tests de OP-01. Sí cambian contratos futuros de EGATUR, ETR, AENA e IPF.

## 6. Riesgos que siguen abiertos

| # | Riesgo | Mitigación | ¿Bloquea? |
|---|---|---|---|
| R1 | Power BI podría no leer parquet en tu versión | Plan B: CSV u ODBC de DuckDB | No |
| R2 | Dagster en Windows | Plan B: WSL2 o scripts + Actions | No |
| R3 | El XLS de AENA es laborioso de parsear | Medio día presupuestado + control cruzado con Eurostat | No |
| R4 | URLs de Dataestur desconocidas | Solo aporta calibración y clima | No |
| R6 | Las marginales del INE no cuadran entre sí | Reescalar y **registrar la magnitud del ajuste** | No |
| R7 | **Circularidad del simulador** | 4 mitigaciones + techo teórico documentado | **Vigilar** |
| R9 | El proyecto no se publica | Regla dura: publicar el MVP al cerrar el Ciclo 4 | **El riesgo real** |
| R10 | Tabla ETR elegida no tiene el grano esperado | Descubrimiento, perfilado y contrato antes del backfill; adaptar alcance sin fingir granularidad | No bloquea OP-01 |
| R11 | La expansión de grupos EGATUR domina el resultado del IPF | Ejecutar semillas alternativas y publicar sensibilidad | No bloquea OP-01; bloquea afirmar fidelidad del IPF |
| R12 | AENA total sesga el reparto de turismo internacional | Comparar con fuente detallada si se obtiene; mantener proxy visible | No bloquea el MVP descriptivo |

## 7. Veredicto

**El proyecto está listo para empezar OP-01.** La consolidación añadió una cuarta
pasada de coherencia de negocio: fuentes, dirección del inventario y trazabilidad
entre contratos, simulador, forecast y dashboard.

- Las fuentes y decisiones principales están clasificadas como verificadas,
  razonadas, supuestas o abiertas.
- La versión reforzada de la prueba de diseño dio 23/23 en un entorno efímero;
  se repetirá dentro del entorno bloqueado de la Fase 1.
- Las correcciones se conservan como registro, incluidas las que habrían
  producido resultados silenciosamente incorrectos.
- Los puntos abiertos están enumerados con responsable y momento de resolución;
  ninguno bloquea OP-01.
- Los supuestos están declarados en este documento y en el estado del proyecto.
- Los enlaces, la numeración y varias contradicciones críticas se validan con
  `scripts/validar_documentacion.py`.

### Límite de esta auditoría

La documentación ya tiene controles contra las contradicciones conocidas. Eso
no significa que sea infalible: los siguientes hallazgos surgirán al ejecutar
el código contra contratos y muestras reales. Por eso cada operación comienza
con perfilado, prueba de contrato y reconciliación, no con un backfill completo.

**Lo único que bloquea de verdad**, y no OP-01, es convertir las fuentes ya
identificadas en contratos ejecutables: fixture AENA; muestras de FRONTUR,
EGATUR 24746, ETR 12497 y Eurostat `tour_dem_ttw`; ids de FRONTUR por CCAA/vía;
y reglas de expansión de grupos. Dataestur es opcional para el MVP.

> 🎯 **Y esto es, en sí mismo, un entregable.** Un candidato que llega a una
> entrevista con un documento de estado de verificación —distinguiendo lo medido,
> lo razonado y lo supuesto, y con el registro de sus propias correcciones— está
> demostrando exactamente la disciplina que se busca en alguien que va a tocar
> datos en producción. **Enlázalo desde el README.**

---

## Cómo se mantiene este documento

- Cada elemento 🔴 pasa a 🟢 (o cambia el diseño) cuando se verifica.
- Cada corrección nueva se añade a la tabla §5, con su gravedad.
- Cada supuesto nuevo se añade a §4 **y al README**.
- Se revisa entero al cerrar cada fase.

**Nunca borres una fila de §5.** El registro de errores corregidos es más
valioso que la ilusión de que nunca los hubo.
