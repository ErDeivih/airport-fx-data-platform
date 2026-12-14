# airport-fx · Plataforma de datos recuperable

**Problema:** ¿cuánto efectivo de cada moneda debe haber mañana en cada
oficina de cambio de un aeropuerto? Este repo responde con una plataforma
de datos que, sobre todo, **se puede romper y recuperar**: reejecuciones
idempotentes, escrituras atómicas, fallos ruidosos y tres incidentes
ensayados con tiempos medidos.

[English version](README.en.md) · Estado real: [`ESTADO-DEL-PROYECTO.md`](ESTADO-DEL-PROYECTO.md)

## Arquitectura (lo que funciona hoy)

El inventario es bidireccional: `VENTA_DIVISA` es la venta de moneda
extranjera por la oficina a quien sale de España y reduce ese stock;
`COMPRA_DIVISA` es la compra a quien llega y lo repone. Los flujos se
modelan por separado y se reconcilian después; el ancla de la compra es
FRONTUR/EGATUR y el de la venta, ETR/FAMILITUR.

```mermaid
flowchart LR
    subgraph fuentes[Fuentes públicas]
        F[Frankfurter v2<br/>ECB · BAM · CBE]
    end
    subgraph ingesta[OP-01 · Ingesta]
        H[Cliente HTTP<br/>timeout + reintentos] --> N[Normalizador<br/>fecha solicitada vs efectiva]
        N --> P[Política FX v1<br/>cobertura exacta, sin blended]
    end
    subgraph bronze[bronze/]
        PQ[data.parquet<br/>por provider y fecha efectiva]
        CR[crudo.json]
        MA[_manifiesto.json<br/>huella SHA-256]
    end
    subgraph ops[Operación]
        S[estado/salud.json<br/>ok · degradado · error]
        L[logs JSON<br/>métricas por grupo]
        D[drills D1·D2·D3]
    end
    F --> H
    P --> PQ
    P --> CR
    P --> MA
    PQ --> S
    MA --> D
```

Cada par (proveedor, fecha efectiva) se publica con `os.replace` atómico:
o aparece la partición completa o sigue la anterior. El manifiesto guarda
la huella lógica del contenido; reejecutar la misma carga reutiliza la
partición sin duplicar una sola fila.

## Arranque en un comando

```powershell
docker compose up --build
```

Carga la instantánea real de ejemplo (9 tipos de cambio del 2026-08-14,
verificada contra la API en vivo) en `./data` y deja `estado/salud.json`
en `ok`. Sin Docker:

```powershell
uv sync --group dev --group design
uv run fx ingesta --ejemplo          # sin red; usa datos-ejemplo/
uv run fx salud                      # muestra estado/salud.json
```

Con red y datos frescos: `uv run fx ingesta --vivo --fecha 2026-08-14`.

Backfill de un año: `uv run fx ingesta --vivo --desde 2025-12-12 --hasta 2026-12-11`
(~5 min a ~3,7 peticiones/s; 738 particiones, 2268 filas el 2026-12-12).

## Incidentes ensayados

| ID | Escenario | Resultado medido |
|---|---|---|
| D1 | Fuente caída (503, timeouts y lentitud contra servidor local) | Salud `error`, reintentos reales contados, bronze intacto verificado por lectura, vuelta a `ok` |
| D2 | 200 OK con una divisa ausente | Fallo ruidoso, sin partición parcial, 9 filas al recuperar |
| D3 | Kill real del proceso a mitad de escritura | Partición anterior intacta, marcador de carga sin terminar, `*.tmp` barridos al reejecutar, RPO 0 |

Medido el 2026-12-12 en esta máquina: D1 degrada en ~9 s (503: 9
peticiones = 3 grupos × 3 intentos con backoff; timeout: 6 peticiones)
y vuelve a `ok` en ~0,02 s; D2 y D3 recuperan en centésimas (~0,02 s y
~0,05 s kill→`ok` sobre 9 filas). Con volumen real manda la descarga:
backfill de 365 días (738 particiones, 2268 filas) en ~5 min a
~3,7 peticiones/s; reanudarlo tras matarlo a mitad tarda lo mismo y
termina byte a byte idéntico (ver runbooks).

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --todos
```

Runbooks: [`docs/runbooks/`](docs/runbooks/) (síntoma → diagnóstico → recuperación).

## Puertas de calidad

```powershell
uv run ruff format --check .
uv run ruff check .
uv run pytest -q                                    # 76 tests; el contrato vivo va aparte:
$env:FX_CONTRACT_VIVO = "1"; uv run pytest tests/contract -q
uv run --group design python -X utf8 scripts/validar_diseno.py
uv run python -X utf8 scripts/validar_documentacion.py
uv run pip-audit --cache-dir .pip-audit-cache      # sin vulnerabilidades conocidas
```

La CI (`.github/workflows/ci.yml`) añade a lo anterior el contrato contra
la API real, el build Docker con ingesta de ejemplo y el escaneo. Una
vigilancia diaria (`.github/workflows/vigilancia.yml`) reingiere ayer en
vivo y exige salud `ok` con menos de 26 h (`fx salud --max-antiguedad-h 26`).

## ⚠️ Honestidad sobre los datos

- **Reales**: tipos de cambio institucionales vía Frankfurter (ECB cuando cubre;
  proveedor único aprobado por exótica). La instantánea de
  `datos-ejemplo/` se descargó de la API en vivo el 2026-12-11.
- **Estimados**: la conjunta país × aeropuerto se reconstruirá con IPF
  (diseño en `docs/06-simulador.md`, no implementado).
- **Sintéticos**: las transacciones individuales no existen en ninguna
  fuente pública; se simularán y validarán (no implementado).

Nada de este repo pertenece a ninguna empresa: modela el problema
genérico del sector. Lo que está diseñado pero no implementado (dbt,
Power BI, forecast, AML, RAG) está marcado como tal en
[`ESTADO-DEL-PROYECTO.md`](ESTADO-DEL-PROYECTO.md): ningún stub se
presenta como terminado.

## Dónde seguir

- [`docs/`](docs/) — índice comentado; empieza por `00–02` y `11`.
- [`docs/16-catalogo-operaciones.md`](docs/16-catalogo-operaciones.md) — OP-01 y el resto del sistema.
- [`docs/runbooks/`](docs/runbooks/) — qué hacer cuando falla.
- [Ficha de presentación en el portfolio](https://davidperezvelasco.github.io/proyectos/airport-fx/)

## Licencia

MIT para el código. Los datos conservan la licencia de sus fuentes
(INE, AENA y proveedores institucionales de Frankfurter).
