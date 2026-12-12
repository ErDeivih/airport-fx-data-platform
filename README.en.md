# airport-fx · A recoverable data platform

**Problem:** how much cash in each currency should an airport bureau de
change hold tomorrow? This repo answers with a data platform that, above
all, **can break and recover**: idempotent reruns, atomic writes, loud
failures and three rehearsed incidents with measured times.

[Versión en español](README.md) · Ground truth: [`ESTADO-DEL-PROYECTO.md`](ESTADO-DEL-PROYECTO.md) (in Spanish)

## Architecture (what works today)

```mermaid
flowchart LR
    subgraph sources[Public sources]
        F[Frankfurter v2<br/>ECB · BAM · CBE]
    end
    subgraph ingest[OP-01 · Ingestion]
        H[HTTP client<br/>timeout + retries] --> N[Normalizer<br/>requested vs effective date]
        N --> P[FX policy v1<br/>exact coverage, no blended]
    end
    subgraph bronze[bronze/]
        PQ[data.parquet<br/>by provider and effective date]
        CR[raw.json]
        MA[_manifest.json<br/>SHA-256 logical hash]
    end
    subgraph ops[Operations]
        S[state/health.json<br/>ok · degraded · error]
        L[JSON logs<br/>per-group metrics]
        D[drills D1·D2·D3]
    end
    F --> H
    P --> PQ
    P --> CR
    P --> MA
    PQ --> S
    MA --> D
```

Each (provider, effective date) pair is published with an atomic
`os.replace`: either the full partition appears or the previous one stays.
The manifest stores the logical content hash; rerunning the same load
reuses the partition without duplicating a single row.

## One-command startup

```powershell
docker compose up --build
```

Loads the real sample snapshot (9 exchange rates from 2026-08-14,
verified against the live API) into `./data` and leaves
`state/health.json` at `ok`. Without Docker:

```powershell
uv sync --group dev --group design
uv run fx ingesta --ejemplo          # offline; uses datos-ejemplo/
uv run fx salud                      # prints estado/salud.json
```

With network and fresh data: `uv run fx ingesta --vivo --fecha 2026-08-14`.
(CLI commands are in Spanish, following the repo's learning conventions.)

## Rehearsed incidents

| ID | Scenario | Measured outcome |
|---|---|---|
| D1 | Source down (network/timeout/5xx) | Health `degradado`, bronze untouched, back to `ok` on rerun |
| D2 | 200 OK with a missing currency | Loud failure, no partial partition, 9 rows after recovery |
| D3 | Exception mid-write | Previous file intact, no `*.tmp` left, back to `ok` on rerun |

Recovery times on the 9-row snapshot are tenths of a second and vary
by machine; with real days of lag, add the backfill (see runbooks).

```powershell
uv run python -X utf8 scripts/ensayar_incidentes.py --todos
```

Runbooks: [`docs/runbooks/`](docs/runbooks/) (symptom → diagnosis → recovery; in Spanish).

## Quality gates

```powershell
uv run ruff format --check .
uv run ruff check .
uv run pytest -q                                    # 63 tests (+2 regression); live contract separately:
$env:FX_CONTRACT_VIVO = "1"; uv run pytest tests/contract -q
uv run --group design python -X utf8 scripts/validar_diseno.py
uv run python -X utf8 scripts/validar_documentacion.py
uv run pip-audit --cache-dir .pip-audit-cache      # no known vulnerabilities
```

CI (`.github/workflows/ci.yml`) adds the live-API contract, the Docker
build with sample ingest, and the scan on top.

## ⚠️ Honesty about data

- **Real**: institutional exchange rates (ECB via Frankfurter where it
  covers; one approved provider per exotic). The `datos-ejemplo/`
  snapshot was downloaded from the live API on 2026-12-11.
- **Estimated**: the country × airport matrix will be rebuilt with IPF
  (designed in `docs/06-simulador.md`, not implemented).
- **Synthetic**: individual transactions exist in no public source; they
  will be simulated and validated (not implemented).

Nothing here belongs to any company: it models the sector's generic
problem. Anything designed but not implemented (dbt, Power BI, forecast,
AML, RAG) is marked as such in `ESTADO-DEL-PROYECTO.md`: no stub is
presented as done.

## Where next

- [`docs/`](docs/) — commented index (in Spanish); start with `00–02` and `11`.
- [`docs/16-catalogo-operaciones.md`](docs/16-catalogo-operaciones.md) — OP-01 and the rest of the system.
- [`docs/runbooks/`](docs/runbooks/) — what to do when it breaks.

## License

MIT for code. Data keeps its sources' licenses
(INE, AENA and Frankfurter's institutional providers).
