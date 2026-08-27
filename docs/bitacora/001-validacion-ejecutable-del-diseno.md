# 001 — Validar el diseño ejecutándolo, no leyéndolo

> **Nota de consolidación (24-08-2026):** V5 y el criterio relativo del IPF se
> reforzaron y se reejecutaron en un entorno efímero: 23/23. Se repetirán en el
> entorno bloqueado de la Fase 1.

**Fecha:** 2026-08-19
**Fase:** 0 (preparación)
**Operaciones tocadas:** OP-01, OP-20 (prototipos), más los supuestos de las fases 4 y 5
**Tiempo:** ~1 h

---

## 1. Objetivo

Tras dos auditorías documentales, quedaba una pregunta sin responder: **la
documentación es coherente, pero ¿funciona?** Afirmaba muchas cosas —que la
ingesta es idempotente, que el IPF converge, que DuckDB poda particiones, que el
cuantil bate a la media— y ninguna estaba **probada**.

El objetivo: escribir un script que ejecute las partes más arriesgadas del
diseño y falle si algo no se sostiene. Antes de construir tres semanas encima.

## 2. Qué se hizo

`scripts/validar_diseno.py`: **23 comprobaciones** sobre seis áreas.

| Bloque | Qué prueba |
|---|---|
| **V1** | Ingesta idempotente con escritura atómica (OP-01) |
| **V2** | Particionado Hive y poda de particiones en DuckDB |
| **V3** | El IPF converge y respeta las marginales (OP-20) |
| **V4** | Newsvendor: el cuantil bate a la media |
| **V5** | Sesgo al usar valores rellenados en volatilidad |
| **V6** | Reproducibilidad de la aleatoriedad |

El patrón clave de V1: se ingiere cinco días, se cuenta, **se reejecuta todo
tres veces más** y se vuelve a contar. Es literalmente lo que hace la ventana
móvil de 18 meses cada día.

```python
def escribir_atomico(df: pl.DataFrame, destino: Path) -> None:
    """Escribe a un temporal y renombra. El rename es atómico en el mismo FS.

    POR QUÉ: si el proceso muere entre el borrado y la escritura, la partición
    quedaría vacía o a medias. Con este patrón, o es la vieja completa o es la
    nueva completa. Nunca un estado intermedio.
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    df.write_parquet(tmp)
    tmp.replace(destino)   # atómico
```

Y el IPF, que es el corazón del proyecto y resultó ser **20 líneas**:

```python
for it in range(1, max_iter + 1):
    M *= (marg_filas / M.sum(1))[:, None]     # cuadra las filas
    M *= (marg_cols  / M.sum(0))[None, :]     # cuadra las columnas
    if error < tol:
        return M, it
```

## 3. Lo que salió mal ⭐

**Nada falló: 23 de 23.** Pero la ejecución reveló tres cosas que la
documentación no decía, y una de ellas es un parámetro de modelado escondido.

| Hallazgo | Detalle | Consecuencia |
|---|---|---|
| **El *smoothing* es un parámetro, no un épsilon** | Al sustituir una celda suprimida por `mínimo × 0,01`, acabó recibiendo **0,2 turistas al mes**. Es decir: un smoothing mal elegido **equivale a dejar el cero** y no arregla nada | Documentado: usar **la mitad del umbral de publicación** del INE, con análisis de sensibilidad |
| **En la simulación, el relleno redujo la volatilidad ~16 %** | Demuestra el mecanismo, no una constante de Frankfurter o del mercado | No usar imputados; conservar proveedor y calendario |
| **Pedir la media da 61,8 % de probabilidad sin ruptura** | Con `p/h = 9`, el cuantil 0,90 cuesta un **37,4 % menos** que la media en el escenario, y el óptimo empírico coincide con el teórico dentro del 0,2 % | No confundir con fill rate; tabla en `08-forecasting §2` |

**Y una confirmación incómoda pero útil:** el test del cero estructural pasó
*porque el cero bloquea la celda*, exactamente como advertía el documento. Ver
que ocurre de verdad es distinto de leer que puede ocurrir.

### Qué habría pasado sin este script

Nada, durante semanas. Los tres hallazgos son del tipo que no rompe nada: el
pipeline habría corrido, el IPF habría convergido y el forecast habría dado un
número. Simplemente algunas celdas habrían valido cero sin motivo y el riesgo de
divisa habría estado infravalorado un 16 %.

## 4. Decisiones

| Decisión | Alternativas descartadas | Por qué |
|---|---|---|
| Payload determinista en vez de llamada real a la API | Llamar a Frankfurter en cada ejecución | La validación debe ser **reproducible** y no depender de la red. La *forma* del payload sí está verificada contra la API real |
| El script sale con código ≠ 0 si algo falla | Imprimir avisos | Así se puede meter en la CI sin tocar nada |
| Conservar el script en el repo | Borrarlo tras usarlo | Es **evidencia**, y se re-ejecuta cuando cambie una dependencia |
| Tolerancia del IPF a 1e-4 | Más estricta | 0,01 % sobre 9 millones de turistas son 900 personas: irrelevante frente al error muestral de la propia encuesta |

## 5. Conceptos aplicados

- **Idempotencia** → probada de verdad, no asumida: cuatro pasadas, mismo
  recuento, cero duplicados.
- **Escritura atómica** → comprobado que no quedan ficheros `.tmp` huérfanos.
- **Particionado Hive** → DuckDB infiere la columna `fecha` del nombre de la
  carpeta sin que se lo digas. Es el mismo mecanismo de Athena.
- **IPF** → de concepto leído a código de 20 líneas que converge en 7
  iteraciones.
- **Newsvendor** → deja de ser una fórmula bonita y pasa a ser un ahorro del
  37 % medido.
- **Reproducibilidad** → semilla derivada de la fecha: regenerar un día no altera
  los demás. Con `np.random.seed()` global esto fallaría.

## 6. Estado y pendientes

**Cubierto:**
- [x] Las seis afirmaciones de riesgo del diseño, ejecutadas y verdes
- [x] Tres números concretos incorporados a la documentación
- [x] El script queda en el repo como evidencia y como test de regresión

**Pendiente:**
- [ ] Sustituir el payload determinista por la llamada real cuando esté el
      módulo de ingesta (el contrato ya está probado)
- [ ] Re-ejecutarlo con las versiones definitivas del `pyproject`
- [ ] Meterlo en `ci.yml`

## 7. Para la entrevista 🎯

> «Antes de construir el proyecto escribí un script que ejecutaba las cinco
> afirmaciones de las que dependía el diseño: idempotencia, convergencia del
> IPF, poda de particiones, la ventaja del cuantil sobre la media y la
> reproducibilidad. Pasaron las 23 comprobaciones, pero la ejecución sacó a la
> luz un parámetro que yo tenía como detalle de implementación: la constante de
> *smoothing* de las celdas suprimidas por secreto estadístico. Con el valor que
> había puesto, esas celdas recibían 0,2 turistas al mes; es decir, seguían
> siendo cero en la práctica. Ahí entendí que era una decisión de modelado y no
> un épsilon, y la documenté como tal con su análisis de sensibilidad.»

---

Siguiente entrada: [`002-consolidar-estado-y-direccion-del-inventario.md`](002-consolidar-estado-y-direccion-del-inventario.md).
