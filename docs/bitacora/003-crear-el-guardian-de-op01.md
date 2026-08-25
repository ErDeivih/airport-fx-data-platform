# 003 — Crear el guardián de OP-01

**Fecha:** 2026-08-24

**Fase:** 1

**Operaciones tocadas:** OP-01

## 1. Objetivo

Pasar de documentación a un primer incremento ejecutable sin empezar todavía
un backfill. El resultado debía impedir que una respuesta HTTP correcta pero
semánticamente equivocada llegara a bronze.

## 2. Qué se hizo

- Se creó el paquete mínimo `src/fx/`, entorno reproducible y `uv.lock`.
- Se versionó `config/fx_sources.yml` con 9 divisas aprobadas y 2 pendientes.
- Se implementó `fx.ingest.fx_policy` para validar configuración y respuestas
  ya normalizadas.
- Se añadieron 23 tests unitarios sin red.
- Se inicializó Git en `main`, sin commit ni remoto.

La política exige correspondencia exacta entre lo pedido y lo recibido:
divisas, proveedor, `rate_type`, uso permitido y fecha real del proveedor.

## 3. Lo que salió mal ⭐

| Problema | Por qué era peligroso | Corrección |
|---|---|---|
| El ZIP decía 8 divisas, pero tenía 9 aprobadas | Documentación y ejecución medirían alcances distintos | Test explícito: 9 aprobadas y AED/PEN pendientes |
| Si faltaba `provider`, el código asumía el esperado | Una respuesta blended podía pasar como ECB | El campo es obligatorio; nunca se infiere |
| `rate_type` estaba en YAML, pero no se validaba | Un `counter rate` podía sustituir una referencia | Validación tanto al cargar configuración como por fila |
| Faltar `provider_date` desactivaba frescura | El control más importante se podía omitir | Fecha obligatoria, válida, no futura y dentro del máximo |
| `VALUATION_ONLY` aceptaba cualquier proveedor distinto | El permiso excepcional era demasiado amplio | El camino blended queda cerrado hasta implementar su propio contrato |
| Solo se comprobaban faltantes | Duplicados o divisas extra podían alterar el grano | Igualdad exacta de conjuntos y test de duplicados |
| ECB se describía como “medio de mercado” | Podía presentarse un spread informativo como margen real | Familia metodológica y separación entre referencia y margen contable |

## 4. Decisiones

| Decisión | Alternativa | Motivo |
|---|---|---|
| PyYAML + pytest + ruff como únicas dependencias | Instalar todo Dagster/dbt/ML | Solo se instala lo que la fase usa |
| Tests sin red | Llamar Frankfurter desde cada test | Un test unitario debe ser rápido y determinista |
| Blended deshabilitado aunque figure en política | Permitirlo con un `if` genérico | Su respuesta requiere validar todos los proveedores y fechas internas |
| Días naturales con nombre explícito | Llamarlo simplemente “días” | Evita confundirlos con días hábiles; se cambiará solo con calendario probado |
| MAD/EGP solo como referencia informativa | Compararlos con ECB o usarlos ya para riesgo | `transfer` y `official` necesitan perfil histórico propio |

## 5. Conceptos aplicados

- **Contrato de datos:** HTTP 200 no significa que el dato tenga la semántica
  esperada.
- **Fail fast:** se rechaza antes de persistir, donde corregir es barato.
- **Configuración versionada:** cambiar proveedor es un cambio revisable, no una
  decisión escondida en código.
- **Tests unitarios:** prueban reglas propias con fixtures pequeñas y sin depender
  de que una API externa esté disponible.
- **Lockfile:** `uv.lock` hace reproducibles las versiones que pasaron las pruebas.

## 6. Estado y pendientes

**Hecho:** entorno reproducible; 23 tests; ruff limpio; documentación y prueba de
diseño verdes.

**Pendiente:** fixture cruda real; normalizador de `expand=providers`; snapshot
del catálogo de proveedores; cliente HTTP; escritura atómica; contrato de red y
backfill pequeño.

## 7. Para la entrevista 🎯

> «Antes de programar la descarga hice ejecutable el contrato semántico. Detecté
> que el borrador asumía ECB cuando faltaba la procedencia y que la ausencia de
> fecha desactivaba el control de frescura. Convertí ambos en errores obligatorios
> y añadí cobertura exacta, `rate_type`, usos y familias comparables.»
