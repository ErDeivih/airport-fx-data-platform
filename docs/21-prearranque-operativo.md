# 21 — Prearranque operativo

Este documento responde a una pregunta concreta: **¿qué debe ser cierto antes
de permitir que el proyecto empiece a descargar y publicar datos?** No sustituye
al runbook; es la puerta entre diseño y operación.

## 1. Estado decidido

- OP-01 empieza con las **8 divisas aprobadas** en `fx_sources.yml`; EGP, AED y
  PEN siguen fuera hasta tener evidencia propia.
- La ejecución diaria usa `INFORMATIONAL_REFERENCE`.
- El backfill comienza en `2019-01-01`, se divide en bloques de **366 días** y
  usa una sola petición concurrente. Los rangos filtrados/expandidos de
  Frankfurter tienen límites y una respuesta anual reduce el impacto de un fallo.
- El final del backfill se pasa explícitamente. Nunca se interpreta `hoy` dentro
  de una función, porque una reejecución debe reproducir el mismo rango.
- La programación automática queda desactivada hasta completar dos ejecuciones
  manuales correctas y una reejecución idempotente.
- Raw se conserva aunque falle la validación. Bronze solo se publica después de
  pasar contrato, política, cobertura y esquema.
- No hacen falta credenciales para Frankfurter. Un secreto añadido en fases
  futuras va en un almacén local/entorno, nunca en Git ni en un manifiesto.

La configuración ejecutable de estas decisiones está en
[`config/pipeline.yml`](../config/pipeline.yml). Cambiarla exige cambiar el
contrato y sus pruebas en el mismo commit.

## 2. Hallazgo de red que cambia el flujo

Verificado el 8 de septiembre de 2026 contra la API pública:

1. Si `from` cae en un festivo o fin de semana, un rango puede incluir la última
   observación **anterior**. Por ejemplo, pedir desde `2019-01-01` devolvió una
   fila fechada `2018-12-31`; pedir solo el domingo `2026-09-06` devolvió el
   viernes `2026-09-04`.
2. Raw conserva esa respuesta exacta. El normalizador la atribuye. Antes de
   validar y publicar bronze, `recortar_filas_al_rango` quita como máximo una
   fecha previa de contexto y rechaza fechas posteriores o varias previas.
3. El catálogo `/v2/providers` declara que ECB contiene MAD porque tuvo cobertura
   histórica, pero la consulta ECB no devuelve MAD después de `2020-10-30`.
   **Aparecer en `currencies` no demuestra cobertura actual.** BAM continúa como
   proveedor operativo aprobado para MAD.

Esta distinción evita dos errores silenciosos: crear una partición fuera del
rango pedido y cambiar a ECB para MAD basándose solo en el catálogo.

## 3. Flujo exacto de OP-01

```text
preflight local + red
        │
        ▼
crear run_id y manifiesto STARTED
        │
        ▼
petición por proveedor y bloque (timeout + retry solo transitorio)
        │
        ▼
guardar bytes raw por SHA-256 ───────────────┐
        │                                     │ si falla después
        ▼                                     ▼
parsear Decimal + atribución             FAILED + raw retenido
        │
        ▼
recortar fila previa de contexto (solo backfill)
        │
        ▼
validar catálogo + política + cobertura + esquema
        │
        ▼
escribir Parquet temporal → fsync → replace atómico
        │
        ▼
releer y reconciliar recuento/hash → BRONZE_COMMITTED
```

Estados permitidos del manifiesto:

| Estado | Significado | ¿Se puede reanudar? |
|---|---|---|
| `STARTED` | Parámetros congelados, aún sin respuesta | Sí |
| `RAW_SAVED` | Bytes y hash persistidos | Sí, sin volver a la red |
| `VALIDATED` | Contratos superados | Sí, desde raw normalizado |
| `BRONZE_COMMITTED` | Particiones publicadas y reabiertas | No hace falta |
| `FAILED` | Error y etapa registrados; raw no se borra | Sí, tras diagnosticar |

Cada manifiesto incluye `run_id`, modo, rango, proveedor, divisas, URL y
parámetros (sin secretos), tiempos, intentos, HTTP, bytes, SHA-256, filas por
etapa, fechas mínima/máxima, versiones de código/política/snapshot y error.

