# 006 — Cerrar la auditoría: dos modos, días hábiles y un plan realista

**Fecha:** 2026-08-27
**Fase:** 1
**Operaciones tocadas:** OP-01, OP-12 (nueva), OP-20 (adelantada)
**Tiempo:** ~4 h  ← **obligatorio, sin excepción**

---

## 1. Objetivo

Aplicar los hallazgos de una auditoría completa del repositorio: la del contrato
técnico y la del proyecto como itinerario de aprendizaje. Tres frentes: cerrar las
decisiones que bloqueaban OP-01, corregir lo que los documentos didácticos
enseñaban mal, y ajustar el roadmap a un calendario que no se sabe falso de
antemano.

## 2. Qué se hizo

**El guardián valida en dos modos.** OP-01 tiene dos formas de petición —un día y
un rango— y el guardián solo entendía la primera:

```python
# Antes: la clave de unicidad era la divisa, siempre.
duplicadas = [c for c, n in Counter(recibidas).items() if n > 1]
# Una respuesta de rango trae cada divisa una vez por día → "duplicadas".
```

Ahora el modo es un parámetro explícito y la clave de unicidad depende de él:
`divisa` en diario, `(fecha_efectiva, divisa)` en backfill. Y la cobertura en
backfill se exige **por cada día publicado**, que es donde estaba el fallo
silencioso que importa: un día que llega incompleto entre días completos.

**La frescura se mide en días hábiles del proveedor.** Se añadió
`dias_habiles_entre()` y `fin_de_semana` por proveedor en el catálogo, porque el
BCE y el Banco Central de Egipto no descansan los mismos días.

**Lo demás:** `fsync` del directorio padre tras publicar; estados y claves del
YAML con vocabulario cerrado; `decimales` del yen llegando de verdad a la
política; `mypy --strict` como puerta; `validar_diseno.py` importando `fx.io` en
vez de reimplementarla; dos puertas nuevas en el validador de documentación; y la
reescritura del roadmap con una rebanada vertical publicable en la semana 3.

## 3. Lo que salió mal ⭐

| Problema | Síntoma | Causa real | Solución |
|---|---|---|---|
| El guardián no soportaba el modo que el propio OP-01 exige | Ninguno: 47 tests en verde | Se probó a fondo el modo diario y nunca se ejecutó un rango | `modo` explícito, clave `(fecha_efectiva, divisa)` y 8 tests nuevos |
| Frescura en días naturales | Ninguno todavía | Se tradujo «días hábiles» del documento a «naturales» en el código, y nadie comparó | Días hábiles con calendario por proveedor; el puente ya no es un dato rancio |
| `estado: approved` excluía la divisa en silencio | Ninguno; el backfill saldría corto | Comparación con una cadena exacta y un `continue` sin log | Vocabulario cerrado de estados; cualquier otro valor aborta |
| `docs/01` enseñaba un `escribir_atomico` roto | Ninguno: es prosa, no se ejecuta | El ejemplo se escribió antes que el código y nunca se volvió a mirar | El documento remite a `src/fx/io.py` y explica los cinco límites de `os.replace` |
| `dim_fecha` con festivos por CCAA | Ninguno todavía | El documento didáctico contradecía al de modelo, que ya tenía la respuesta | Tablas puente, con el motivo escrito |
| Las entradas 002–005 perdieron el campo `Tiempo` | El roadmap parecía ir bien | Nadie relee la plantilla | Campo marcado como innegociable y checklist de cierre de ciclo |

**Cuánto tiempo costó:** cuatro horas de correcciones. Detectarlo en el mes tres,
con el cliente HTTP y 30 tests construidos encima del modo equivocado, habría
costado rehacer el guardián y sus fixtures.

**Qué señal habría permitido detectarlo antes:** ninguna de las puertas comparaba
un documento con el código. Todas comprobaban texto contra texto o código contra
código. La divergencia entre `config/fx_sources.yml` y `docs/04` llevaba días.

**Qué se ha añadido para que no vuelva a pasar:**
- `comprobar_config_documentada()`: lee las claves reales del YAML y exige que
  `docs/04` las nombre.
- `comprobar_stack_real()`: impide que `docs/03` presente como instalado un
  paquete que no está en `pyproject.toml`.
- `mypy --strict` en CI: sin comprobador, un *type hint* es un comentario.
- `tests/fixtures/frankfurter/README.md`: cada fixture declara si es una respuesta
  capturada o un caso construido a mano.

## 4. Decisiones

