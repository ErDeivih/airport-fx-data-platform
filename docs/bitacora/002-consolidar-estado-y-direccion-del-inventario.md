# 002 — Consolidar el estado y la dirección del inventario

**Fecha:** 2026-08-24

**Fase:** 0

**Operaciones tocadas:** OP-01, OP-02, OP-03, OP-06, OP-20, OP-30–51

## 1. Objetivo

Contrastar todo lo documentado con los archivos que existen, verificar las
afirmaciones sensibles y dejar un único punto de arranque antes de implementar.

## 2. Qué se hizo

- Se separó diseño futuro de implementación real en
  [`ESTADO-DEL-PROYECTO.md`](../../ESTADO-DEL-PROYECTO.md).
- Se unificó la numeración 00–19 y el itinerario profesional.
- Se corrigieron Frankfurter v2, procedencia de tipos, métricas de servicio,
  alcance de series, corpus legal e IPF.
- Se añadió ETR/FAMILITUR y un contrato bidireccional de inventario a visión,
  arquitectura, fuentes, modelo, simulador, forecasting, Power BI y operaciones.
- Se añadió un validador local que impide reintroducir varias contradicciones.

## 3. Lo que salió mal ⭐

| Problema | Síntoma | Causa real | Solución |
|---|---|---|---|
| El informe externo decía que había paquete, tests y 29 documentos | En la carpeta solo había Markdown y una prueba de diseño | El ZIP descrito nunca se aplicó aquí | Inventario basado en disco; nada se da por entregado sin evidencia local |
| FRONTUR se usaba como “demanda” de moneda extranjera | Los totales podían cuadrar y el stock moverse al revés | Se mezcló perspectiva del viajero con perspectiva de la oficina | `COMPRA_DIVISA` y `VENTA_DIVISA` explícitas; ETR/FAMILITUR ancla las ventas |
| Frankfurter v2 se describía como BCE y con arrastre de fin de semana | EUR/GBP mezclaba 74 proveedores, fechas separadas por dos semanas y tasas con ~6 % de rango | Se interpretó el agregador como una fuente económica única | ECB cuando cubre; proveedor único aprobado por exótica; blended solo fallback de valoración |
| p90, fill rate y probabilidad sin ruptura se trataban como equivalentes | Un KPI podía parecer cumplido sin estarlo | Tres conceptos distintos compartían etiqueta | Métricas separadas y política elegida por coste/servicio medido |

La lección común es que todos eran **fallos silenciosos**: ninguna API, consulta
o modelo tenía por qué lanzar una excepción.

## 4. Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Estado derivado de artefactos visibles | Confiar en el resumen de otra ejecución | La evidencia reproducible manda sobre la narración |
| Dos flujos brutos y saldo reconciliado | Una demanda neta diaria | El neto pierde orden temporal y puede ocultar rupturas |
| ETR/FAMILITUR como fuente núcleo | Inferir viajeros emisores desde FRONTUR | FRONTUR mide turismo receptor: es el sentido contrario |
| Newsvendor como baseline | Presentarlo como política final universal | No modela entradas aleatorias, plazos ni secuencia intradiaria |

## 5. Conceptos aplicados

- **Grano y semántica** → una columna puede tener el tipo correcto y representar
  el fenómeno equivocado; el contrato define perspectiva y dirección.
- **Linaje** → el proveedor del tipo de cambio y la versión del agregado viajan
  con el dato para explicar cambios posteriores.
- **Reconciliación** → se comprueban por separado compras, ventas y ecuación de
  saldo; cuadrar solo el neto no demuestra que los componentes sean correctos.
- **Observabilidad** → los fallos conocidos se convierten en validaciones
  automáticas, no quedan únicamente como advertencias de texto.

## 6. Estado y pendientes

**Cubierto:** documentación local coherente; prueba de diseño 23/23; inventario
real documentado; fuente emisora incorporada al contrato.

**Pendiente:** crear el entorno y el paquete; descubrir ids/variables exactos de
INE; obtener una muestra AENA; implementar y probar OP-01.

## 7. Para la entrevista 🎯

> «En una auditoría previa al código detecté que estábamos usando turismo
> receptor como demanda de venta de divisa. El pipeline habría funcionado y los
> agregados podían cuadrar, pero el inventario se movería al revés. Separé
> compras y ventas desde la perspectiva de la oficina, incorporé turismo emisor
> y convertí la decisión en contratos y tests de documentación.»
