# NNN — Título en imperativo

**Fecha:** AAAA-MM-DD
**Fase:** N
**Operaciones tocadas:** OP-XX, OP-YY
**Tiempo:** ~Xh  ← **obligatorio, sin excepción**

> ⚠️ **El campo `Tiempo` no es decorativo y es el primero que se cae.**
> Las entradas 002 a 005 lo perdieron, y con él la única forma de saber que el
> roadmap iba a tres veces su estimación. Se anota siempre, aunque sea a ojo:
> «~2 h» vale; dejarlo en blanco, no.

---

## 1. Objetivo

Qué se quería conseguir en esta sesión, en dos o tres frases. Si el objetivo
cambió a mitad, dilo aquí y explica por qué.

## 2. Qué se hizo

El desarrollo. Incluye los fragmentos de código relevantes con su explicación,
no el fichero entero (para eso está el repo).

```python
# el trozo que importa
```

## 3. Lo que salió mal ⭐

**Sección obligatoria.** Si no salió nada mal, escribe «nada» — pero piénsalo dos
veces, porque casi siempre hay algo.

| Problema | Síntoma | Causa real | Solución |
|---|---|---|---|
| | | | |

Para cada uno, si aplica:
- **Cuánto tiempo costó**
- **Qué señal habría permitido detectarlo antes**
- **Qué se ha añadido para que no vuelva a pasar** (test, validación, comentario)

## 4. Decisiones

| Decisión | Alternativas descartadas | Por qué |
|---|---|---|
| | | |

## 5. Conceptos aplicados

Enlaces a [`01-conceptos-fundamentales.md`](../01-conceptos-fundamentales.md),
con **una frase propia** de cómo se ha aplicado aquí. No copies la definición: si
no eres capaz de reformularla con tus palabras, no la has entendido todavía.

- **Concepto** → cómo se ha usado en esta sesión

## 6. Estado y pendientes

**Criterios de "hecho" cubiertos:**
- [x] …
- [ ] …

**Pendiente:**
- …

## 7. Para la entrevista 🎯

La versión de 30 segundos de lo más interesante de esta sesión. Escríbela
mientras lo tienes fresco: dentro de tres meses no te acordarás del detalle que
lo hacía interesante.

> «...»

---

## 8. Al cerrar un ciclo del roadmap (solo en esas entradas)

- [ ] Autoevaluación de [`01-conceptos-fundamentales.md`](../01-conceptos-fundamentales.md#autoevaluación)
      respondida por escrito, sin mirar, **más una pregunta nueva por cada ADR nuevo**
- [ ] `git grep -n "APRENDIZAJE\|TRAMPA\|DECISIÓN" src/` pegado aquí: es el
      resumen de lo aprendido que ya has ido dejando en el código
- [ ] Horas reales del ciclo frente a las previstas. **Si superan 1,5×, se recorta
      el alcance del ciclo siguiente antes de empezarlo**
- [ ] Dos minutos de audio diciendo la sección «Para la entrevista» sin leerla