## 4. Política de reintentos y fallos

| Situación | Reintentar | Motivo |
|---|---|---|
| Timeout, conexión, 429, 500/502/503/504 | Sí, máximo 3 y con espera/jitter | Puede ser transitorio; respetar `Retry-After` |
| 400/401/403/404/422 | No | Petición, permiso o contrato incorrecto |
| JSON inválido, vacío inesperado, esquema cambiado | No | Repetir no arregla semántica |
| Proveedor, `rate_type`, cobertura o política distintos | No | Requiere revisión humana y commit |
| Error al publicar Parquet | No automático | El destino anterior debe seguir intacto; diagnosticar bloqueo/disco |

Una ejecución fallida nunca cambia el catálogo aprobado, rellena una divisa ni
rebaja un control para “sacar el backfill”.

## 5. Datos, copias y recuperación

- `data/raw/` y `data/bronze/` no se versionan en Git.
- Raw es inmutable y por contenido; repetir el mismo payload reutiliza el hash.
- Una partición bronze contiene un único Parquet. Publicar varios ficheros como
  si fueran una transacción no está permitido en este diseño local.
- Antes del backfill completo se copia raw+bronze a otro disco. Gold, silver y
  DuckDB se reconstruyen; raw puede no volver a existir igual en la fuente.
- `data/quarantine/` no es un vertedero: conserva referencia al raw, razón,
  etapa y `run_id`. Nada en cuarentena llega a silver.
- Se verifica espacio libre antes del backfill y después de cada bloque. No se
  borra automáticamente para recuperar espacio.

## 6. Puertas de salida

### Antes de una primera descarga pequeña

- [x] Política FX con vocabulario cerrado.
- [x] Snapshot de proveedores versionado y contrastado.
- [x] Dos modos de validación y frescura por días hábiles.
- [x] Fila previa de contexto de rangos entendida y probada.
- [x] Timeout, reintentos, concurrencia, bloques y rutas decididos.
- [x] Escritura atómica probada.
- [ ] Cliente HTTP y esquema bronze implementados.
- [ ] `python scripts/preflight.py --network` en verde el mismo día.

### Antes del backfill completo

- [ ] Un bloque de 7 días guardado en raw y bronze.
- [ ] Reejecutarlo deja el mismo estado lógico y el mismo recuento.
- [ ] Interrumpir una escritura conserva el destino anterior.
- [ ] Una respuesta incompleta y un cambio de `rate_type` fallan en pruebas.
- [ ] Manifiesto y logs permiten localizar proveedor, bloque y raw.
- [ ] Espacio medido y copia externa preparada.
- [ ] Cobertura histórica perfilada por proveedor/divisa; no inferida del catálogo.
- [ ] Programación sigue desactivada durante el backfill inicial.

### Antes de activar la ejecución diaria

- [ ] Dos ejecuciones manuales correctas en días distintos.
- [ ] Contrato de red separado y programado como alarma no bloqueante.
- [ ] Hora de publicación real perfilada; schedule posterior a esa ventana.
- [ ] Alertas basadas en días hábiles y calendario del proveedor.
- [ ] Procedimiento de recuperación probado con una partición de ensayo.

## 7. Comando único de prearranque

Sin red:

```powershell
uv run --frozen python -X utf8 scripts/preflight.py
```

Justo antes de tocar la API:

```powershell
uv run --frozen python -X utf8 scripts/preflight.py --network
```

El segundo comando consulta solo metadatos. Ignora que `end_date` avance con cada
publicación, pero avisa si cambia la proyección estructural; si desaparece un
proveedor, cambia `rate_type` o falta cobertura declarada, termina en rojo. No
actualiza archivos por sí mismo.

## 8. Qué sigue sin estar listo

Este cierre no finge desarrollo. Todavía faltan el cliente HTTP, el contrato
Pandera, Parquet/Polars, manifiestos persistidos y la prueba de contrato de red.
Son el siguiente incremento, en ese orden. FRONTUR y AENA no se empiezan hasta
haber publicado una rebanada vertical pequeña de OP-01.