| Decisión | Alternativas descartadas | Por qué |
|---|---|---|
| Dos modos de validación (ADR-014) | Un único modo de rango; o backfill día a día | El modo de rango solo pierde la comprobación de frescura, que es la que detecta que una fuente dejó de publicar; el día a día son ~2.500 peticiones evitables |
| Frescura en días hábiles del proveedor | Naturales con un límite mayor | Un límite mayor esconde el problema en vez de medir lo que importa: cuántas publicaciones se han perdido |
| Festivos del proveedor **no** modelados, con margen declarado | Calcular TARGET y los festivos islámicos | El margen de 3–4 días hábiles cubre Semana Santa y Navidad sin un calendario que hoy no se puede verificar. La limitación queda escrita en el código y en el catálogo |
| Una partición = un fichero (ADR-012) | Adoptar Delta o Iceberg | A este volumen añaden dependencias sin resolver ningún problema que tengamos. Pero la restricción se declara: es lo que permite publicar con un renombrado |
| Rebanada vertical publicable antes del Ciclo 1 | Seguir el orden por dependencias | El orden topológico dejaba seis meses sin nada que enseñar, que es donde muere un proyecto de portfolio |
| Ciclo 1 con tres fuentes, no seis | Mantener las seis | Las fuentes 4–6 enseñan lo mismo que las tres primeras y meten trabajo manual bloqueante en el camino crítico |
| Simulador partido: determinista → publicar → estocástico | Un solo bloque de tres semanas | Convierte el mayor riesgo del plan en dos bloques con una publicación en medio |
| Mantener las extensiones B y C | Declararlas fuera de alcance | Decisión del propietario. Se corrigen sus estimaciones y sus tres errores de diseño, pero siguen en el plan |

## 5. Conceptos aplicados

- **Idempotencia vs. determinismo** → reejecutar el backfill deja el mismo estado;
  reejecutarlo cuando el INE ha revisado deja uno nuevo, y eso no es perder
  idempotencia sino perseguir a la fuente a propósito.
- **Atomicidad y durabilidad** → publicar el nombre de golpe y que ese nombre
  sobreviva a un corte son dos promesas distintas: la segunda necesita un `fsync`
  del directorio, que faltaba.
- **Grano** → un festivo autonómico no es un hecho del día, es un hecho del día
  *y* de la comunidad; meterlo en el calendario obligaba a repetir el calendario
  diecisiete veces.
- **Fallo silencioso** → los que sobreviven no son los que revientan, son los que
  devuelven un número plausible. Un `estado` mal escrito y una respuesta de rango
  rechazada por «duplicados» son la misma clase de bicho.
- **Contrato de datos** → un YAML donde caben claves que nadie lee no es un
  contrato: es una lista de deseos.

Ver [`01-conceptos-fundamentales.md`](../01-conceptos-fundamentales.md).

## 6. Estado y pendientes

**Criterios de "hecho" cubiertos:**
- [x] Catálogo explícito y versionado, con vocabulario cerrado de estados
- [x] Cobertura exigida por día en backfill
- [x] Frescura en días hábiles y solo en modo diario
- [x] Blended cerrado mientras no tenga validador propio
- [x] Interrupción sin partición parcialmente visible, con durabilidad del nombre
- [x] Tests unitarios sin red (65) y tipos comprobados

**Pendiente:**
- Snapshot de `/v2/providers`, cliente HTTP, esquema Pandera y escritura de bronze
- Recapturar las fixtures con URL y hash
- Perfilar el calendario de EGP/CBE
- Modelar los festivos del proveedor cuando haya una fuente verificable

## 7. Para la entrevista 🎯

> «Tenía cuarenta y siete tests en verde sobre un guardián de ingesta que no podía
> validar el modo que el propio contrato exige. La ingesta diaria pide un día; el
> backfill pide un rango, y en un rango cada divisa aparece una vez por día
> publicado: mi validador las rechazaba como duplicadas y descartaba como "dato
> rancio" todo lo anterior a cuatro días. Nada fallaba, porque el rango no se había
> ejecutado nunca. Lo arreglé con un modo explícito y la clave de unicidad
> `(fecha_efectiva, divisa)`, y de paso metí la comprobación que de verdad importa:
> en un rango, la cobertura se exige por cada día publicado, porque el fallo que te
> hunde no es el día que falta entero, es el que llega incompleto entre días
> completos.»

---

Siguiente entrada: la que cierre el snapshot de proveedores y el cliente HTTP.
