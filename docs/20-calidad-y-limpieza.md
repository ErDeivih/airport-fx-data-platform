# 20 — Calidad, limpieza y trazabilidad

Este documento define **qué se limpia, dónde y cómo se demuestra que sigue
significando lo mismo**. No es una lista de funciones de Python: es el contrato
que deben cumplir los parsers, dbt y las pruebas.

## 1. Las cuatro etapas y por qué no se mezclan

| Etapa | Conserva o cambia | Ejemplo |
|---|---|---|
| **Raw** | Bytes exactos, URL, instante y SHA-256; nunca se modifica | JSON HTTP o XLSX original |
| **Bronze** | Normaliza la forma técnica, no el significado | JSON anidado → filas; fecha/texto → tipo declarado |
| **Silver** | Limpia, deduplica y normaliza códigos dentro de una fuente | literal de aeropuerto → IATA; revisión vigente |
| **Gold** | Cruza fuentes y aplica reglas de negocio | compra/venta, oficina, margen, saldo y KPI |

Una corrección de ortografía del origen se conserva en raw, puede conservarse
como `*_literal` en bronze/silver y se traduce mediante un mapa versionado. Un
`JOIN`, un reparto por pesos o una imputación no pertenecen a bronze.

## 2. Matriz de limpieza por fuente

| Fuente | Fallos silenciosos probables | Limpieza/normalización | Pruebas mínimas |
|---|---|---|---|
| Frankfurter | Proveedor blended, fecha anterior, tasa nula/no finita, cambio de `rate_type`, día no publicado | `Decimal`, base/quote ISO, proveedor expandido único, fecha efectiva separada, familia y versión de política | Cobertura exacta por día publicado; unicidad; tasa > 0; proveedor/rate type aprobados; rango contenido; replay de fixtures |
| INE/FRONTUR | Página truncada, 200 vacío, literales nuevos, revisiones, unidades mezcladas | Paginar; conservar tabla/serie/unidad/literal; ISO2 mediante mapa; versionar *vintages* y publicación | Recuento contra catálogo; cuerpo no vacío; 100 % de mapeo; unicidad serie-periodo-versión; totales; revisión reproducible |
| EGATUR 24746 | Tratar anual como mensual, grupos como países, vacío como cero | Conservar año y grupos publicados; clasificar símbolos después del perfilado; no expandir en silver | Grano anual; cobertura de categorías; suma contra total oficial; cero/ausente/suprimido separados |
| ETR 12497 | Confundir `Extranjera` con país, mezclar periodicidades o unidades | Seleccionar contrato exacto; conservar destino literal, unidad, publicación y revisión | Destino agregado presente; mensualidad; total y unidad estables; no hay países inventados |
| Eurostat `tour_dem_ttw` | País/región/total duplicados, unidad o población distintas, revisiones | Filtrar España como país informante, propósito/población/unidad pactados; separar totales de detalles | Pesos válidos y suman 1; categorías mutuamente exclusivas; año disponible *as of* |
| AENA XLSX | Hoja acumulada, bloque equivocado, totales intercalados, otras redes, nombres cambiantes | Elegir ranking mensual y pasajeros; limitar sección española; conservar literal; mapa a IATA/CCAA; provisionalidad | Suma = `Total Aeropuertos Españoles`; sin totales ni Brasil/Reino Unido; mapa 100 %; no negativos |
| Festivos | Código autonómico equivocado, categorías mezcladas, versiones de librería | Materializar calendario versionado; conservar ámbito/categoría/fuente; semillas escolares separadas | Cobertura de fechas; Canarias y muestra por CCAA contrastadas; sin duplicados semánticos |

## 3. Política de nulos, ceros y duplicados

- **Nulo no es cero.** Cero significa ausencia medida; nulo significa desconocido,
  no aplicable, suprimido o fallo. Se conserva el motivo en `estado_valor`.
- **No se imputa en bronze.** Una imputación vive en una tabla derivada, con
  método, versión y flag `es_imputado`. Los tipos FX imputados no entran en
  volatilidad ni spreads observados.
- **Duplicado se define por grano, no por fila idéntica.** Dos valores para la
  misma clave pueden ser revisiones. Se guardan como *vintages* y silver elige
  “último conocido a fecha X” o “último actual”, según el análisis.
- **Outlier no significa error.** Primero se comprueba unidad, signo, categoría,
  revisión y fuente. Si es plausible se conserva y se marca; no se recorta para
  que el gráfico quede bonito.

## 4. Contratos y observabilidad

Cada ejecución registra, por fuente y partición:

