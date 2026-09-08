# 12 — Runbook operativo

> ⚠️ **Este runbook describe el sistema que habrá, no el que hay.**
> Hoy **ninguno** de sus comandos funciona: no existen `transform/`, ni
> `src/fx/definitions.py`, ni tablas gold, y ni Dagster ni dbt están instalados.
> Se escribe por adelantado a propósito —pensar la operación antes de construirla
> es parte del diseño—, pero conviene no confundirlo con documentación de algo
> operativo. Lo que sí funciona hoy está en
> [`ESTADO-DEL-PROYECTO.md`](../ESTADO-DEL-PROYECTO.md) y en las puertas del
> README. Cada comando se verifica y se marca como vigente cuando su fase llega.

> Cómo se ejecuta el sistema y qué hacer cuando falla. Un runbook es una señal
> de madurez: demuestra que has pensado en la operación, no solo en construir.

## 1. Operaciones habituales

> ⚠️ **La CLI de Dagster ha ido cambiando entre versiones** (conviven `dagster` y
> `dg`, y los flags de partición han variado). Los comandos de abajo son la
> forma canónica, pero **confirma la sintaxis de tu versión** con
> `dagster --help` el primer día y corrige este documento si difiere. Es
> exactamente el tipo de detalle que hace perder media hora si se descubre en
> mitad de un backfill.

### Ejecución diaria manual

```powershell
dagster job execute -f src/fx/definitions.py -j pipeline_diario
```

### Backfill de un rango

```powershell
dagster asset materialize -f src/fx/definitions.py `
  --select "bronze_tipos_cambio" `
  --partition-range 2019-01-01...2026-08-19
```

> ⚠️ **Limita la concurrencia en los backfills largos.** 2.500 particiones en
> paralelo contra una API pública es abuso y te ganarás un bloqueo. Configura
> `max_concurrent` en el ejecutor, y **usa el endpoint de rango** de Frankfurter
> en vez de una llamada por día.

### Reprocesar un solo día tras un bug

```powershell
# 1. Arreglar el código
# 2. Rematerializar solo esa partición
dagster asset materialize -f src/fx/definitions.py `
  --select "bronze_frontur" --partition 2026-06
