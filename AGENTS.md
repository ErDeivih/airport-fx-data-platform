# Instrucciones de trabajo para asistentes y agentes

Este es un proyecto de aprendizaje con prioridad en Data Engineering. El
objetivo no es producir mucho código deprisa: es que cada cambio sea correcto,
reproducible y comprensible para una persona que está aprendiendo.

## Fuente de verdad y orden de lectura

1. Lee `ESTADO-DEL-PROYECTO.md` para conocer el estado real.
2. Lee la operación afectada en `docs/16-catalogo-operaciones.md`.
3. Lee el contrato correspondiente en `docs/04-fuentes-de-datos.md`,
   `docs/05-modelo-de-datos.md` o `docs/06-simulador.md`.
4. Sigue `docs/13-convenciones.md` para código, pruebas y Git.
5. Lee `docs/22-contrato-guia-aprendizaje.md`: la guía interactiva es parte de
   la entrega, no una tarea posterior.
6. Si contrato y código divergen, no elijas en silencio: corrige ambos en el
   mismo cambio o documenta el conflicto.

`ESTADO-DEL-PROYECTO.md` describe lo que existe. Los demás documentos pueden
describir artefactos futuros. Nunca presentes un stub, una spec o un resultado
simulado como implementación terminada.

## Cómo debe hacerse cada cambio

- Una tarea debe tener alcance, archivos permitidos y criterio de aceptación.
- Antes de programar, explica en lenguaje sencillo qué problema resuelve, por
  qué se usa esa técnica y qué alternativa razonable se descarta.
- Los comentarios explican decisiones, invariantes y trampas; no traducen línea
  a línea el código.
- Añade o actualiza pruebas para el comportamiento, incluidos casos límite y
  fallos silenciosos.
- Ejecuta la verificación más pequeña relevante y después la batería completa
  disponible. Un fallo nunca se describe como éxito.
- Actualiza documentación y bitácora cuando cambie un contrato, una decisión,
  una fuente o un supuesto.
- En el mismo cambio, actualiza `learning-site/app/learning-data.ts` y
  `learning-site/content/manifest.json` cuando cambie una operación, fuente,
  capa, herramienta, algoritmo o resultado. Incluye al menos un fallo que no
  daría error, su defensa, la evidencia y un checkpoint. Si no aplica, deja una
  justificación `guía: no aplica` en la bitácora.

## Datos, evidencia y afirmaciones

- Diferencia siempre dato real, estimado y sintético.
- No inventes endpoints, identificadores de tabla, columnas, cifras, artículos
  legales, licencias ni resultados de modelos.
- Toda afirmación dependiente del tiempo se verifica contra una fuente primaria
  y se registra con fecha. Un resultado de API es evidencia fechada, no una
  verdad permanente.
- Bronze conserva procedencia, fecha de ingesta, hash y versión del pipeline.
- No uses datos futuros en features, calibración ni evaluación.
- Ningún número del README se rellena hasta obtenerlo del pipeline real y
  reproducible.

## Seguridad, coste y control humano

- No leas ni envíes `.env`, credenciales, datos privados o contenido de `data/`
  a un modelo externo salvo autorización explícita y alcance preciso.
- **Autorización permanente del propietario (2026-08-25):** los asistentes
  pueden ejecutar el flujo Git ordinario de este repositorio sin pedir permiso
  en cada ocasión: `status`, `diff`, `add`, `commit`, `fetch`, `pull`, creación
  de ramas de trabajo y `push` no forzado al remoto
  `https://github.com/ErDeivih/airport-fx-data-platform.git`. Cada commit debe
  corresponder a trabajo solicitado, dejar las puertas relevantes verdes y no
  incluir secretos ni artefactos ignorados.
- La autorización anterior **no** incluye operaciones destructivas o de
  reescritura: `push --force`, `reset --hard`, rebase de historia publicada,
  borrado de ramas/remotos/tags, cambios de visibilidad, releases, merges de PR
  o modificación de protecciones. Estas requieren autorización específica.
- Despliegues, compras, recargas de saldo, instalaciones globales y otras
  acciones externas siguen requiriendo autorización.
- No borres datos o artefactos materiales sin confirmar objetivo y posibilidad
  de recuperación.
- Los agentes trabajan por defecto con lectura o parches locales acotados. La
  escritura autónoma del arnés empieza deshabilitada.
- Los límites y el protocolo detallado del arnés están en
  `docs/19-arnes-de-agentes-y-deepseek.md`. Este archivo manda si hubiera una
  contradicción de permisos.

## Puertas de calidad

Cuando existan los artefactos correspondientes, el cambio debe dejar verdes:

```text
ruff check .
ruff format --check .
pytest -q
python scripts/validar_diseno.py
python scripts/validar_documentacion.py
python scripts/validar_guia.py
python scripts/preflight.py
cd learning-site && npm run lint && npm run build
dbt build
```

No ejecutes comandos de herramientas que aún no estén instaladas y no afirmes
que una comprobación pasó si el artefacto o la dependencia no existen.

## Prioridad actual

La única tarea de implementación autorizada al comenzar es la Fase 1, empezando
por OP-01 (Frankfurter). AML, RAG, cloud y el arnés de agentes son extensiones;
no deben retrasar el pipeline mínimo publicable.