- `run_id`, versión del código, parámetros y rango pedido;
- URL, código HTTP, tamaño, hash e instante de ingesta;
- filas leídas/escritas/rechazadas y motivo de rechazo;
- mínimos/máximos, nulos y categorías desconocidas;
- fecha máxima efectiva, retraso de publicación y frescura;
- resultado de reconciliaciones y diferencia absoluta/relativa.

Hay tres niveles de reacción:

1. **Error:** esquema roto, payload vacío inesperado, cobertura incompleta,
   duplicado de grano, unidad desconocida o reconciliación fuera de tolerancia.
2. **Aviso:** volumen anómalo, dato provisional, retraso inusual o categoría
   nueva que puede aislarse sin perder cobertura.
3. **Métrica:** distribución, latencia y tendencia que se observan pero no
   detienen por sí solas.

Los umbrales se calculan tras perfilar historia. No se inventa “±5 %” antes de
ver la variabilidad real.

## 5. Reconciliaciones que importan

| Salida | Debe reconciliar con | Qué demuestra y qué no |
|---|---|---|
| AENA aeropuertos españoles | Total español del mismo XLSX | Detecta parser/filtro; no demuestra turismo internacional |
| IPF país × CCAA | Marginales FRONTUR | Demuestra ajuste matemático; no que el interior sea verdadero |
| Reparto emisor mensual | Total extranjero ETR 12497 | Conserva volumen; no valida país/divisa estimados |
| Pesos de destino | Total anual Eurostat seleccionado | Detecta dobles totales/filtros; no crea estacionalidad mensual |
| Transacciones sintéticas | Agregados que las generaron | Verifica conservación/muestreo; no es validación externa |
| Saldo diario | Saldo anterior + compras + reposiciones − ventas − retiradas | Detecta error contable; no optimiza la política |

Para validar de verdad el simulador se necesita además una señal no usada para
generarlo, un análisis de sensibilidad y un techo de rendimiento. Si el modelo
y el generador comparten la misma fórmula, acertar no es evidencia.

## 6. Herramientas y el aprendizaje que aporta cada una

| Herramienta | Responsabilidad | Lo que debes saber explicar |
|---|---|---|
| Python + `httpx`/`tenacity` | Descarga, timeout, reintento acotado, hash, parser | Qué errores reintentar y por qué POST/efectos laterales cambian la respuesta |
| Polars + Arrow | Transformación tipada y Parquet decimal | Expresiones, esquema, lazy/eager y por qué no usar float para dinero |
| Pandera | Contrato en los límites de entrada | Esquema no sustituye validación semántica ni reconciliación |
| DuckDB | Consulta local columnar | Particionado, poda, plan de ejecución, coste de `JOIN` y grano |
| dbt | Silver/gold, tests, documentación y linaje | `ref`, sources, materializaciones, tests genéricos/específicos y snapshots |
| Dagster | Dependencias, particiones, schedules, sensores y observabilidad | Diferencia entre código que funciona y pipeline operable/reprocesable |
| pytest + CI | Regresión y puertas automáticas | Unitario, integración, contrato de red y fixture; qué no demuestra cada uno |
| Power BI | Modelo semántico y decisión | Esquema estrella, relaciones, contexto de filtro, medidas frente a columnas |

Spark, Kafka y cloud no mejoran este volumen. Se estudian en otro proyecto con
streaming o escala porque allí resuelven un problema real; aquí serían complejidad
decorativa.

## 7. Orden de implementación seguro

1. Perfil mínimo y fixture de una fuente.
2. Contrato raw/bronze y parser que falla cerrado.
3. Pruebas unitarias y replay sin red.
4. Descarga real pequeña y manifiesto de observabilidad.
5. Escritura atómica e idempotencia de una partición.
6. Backfill corto, reconciliación y prueba de reejecución.
7. Solo entonces backfill completo, orquestación y alerta.
8. Silver/dbt antes de cruzar fuentes; gold antes de Power BI.

Este orden minimiza el coste de descubrir tarde que el fichero tenía otra hoja,
que una tabla era anual o que un HTTP 200 venía vacío.

## 8. Definición de listo antes de programar cada fuente

- [ ] Fuente primaria, licencia/condiciones y fecha de verificación enlazadas.
- [ ] Grano, periodicidad, unidad, cobertura y revisión descritos con una muestra.
- [ ] Raw, bronze y clave natural definidos.
- [ ] Nulos, símbolos, totales y duplicados perfilados.
- [ ] Reconciliación y tolerancia justificadas.
- [ ] Fixture pequeña sin datos privados y caso que debe fallar.
- [ ] Estrategia diaria, backfill, revisión y recuperación escritas.
- [ ] Dato real, estimado y sintético diferenciados en salida y dashboard.

OP-01 puede empezar cuando su snapshot y fixture queden congelados. EGATUR,
ETR/Eurostat y AENA no se implementan hasta cumplir esta lista con sus muestras.
