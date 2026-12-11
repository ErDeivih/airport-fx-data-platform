# 006 — Recuperación DevOps: ingesta real, idempotencia y drills

**Fecha:** 2026-12-11

**Fase:** 1 (cierre de OP-01 como plataforma operable)

**Operaciones tocadas:** OP-01 y puertas transversales

## 1. Objetivo

Recuperar airport-fx como proyecto DevOps de verdad: que arranque con un
comando, que la ingesta sea idempotente y observable, y que los fallos
estén ensayados en vez de documentados en condicional.

## 2. Qué se aceptó y qué se corrigió

| Propuesta | Decisión |
|---|---|
| Cliente HTTP sobre el normalizador | Aceptado con stdlib (`urllib`) y reintentos con backoff; error técnico separado del de esquema |
| Parquet en bronze con la primitiva atómica | Aceptado; `polars` pasa a dependencia runtime y la primitiva ya probada publica partición + crudo + manifiesto |
| Manifiesto con huella lógica | Añadido: SHA-256 del contenido canónico; reejecutar reutiliza sin duplicar |
| Docker obligatorio | Aceptado a medias: `docker compose up --build` arranca el ejemplo sin red; el vivo requiere `--vivo` explícito |
| Health endpoint HTTP | Rechazado por ahora: `estado/salud.json` + `fx salud` cubren CI, Docker y drills; el endpoint queda pendiente |
| `djlint`/Trivy en CI | Solo lo gratuito y sin demonios: `pip-audit` (base OSV) + `docker build` + contrato vivo |

## 3. Conceptos aplicados

- **Idempotencia por huella:** la partición se nombra por fecha efectiva y
  la reescritura solo ocurre si la huella cambia; si no, se reutiliza.
- **Fail loud:** un 200 con una divisa ausente es error de esquema, no dato
  cojo; la salud nunca queda en `ok` con cobertura incompleta.
- **Observabilidad mínima:** logs JSON con partición siempre presente,
  métricas por grupo (filas, duración, fallos) y salud atómica.
- **Drills con evidencia:** cada escenario deja comprobaciones
  verdadero/falso y mide el tiempo de volver a verde.

## 4. Hallazgo específico de plataforma ⭐

El primer `publicar_particion` elegía el escritor por el sufijo del
temporal (`.tmp`), así que el `data.parquet` recibía texto. Los tests de
idempotencia lo cazaron (`parquet: File out of specification`). La
corrección usa un escritor explícito por fichero. Segundo hallazgo: en
esta máquina `%TEMP%` no es escribible desde Python y `tempfile` cae al
directorio de trabajo; los drills se autolimpian y aceptan `--raiz`.

## 5. Estado

**Hecho:** 63 tests (+1 contrato vivo con red), drills D1–D3 verdes,
`docker compose up --build` verificado, CI con 4 trabajos, `pip-audit`
limpio tras subir pytest a 9.x por PYSEC-2026-1845, README ES/EN.

**Siguiente:** snapshot versionado de `/v2/providers` para enriquecer
`rate_type`; endpoint `/salud` si un cuadro de mando lo pide; OP-02…
dependen de confirmar las fuentes INE/AENA en vivo.

## 6. Para la entrevista 🎯

> «Recuperé un proyecto aparcado cerrando su operación pendiente: la misma
> carga dos veces deja el mismo estado lógico, un corte a mitad de
> escritura conserva la versión anterior, y cada incidente tiene su drill
> con el tiempo de recuperación medido. Todo verificado en local y en CI.»
