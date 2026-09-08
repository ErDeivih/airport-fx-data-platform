# Bitácora de desarrollo

> El registro de **cómo se construye** el proyecto, no de qué hace. La
> documentación de `docs/` describe el estado final; la bitácora describe el
> camino: qué se intentó, qué falló, qué se decidió y por qué.

## Para qué sirve

**Para aprender.** La diferencia entre leer una arquitectura terminada y ver cómo
se llega a ella es enorme. El código final nunca enseña los tres caminos que se
descartaron, ni por qué. La bitácora sí.

**Y para la entrevista.** «Cuéntame un problema técnico que te encontraste y cómo
lo resolviste» es una pregunta casi garantizada. Una bitácora con 20 entradas es
un banco de respuestas concretas, con detalle real, en vez de un recuerdo vago.

## Estructura

```
docs/bitacora/
├── README.md              ← esto
├── PLANTILLA.md           ← copiar para cada entrada nueva
├── 000-punto-de-partida.md
├── 001-....md
└── ...
```

Una entrada por **sesión de trabajo con contenido**, no por día. Si en una tarde
solo has renombrado ficheros, no hay entrada.

## Convención de nombres

```
NNN-verbo-y-objeto.md

001-ingesta-frankfurter.md
002-paginacion-del-ine.md
003-parsear-el-xls-de-aena.md
```

## Qué va en cada entrada

La plantilla completa está en [`PLANTILLA.md`](PLANTILLA.md). El esqueleto:

1. **Objetivo** — qué se quería conseguir
2. **Qué se hizo** — el desarrollo, con el código relevante
3. **Lo que salió mal** — la sección más valiosa. **No se omite nunca**
4. **Decisiones** — qué se eligió, frente a qué alternativas, y por qué
5. **Conceptos aplicados** — enlaces a `01-conceptos-fundamentales.md`
6. **Qué queda pendiente**

> ⚠️ **La sección 3 es obligatoria y es la que más cuesta escribir.** La tentación
> es contar el camino limpio y omitir las dos horas perdidas con un error de
> codificación. Justo eso es lo que hay que escribir: es donde está el
> aprendizaje, y es lo que se cuenta en una entrevista.

---

## Convención de comentado del código

El código de este proyecto se comenta pensando en alguien que lo lee para
aprender. Tres niveles:

### Nivel 1 — Cabecera de módulo: el porqué del fichero

```python
"""Ingesta de tipos de cambio desde Frankfurter v2.

POR QUÉ v2 Y NO v1
------------------
v1 solo expone las ~31 divisas de referencia del BCE. Si pides MAD o ARS,
la API NO da error: simplemente las omite de la respuesta. Como este
proyecto necesita divisas exóticas, usar v1 vaciaría medio análisis sin
que nada fallase. Ver docs/04-fuentes-de-datos.md §1.

FORMA DE LA RESPUESTA
---------------------
v2 devuelve un array plano [{date, base, quote, rate}, ...], que ya es
formato largo y se escribe a parquet sin pivotar. v1 devolvía un dict
anidado. Si algún día alguien "moderniza" esto a v1, el parser peta.

IDEMPOTENCIA
------------
Se escribe una partición por fecha con rename atómico. Reejecutar un día
reescribe esa partición y nada más. Ver docs/01-conceptos §1.
"""
```

### Nivel 2 — Comentarios de decisión, no de traducción

```python
# ❌ Comentario inútil: traduce el código a español
# Recorremos las divisas
for divisa in divisas:

# ✅ Comentario útil: explica una decisión que no se deduce del código
# Pedimos TODAS las divisas del catálogo en una sola llamada en vez de una
# por divisa: la API limita por abuso y 40 llamadas por día multiplicadas
# por 2.500 días de backfill serían 100.000 peticiones.
respuesta = cliente.get(url, params={"quotes": ",".join(catalogo)})
```

**La regla:** un comentario que se puede borrar sin perder información, sobra.
Un comentario que evita que alguien "simplifique" el código y lo rompa, es oro.

### Nivel 3 — Marcadores de aprendizaje

