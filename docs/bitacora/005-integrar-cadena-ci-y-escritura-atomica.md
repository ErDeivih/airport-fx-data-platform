# 005 — Integrar la cadena, CI y escritura atómica

**Fecha:** 2026-08-25

**Fase:** 1

**Operaciones tocadas:** OP-01 y puertas transversales

## 1. Objetivo

Revisar la entrega externa contra el repositorio real y cerrar tres huecos: el
contrato entre normalizador y política, la verificación automática tras cada
push y la primitiva de persistencia segura previa al cliente HTTP.

## 2. Qué se aceptó y qué se corrigió

| Propuesta | Decisión |
|---|---|
| Test de integración con cuatro fixtures | Aceptado y reforzado con versión, fechas, antigüedad y `es_blended` |
| Workflow de GitHub Actions | Reescrito: faltaban dependencias de la prueba numérica y las versiones eran antiguas/móviles |
| `io.py` “perdido” | No estaba en la entrega ni en los ZIP disponibles; se implementó de nuevo sin fingir restauración |
| IPF y documentos 20/21 | No entregados; no se recrean a ciegas ni bloquean el siguiente incremento de OP-01 |
| Docker “semana 1, no opcional” | Rechazado: la arquitectura vigente lo declara opcional para LocalStack/Ollama |

## 3. Conceptos aplicados

- **Test de integración:** comprueba que dos unidades correctas hablan el mismo
  contrato cuando se conectan.
- **CI:** repite las puertas en un entorno limpio después de cada push o PR.
- **Lockfile por grupos:** producción, desarrollo y prueba de diseño declaran
  dependencias distintas, pero todas quedan reproducibles.
- **Escritura atómica:** temporal y destino viven en el mismo directorio; el
  nombre final solo cambia cuando el nuevo archivo está completo.
- **Fail closed:** un uso desconocido, una versión distinta o metadatos
  incoherentes se rechazan explícitamente.

## 4. Hallazgo específico de plataforma ⭐

La primera implementación abrió el temporal como `rb` antes de `fsync`. En
Windows falló con `Bad file descriptor`; en Unix podría haber pasado. Abrirlo
como `rb+` da un descriptor sincronizable en ambos sistemas. La prueba demostró
además que, durante el fallo, el archivo anterior permanecía intacto.

## 5. Estado

**Hecho:** 47 tests, CI reproducible, control de artefactos, E/S atómica y
contrato completo de OP-01.

**Siguiente:** snapshot de `/v2/providers`, cliente HTTP y adaptador Parquet que
use la primitiva atómica; después, contrato de red y backfill pequeño.

## 6. Para la entrevista 🎯

> «Añadí un test de integración porque dos módulos con tests verdes podían
> divergir en los nombres del contrato. Convertí también las pruebas locales en
> CI reproducible y probé la escritura atómica en Windows, donde detecté una
> diferencia real de `fsync` antes de persistir datos de producción.»