# 3. Recalcular aguas abajo
cd transform; dbt build --select +fct_flujos_diarios
```

La idempotencia hace que esto sea seguro. Es literalmente para lo que existe.

### Transformaciones

```powershell
cd transform
dbt build                             # run + test, todo
dbt build --select staging            # solo silver
dbt build --select +fct_transacciones # el modelo y sus dependencias
dbt test --select silver_tipos_cambio # solo los tests de un modelo
dbt source freshness                  # ¿están frescas las fuentes?
```

> 💡 **La sintaxis de selección de dbt merece cinco minutos de estudio**:
> `+modelo` (ancestros), `modelo+` (descendientes), `+modelo+` (ambos),
> `tag:diario`, `state:modified+` (solo lo que cambió, para la CI). Ahorra mucho
> tiempo y sale en entrevistas.

### Consultas ad hoc

```powershell
duckdb data/fx.duckdb
```
```sql
SELECT divisa_iso, SUM(ventas_divisa_eur) AS ventas_eur
FROM gold.fct_flujos_diarios f
JOIN gold.dim_divisa d USING (divisa_sk)
WHERE fecha_sk BETWEEN 20260101 AND 20260630
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
```

## 2. Diagnóstico de incidencias

### 🔴 La ingesta falla con error HTTP

| Código | Causa | Acción |
|---|---|---|
| 429 | Rate limit | Bajar concurrencia; reintento con backoff; usar endpoint de rango |
| 404 | Endpoint cambiado o id de tabla inexistente | **Verificar contra [`04-fuentes`](04-fuentes-de-datos.md)** y actualizar la doc en el mismo commit |
| 5xx | Problema del proveedor | Reintentar más tarde; no cambiar el código |
| Timeout | Servicio lento (típico de Eurostat) | Subir timeout; filtrar la consulta para reducir el tamaño |

### 🔴 Falla la validación Pandera

**Esto es el sistema funcionando, no rompiéndose.** La fuente ha cambiado.

1. Mirar qué comprobación falló exactamente.
2. Descargar el payload crudo y compararlo con lo que documenta
   [`04-fuentes-de-datos.md`](04-fuentes-de-datos.md).
3. Decidir conscientemente: ¿es un cambio legítimo de la fuente o un problema
   puntual?
4. Si es legítimo: actualizar el esquema **y** la documentación, en el mismo
   commit, con una nota de qué cambió y cuándo.

> ⚠️ **Nunca relajes una validación solo para que el pipeline pase.** Es la
> tentación del viernes por la tarde y es exactamente cómo empiezan los
> incidentes de datos.

### 🔴 Falla un test de dbt

| Test | Qué significa | Dónde mirar |
|---|---|---|
| `unique` | Duplicados | ¿Idempotencia rota? ¿Doble ejecución? ¿Join que multiplica? |
| `not_null` | Falta un valor | Suele ser un join que no casa → mapeo incompleto |
| `relationships` | **Huérfanos** | Una FK sin su dimensión: falta una fila en la dimensión |
| `accepted_values` | Valor nuevo | La fuente ha introducido una categoría nueva |
| `accepted_range` | Valor absurdo | Error de unidades, o de escala, o dato corrupto |
| Reconciliación | **El simulador se ha desviado** | Revisar parámetros y calibración |

```sql
-- dbt guarda las filas que fallan
SELECT * FROM dbt_test_failures.<nombre_del_test> LIMIT 20;
```

### 🔴 El test de reconciliación del simulador falla

El más importante. Comprobar en este orden:

1. ¿Han cambiado los agregados del INE? (**revisión de datos** → es normal y hay
   que recalibrar)
2. ¿Se han modificado los parámetros sin recalibrar?
3. ¿Hay un cambio de código en el simulador sin actualizar los tests?
4. ¿Falta algún mes en la fuente y se está comparando contra un hueco?

### 🔴 Power BI no refresca

1. ¿Existen los parquet en `data/gold/powerbi/`? ¿Corrió el paso de exportación?
2. ¿Ha cambiado el esquema? Power BI falla si desaparece una columna que usa.
3. ¿Están las relaciones intactas tras el refresco?
4. Comprueba errores en el Editor de Power Query.

### 🔴 Un número del dashboard "no cuadra"

**Protocolo, de arriba abajo** — el orden importa porque cada paso descarta una
capa entera:

```
1. ¿La medida DAX es correcta?          → probarla aislada en una tabla
2. ¿El contexto de filtro es el esperado? → quitar segmentadores uno a uno
3. ¿El dato en gold es correcto?          → misma consulta en DuckDB
4. ¿Silver coincide con bronze?           → comparar agregados
5. ¿Bronze coincide con la fuente?        → comparar con la web del INE
```

> 💡 **El 80 % de las veces el fallo está en el paso 2**: un filtro cruzado que
> no se ve, o una medida semi-aditiva sumada en el tiempo. Empieza siempre por
> arriba: es lo más rápido de descartar.

## 3. Comprobaciones periódicas

### Diarias (automáticas)

- [ ] Frescura de las fuentes dentro del SLA
- [ ] Todos los tests de dbt en verde
- [ ] Volumen de filas dentro de ±30 % de la media móvil de 28 días
- [ ] Sin particiones fallidas en Dagster

### Semanales (manuales, 15 min)

- [ ] Revisar el calendario de publicación del INE
- [ ] Recalibrar el simulador si los agregados han cambiado
- [ ] Reentrenar el forecast y comprobar que no se ha degradado
- [ ] Regenerar `dbt docs`

> 💡 **`dbt build` ya ejecuta los snapshots**: corre seeds, snapshots, modelos y
> tests en orden de dependencias. No hace falta un `dbt snapshot` aparte. Se
> aclara aquí porque es una confusión habitual.

> 📅 **Marzo es especial.** Es cuando el INE publica la revisión anual de
> FRONTUR. Ese mes toca recarga completa del histórico y recalibración del
> simulador.

### Mensuales

- [ ] Verificar que los endpoints de [`04-fuentes`](04-fuentes-de-datos.md) siguen vivos
- [ ] Revisar la deriva del modelo: ¿el MASE de los últimos 30 días ha empeorado?
- [ ] Actualizar dependencias y ejecutar la batería completa de tests

## 4. Recuperación ante desastres

| Se ha perdido… | Recuperación | Coste |
|---|---|---|
| `data/gold/` | `dbt build` | Minutos |
| `data/silver/` | `dbt build` | Minutos |
| `fx.duckdb` | `dbt build` desde bronze | Minutos |
| Las transacciones simuladas | Regenerar con la misma semilla | ~1 h |
| **`data/bronze/`** | **Re-ingesta completa desde las APIs** | **Horas, y parte puede ser irrecuperable** |

> ⚠️ **Bronze es lo único verdaderamente insustituible.** Las APIs cambian, los
> históricos se retiran (como hizo OpenSky), los portales reestructuran sus
> ficheros. **Haz copia de bronze** en un disco externo o en almacenamiento
> gratuito. Es la única parte del sistema que no puedes reconstruir con código.

## 5. Umbrales de alerta

| Métrica | Aviso | Error |
|---|---|---|
| Antigüedad FX | 1 día hábil por encima de lo habitual | supera `antiguedad_maxima_dias_habiles` de su proveedor |
| Antigüedad de FRONTUR | > 45 días | > 75 días *(el retraso normal es ~34 d)* |
| Filas del día vs media 28 d | métrica hasta tener 28 ejecuciones sanas | umbral perfilado por fuente; nunca uno inventado global |
| Tests de dbt fallando | ≥ 1 | ≥ 3 |
| Desviación de reconciliación (p95) | > 8 % | > 15 % |
| Cobertura de forecast | intervalo alcanzable/PIT fuera de calibración | umbral fijado después del backtest, por horizonte |

Los umbrales de horas anteriores contradecían la política de días hábiles y
disparaban falsos incidentes en puentes. Los porcentajes globales de volumen y
cobertura también eran prematuros: se perfilan antes de bloquear una ejecución.
El contrato de prearranque y recuperación está en
[`21-prearranque-operativo.md`](21-prearranque-operativo.md).

## 6. Convenciones de logging

```python
logger.info("ingesta.inicio", extra={"fuente": "frankfurter", "particion": str(fecha)})
logger.info("ingesta.fin",    extra={"fuente": "frankfurter", "particion": str(fecha),
                                     "filas": len(df), "duracion_s": t})
logger.error("ingesta.error", extra={"fuente": "frankfurter", "particion": str(fecha),
                                     "error": str(e), "reintento": n})
```

**Logs estructurados**, con la partición **siempre** presente. Cuando falle un
backfill de 2.500 particiones, querrás filtrar por partición sin leer 40.000
líneas de texto libre.

---

Siguiente: [`13-convenciones.md`](13-convenciones.md)