```python
# APRENDIZAJE: no mezclar proveedores ni usar valores imputados para volatilidad.
# Calcular volatilidad sobre días naturales mete ceros artificiales y
# subestima el riesgo real de la divisa. Por eso el filtro de días hábiles.

# TRAMPA: el INE pagina a 500 filas SIN AVISAR. Si no compruebas el total
# esperado, te quedas con 500 filas y crees que están todas.

# DECISIÓN: modelos `table` y no `incremental`. Con este volumen recalcular
# todo tarda segundos, y así la idempotencia es gratis en vez de ser algo
# que hay que mantener con cuidado.
```

Estos marcadores son **buscables**: `grep -rn "APRENDIZAJE" src/` te da un
resumen de todo lo aprendido, y es material directo para el post de LinkedIn.

### Nivel 4 — Docstrings con contrato

```python
def ajustar_ipf(
    semilla: np.ndarray,
    marginal_filas: np.ndarray,
    marginal_columnas: np.ndarray,
    *,
    max_iter: int = 50,
    tol: float = 1e-4,
) -> tuple[np.ndarray, int]:
    """Ajusta una matriz a sus marginales por Iterative Proportional Fitting.

    Alterna entre escalar filas y escalar columnas hasta que ambas marginales
    se cumplen simultáneamente. Es el método estándar para reconstruir una
    tabla de contingencia cuando conoces sus totales por fila y por columna
    pero no la conjunta.

    Args:
        semilla: matriz (n_filas, n_cols) con la ESTRUCTURA inicial. Solo
            importan las proporciones relativas, no la escala. Los ceros son
            estructurales: una celda a cero nunca recibirá masa.
        marginal_filas: totales por fila que hay que cumplir.
        marginal_columnas: totales por columna que hay que cumplir.
        max_iter: tope de iteraciones antes de rendirse.
        tol: error relativo máximo admitido en las marginales.

    Returns:
        (matriz ajustada, nº de iteraciones empleadas)

    Raises:
        ValueError: si las marginales no suman lo mismo (± tol). NO se
            reescalan aquí en silencio: el reescalado es una decisión que
            debe tomar y registrar quien llama. Ver docs/16 OP-20.

    Nota:
        Converge siempre que las marginales sean consistentes y la semilla
        tenga masa donde el resultado deba tenerla.
    """
```

> 💡 **Fíjate en `Raises`.** Documentar que la función **no** arregla las
> marginales en silencio es tan importante como documentar lo que hace. Los bugs
> de datos más caros vienen de funciones que "arreglan" cosas por su cuenta.

---

## Índice de entradas

| # | Entrada | Fase | Fecha |
|---|---|---|---|
| 000 | [Punto de partida: verificación de fuentes](000-punto-de-partida.md) | 0 | 2026-08-19 |
| 001 | [Validar el diseño ejecutándolo](001-validacion-ejecutable-del-diseno.md) | 0 | 2026-08-19 |
| 002 | [Consolidar estado y dirección del inventario](002-consolidar-estado-y-direccion-del-inventario.md) | 0 | 2026-08-24 |
| 003 | [Crear el guardián de OP-01](003-crear-el-guardian-de-op01.md) | 1 | 2026-08-24 |
| 004 | [Fijar procedencia y fecha efectiva de OP-01](004-fijar-procedencia-y-fecha-efectiva.md) | 1 | 2026-08-25 |
| 005 | [Integrar cadena, CI y escritura atómica](005-integrar-cadena-ci-y-escritura-atomica.md) | 1 | 2026-08-25 |
| 006 | [Cerrar la auditoría: dos modos, días hábiles y un plan realista](006-cerrar-la-auditoria.md) | 1 | 2026-08-27 |
| 007 | [Revalidar granos y cerrar la limpieza](007-revalidar-granos-y-limpieza.md) | 1 | 2026-09-05 |
| 008 | [Preparar la operación antes de descargar](008-preparar-la-operacion.md) | 1 | 2026-09-08 |
| 009 | [Construir la guía interactiva](009-construir-guia-interactiva.md) | 1 | 2026-09-08 |

*(se va rellenando)*

> ⚠️ **Este índice se relee.** Llegó a tener la entrada 004 duplicada durante
> varias sesiones sin que nadie lo notara, que es la señal de que la bitácora se
> estaba escribiendo sin volver a mirarla. Añadir la fila es parte de cerrar la
> entrada, no un trámite posterior.
