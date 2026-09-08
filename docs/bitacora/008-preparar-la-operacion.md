# 008 — Preparar la operación antes de descargar

**Fecha:** 8 de septiembre de 2026  
**Fase:** 1 · OP-01  
**Tiempo:** no medido (fallo de proceso; iniciar cronómetro en la siguiente sesión)

## 1. Objetivo

Convertir las decisiones dispersas de OP-01 en configuración y puertas
ejecutables, sin iniciar todavía la ingesta de tipos de cambio.

## 2. Qué se hizo

- Se congeló una proyección trazable de `/v2/providers` con hash del payload.
- Se añadió un validador que compara proveedor, nombre, `rate_type` y cobertura
  declarada con la política aprobada.
- Se fijaron timeouts, reintentos, concurrencia, tamaño de bloques, rutas y
  condición para activar el schedule.
- Se creó un preflight local y opcionalmente de red.
- Se documentó la máquina de estados de cada ejecución, recuperación y puertas
  para pasar de prueba pequeña a backfill y después a schedule.

## 3. Lo que salió mal

La primera suposición fue que el catálogo actual permitía sustituir BAM por ECB
para MAD, porque `currencies` de ECB contiene `MAD`. La comprobación de tasas
reales mostró lo contrario: ECB deja de aportar MAD el 30-10-2020, mientras BAM
sí cubre el periodo actual. El catálogo demuestra cobertura histórica, no
continuidad actual.

Además, una consulta de rango desde un festivo devolvió una observación anterior
al `from`. El validador existente la habría rechazado como fuera de rango. Se
cerró el contrato: raw la conserva, pero antes de bronze se recorta una única
fecha previa de contexto y se rechazan formas distintas.

## 4. Decisiones

- No adoptar cambios del catálogo remoto automáticamente.
- Mantener BAM para MAD hasta que una comparación histórica justifique otra cosa.
- Backfill anual, secuencial y reanudable, no una petición gigante.
- Schedule apagado hasta observar y reejecutar el flujo manual.
- El preflight no escribe datos ni “arregla” configuración.

## 5. Conceptos aplicados

Contrato de datos, fallo cerrado, *schema drift*, idempotencia, raw inmutable,
linaje, manifiesto, backoff, *checkpointing* y separación entre metadato de
cobertura y cobertura efectiva observada.

## 6. Qué queda pendiente

Implementar cliente HTTP, raw, esquema bronze y Parquet; ejecutar primero siete
días, probar reejecución e interrupción, y solo entonces ampliar el rango.
