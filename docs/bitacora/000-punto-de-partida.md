# 000 — Punto de partida: verificar las fuentes antes de diseñar nada

> **Nota de consolidación (24-08-2026):** esta entrada conserva lo observado el
> 19-08. La interpretación de Frankfurter se corrigió después: v2 es blended por
> defecto y mezcla calendarios; no debe describirse como una serie BCE que
> simplemente arrastra el viernes. La decisión vigente está en `docs/04 §1`.

**Fecha:** 2026-08-19
**Fase:** 0 (preparación)
**Operaciones tocadas:** ninguna todavía — esto es lo que se hace *antes*
**Tiempo:** ~2 h

---

## 1. Objetivo

Comprobar, con llamadas reales, que cada fuente del proyecto existe, responde,
y tiene el **grano** y el **histórico** que el diseño asume. El objetivo no era
escribir código, era **evitar construir tres semanas sobre una suposición
falsa**.

## 2. Qué se hizo

Se llamó a cada endpoint y se leyó la documentación oficial de cada portal. Siete
fuentes, una por una, con la [checklist de
`04-fuentes §10`](../04-fuentes-de-datos.md#10-checklist-antes-de-integrar-cualquier-fuente-nueva).

Preguntas para cada una: ¿responde hoy?, ¿cuál es el grano real?, ¿cuánto
histórico hay?, ¿hay paginación?, ¿hay límites?, ¿revisa los datos?, ¿ha cambiado
la política de acceso?

## 3. Lo que salió mal ⭐

**Cuatro suposiciones del diseño inicial resultaron falsas.** Ninguna era
descabellada; todas eran plausibles. Ese es exactamente el problema.

| # | Suposición | Realidad | Cómo se descubrió | Impacto si no se detecta |
|---|---|---|---|---|
| 1 | «Frankfurter da los tipos de cambio» | La **v1 solo cubre 31 divisas** y omite las exóticas **sin dar error**. La v2 cubre 201 | Se pidió `MAD` a la v1 y volvió una respuesta correcta… sin `MAD` | El análisis de divisas exóticas —una parte central— habría quedado vacío, y probablemente nadie lo habría notado hasta el final |
| 2 | «El BCE no publica fines de semana, habrá huecos» | La consulta v2 blended devolvió fin de semana; una consulta `providers=ECB` no | Se pidió el rango 7–11 de agosto; revalidado el 24-08 con atribución de proveedor | Mezclar proveedores o imputados habría alterado la volatilidad sin dar error |
| 3 | «Dataestur da los pasajeros por aeropuerto en xlsx» | Los informes de transporte aéreo son **PDF**, vienen de **ForwardKeys** y son una **muestra**, no el tráfico total. **AENA** sí publica XLS por aeropuerto sin registro | Leyendo la página del portal y el aviso de alcance | Se habría usado una muestra de un proveedor privado como si fuera el universo. Error de fondo, no de forma |
| 4 | «FRONTUR permite repartir turistas por aeropuerto» | **No existe** ninguna fuente pública con turistas por país **y** aeropuerto. FRONTUR agrupa todo el transporte aéreo en un solo valor | Revisando las tablas de resultados de FRONTUR | **Este es el grave.** Toda la etapa 1 del simulador se apoyaba en un dato inexistente |

**Y una cosa que no salió mal pero conviene registrar:** el dataset de Eurostat
`avia_par_es` dio *timeout* en dos intentos independientes, incluso filtrando.
`avia_paoc` responde al instante con la misma API. Conclusión: no es la red ni el
servicio, es el tamaño de ese dataset concreto. **Se reclasificó de "usar por
API" a "solo por descarga masiva, y opcional".**

### Cuánto tiempo costó y qué lo habría evitado

Las cuatro se detectaron en unas dos horas. **Detectarlas en la semana 3 habría
costado rehacer el simulador entero.**

Lo que las habría evitado desde el principio: **no dar por buena ninguna fuente
sin una llamada real**. La #1 es especialmente instructiva porque la API
**devolvió un 200 y un JSON perfectamente válido** — solo que le faltaba una
divisa. Un test de "¿responde la API?" habría pasado. El que hace falta es «¿me
devolvió **todo** lo que pedí?».

### Qué se ha añadido para que no vuelva a pasar

- **Validación de cobertura**, no solo de forma: OP-01 comprueba que están todas
  las divisas del catálogo, no solo que el JSON es válido.
- **Checklist obligatoria** antes de integrar cualquier fuente nueva
  ([`04-fuentes §10`](../04-fuentes-de-datos.md#10-checklist-antes-de-integrar-cualquier-fuente-nueva)).
- **Fecha de verificación** junto a cada endpoint documentado.
- Regla de documentación: **nunca inventar un endpoint**. Un hueco declarado se
  rellena; un dato falso te hace construir sobre arena.

## 4. Decisiones

| Decisión | Alternativas descartadas | Por qué |
|---|---|---|
| Frankfurter **v2**, no v1 | v1, más simple de parsear | v1 vacía el análisis de exóticas en silencio |
| **AENA** como fuente de pasajeros | Dataestur (PDF, muestra), Eurostat `avia_par_es` (timeout) | Es la única con XLS abierto por aeropuerto |
| **IPF** para reconstruir la conjunta país × aeropuerto | (a) Reparto proporcional simple; (b) reducir el alcance a nivel CCAA | (a) desperdicia la tabla EGATUR que sí cruza CCAA×país; (b) mata el proyecto. El IPF respeta las marginales oficiales **exactamente** y solo estima la estructura interna |
| EGATUR **24746** como semilla del IPF | Semilla uniforme | Una semilla uniforme ignora que cada nacionalidad tiene su patrón territorial. Con la tabla oficial, la estructura viene de un dato |
| `avia_par_es` → opcional y por *bulk* | Insistir con la API de consulta | Dos timeouts independientes. Reintentar en bucle es el antipatrón |
| Declarar los tres supuestos del IPF en el README | Omitirlos | Un supuesto declarado es una decisión de modelado; uno oculto es un error esperando a que alguien lo encuentre |

## 5. Conceptos aplicados

- **Grano** → el fallo #4 fue, en el fondo, un error de grano: se asumió un grano
  (país × aeropuerto × mes) que ninguna fuente publica. Declarar el grano de cada
  fuente *antes* de diseñar habría hecho el hueco evidente el primer día.
- **Contrato de datos** → la validación de cobertura de #1 es un contrato: no
  basta con que la respuesta tenga la forma correcta, tiene que traer lo pedido.
- **Datos que llegan tarde** → confirmado que FRONTUR publica provisional y
  revisa **en marzo del año siguiente** (peor caso: 14 meses); de ahí la ventana
  móvil de **18 meses** de OP-02 más la recarga anual de marzo. La primera
  versión decía 12 meses y era insuficiente — corregido en la auditoría, ver
  [`17-estado-de-verificacion §5 C1`](../17-estado-de-verificacion.md#5-correcciones-aplicadas-en-esta-auditoría).
- **IPF / raking** → concepto nuevo, incorporado al proyecto. Es la técnica
  estándar para reconstruir una conjunta desde sus marginales.

## 6. Estado y pendientes

**Cubierto:**
- [x] Frankfurter verificado (v1 vs v2, fines de semana, rangos)
- [x] API del INE verificada (patrón, funciones, parámetros, paginación)
- [x] Tablas 10822, 13864 y 24746 identificadas
- [x] AENA confirmada como fuente de pasajeros (XLS, sin registro)
- [x] Dataestur reclasificada
- [x] Eurostat `avia_paoc` ✅ / `avia_par_es` 🟠
- [x] OpenSky: sin histórico para usuarios normales desde marzo de 2026
- [x] Documentación corregida en consecuencia

**Pendiente (bloquea la semana 1):**
- [ ] URLs de la API de Dataestur — [`15-preparacion §D1`](../15-preparacion.md#d1-urls-de-la-api-de-dataestur)
- [ ] Un XLS mensual de AENA de muestra — §D2
- [ ] `TABLAS_OPERACION` de FRONTUR y EGATUR — §D3
- [ ] Verificaciones B1–B5 en la máquina de destino

## 7. Para la entrevista 🎯

> «Antes de escribir una línea, verifiqué las siete fuentes con llamadas reales.
> Cuatro de mis suposiciones eran falsas. La más traicionera: la v1 de la API de
> tipos de cambio devuelve un 200 y un JSON válido, pero omite en silencio las
> divisas que no cubre — así que un test de disponibilidad habría pasado. Desde
> entonces valido **cobertura**, no solo forma.
>
> Y la más importante: descubrí que la tabla que necesitaba —turistas por país y
> aeropuerto— no existe publicada. En vez de inventármela o recortar el proyecto,
> la reconstruí con IPF, anclando en las marginales oficiales del INE y usando la
> tabla de gasto por comunidad y país como semilla. Las marginales cuadran por
> construcción; lo estimado es la estructura interna, y los tres supuestos están
> declarados en el README.»

---

Siguiente entrada: [`001-validacion-ejecutable-del-diseno.md`](001-validacion-ejecutable-del-diseno.md).
