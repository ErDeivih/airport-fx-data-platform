# 03 — Stack y entorno

## 1. El stack, y qué aprendes con cada pieza

| Capa | Herramienta | Por qué esta | Qué demuestra en una oferta |
|---|---|---|---|
| Lenguaje | **Python 3.12** | Estándar del sector | — |
| Entorno | **uv** | Resolución de dependencias en segundos | Higiene de proyecto |
| Dataframes | **Polars** | Rápido, explícito con los tipos | Herramienta moderna |
| Validación | **Pandera** | Contratos de esquema declarativos | Calidad de datos |
| HTTP | **httpx** + **tenacity** | Async y reintentos con backoff | Ingesta robusta |
| Almacenamiento | **Parquet** | Columnar, tipado, comprimido | Formato de lakehouse |
| Motor SQL | **DuckDB** | Laboratorio local de SQL sobre Parquet | SQL analítico |
| Transformación | **dbt-core** | Modelos SQL, linaje, tests y documentación | Analytics engineering |
| Orquestación | **Dagster** | Particiones y backfill de primera clase | Orquestación moderna |
| Visualización | **Power BI Desktop** | Modelado semántico y BI empresarial | DAX y comunicación |
| ML | **scikit-learn**, **LightGBM**, **statsforecast/mlforecast** | Series temporales serias | Modelado |
| Explicabilidad | **SHAP** | Requisito en entorno regulado | Criterio |
| Grafos | **NetworkX** | Detección de estructuras AML | Dominio |
| Reconstrucción | **NumPy** (IPF a mano) | Estimar la conjunta país × aeropuerto | Técnica poco común, muy vendible |
| Calendario | **holidays** | Festivos ES por CCAA y de países emisores | Variable predictora clave |
| RAG | **sentence-transformers**, **ChromaDB**, **rank_bm25**, **Ollama** | Todo local, coste 0 | AI engineering |
| Evaluación RAG | **RAGAS** | Métricas de recuperación y fidelidad | **El diferencial** |
| CI | **GitHub Actions** | Gratis en repos públicos | Ingeniería |
| Calidad de código | **ruff**, **pytest** | Rápido y estándar | Profesionalidad |

## 2. Requisitos previos

- **Python 3.12+**
- **Git**
- **Power BI Desktop** (gratis, solo Windows — ya lo tienes)
- **Docker** (opcional: LocalStack, Ollama en contenedor)
- ~10 GB de disco libre
- 16 GB de RAM recomendados (8 GB funciona con volúmenes reducidos)

## 3. Montaje del entorno

```powershell
# uv: gestor de entornos y dependencias
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

git clone <tu-repo> fx-aeropuertos
cd fx-aeropuertos

uv venv
.\.venv\Scripts\Activate.ps1

uv pip install -e ".[dev]"

# Verificación
python -c "import duckdb, polars, holidays; print('OK')"
dagster --version
dbt --version
```

> ⚠️ **Los `>=` del ejemplo son mínimos, no pines.** No copies el bloque y des
> por estable cualquier combinación futura. En la Fase 1 se añaden primero las
> dependencias del núcleo con `uv add`, se ejecutan pruebas y se versionan tanto
> restricciones conscientes como `uv.lock`. ML y RAG se instalan solo cuando
> llegue su extensión. Una actualización es un cambio probado, no un “upgrade”
> automático.

## 4. `pyproject.toml` real y crecimiento progresivo

El archivo raíz ya existe y está bloqueado con `uv.lock`. El paquete instala
únicamente PyYAML; el grupo `dev` añade pytest y ruff, y el grupo `design` aísla
DuckDB, Polars y NumPy, que usa la prueba numérica ejecutable. Separar grupos
mantiene explícito por qué existe cada dependencia y permite que local y CI
ejecuten exactamente las mismas versiones. Dagster/dbt no se presentan como
implementados: se incorporan con su fase, pruebas y actualización del lock.

```toml
# ESTO ES EL FICHERO REAL, no una previsión. Se copia de pyproject.toml.
[project]
name = "fx-aeropuertos"
requires-python = ">=3.12,<3.13"
dependencies = [
    "PyYAML>=6.0,<7",           # única dependencia de producción hoy
]

[dependency-groups]             # PEP 735, no [project.optional-dependencies]
dev = ["pytest>=8.3,<9", "ruff>=0.12,<1", "mypy>=1.18,<2", "types-PyYAML>=6.0,<7"]
design = ["duckdb>=1.5,<2", "numpy>=2.5,<3", "polars>=1.44,<2"]

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "SIM"]

[tool.mypy]
files = ["src"]
strict = true
```

Se instala con `uv sync --group dev --group design`; **`pip install -e ".[dev]"`
no funciona**, porque los grupos de PEP 735 no son extras.

**Lo que llegará, con la fase que lo trae.** Nada de esto está instalado hoy, y
por eso no aparece arriba:

| Dependencia | La trae |
|---|---|
| `httpx`, `tenacity` | OP-01, cliente HTTP |
| `polars`, `pyarrow`, `pandera[polars]` | OP-01, escritura y validación de bronze |
| `xlrd` (AENA publica `.xls` antiguo), `fastexcel` | OP-04 |
| `holidays` | calendario de festivos |
| `dbt-core`, `dbt-duckdb` | Ciclo 2 |
| `dagster`, `dagster-webserver`, `dagster-duckdb` | Ciclo 1, orquestación |
| `numpy` (ya en `design`) | OP-20, IPF |
| `scikit-learn`, `lightgbm`, `statsforecast`, `shap`, `networkx` | Extensiones A y B |
| `sentence-transformers`, `chromadb`, `rank-bm25` | Extensión C |
| `pre-commit`, `detect-secrets`, `nbstripout` | cuando haya credenciales o notebooks |

> ⚠️ **Regla de este documento**
> El bloque de arriba se actualiza **en el mismo commit** que `pyproject.toml`.
> Una lista de dependencias inventada bajo el rótulo «actual» es peor que no
> tener ninguna: se estudia y se cree. `scripts/validar_documentacion.py` tiene
> una puerta que lo comprueba.

> 💡 **Por qué extras separados**
> `ml` y `rag` arrastran cientos de MB (torch, transformers). Separarlos hace que
> la CI de la parte de datos sea rápida — y demuestra que sabes gestionar
> dependencias.

## 5. Variables de entorno

`.env` (en `.gitignore`; se versiona `.env.example`):

```bash
FX_DATA_ROOT=./data
FX_DUCKDB_PATH=./data/fx.duckdb
FX_ENV=dev                  # dev | prod
FX_SIM_SEED=20260819        # semilla base del simulador → reproducibilidad
FX_LOG_LEVEL=INFO
# Ninguna fuente del núcleo (Frankfurter, INE, AENA) requiere API key.
# Sí las requieren OpenSky (OAuth2) y Kaggle, que son extensiones.
```

> ⚠️ Ninguna clave de API, credencial ni dato personal entra jamás en el repo.
> La CI ya rechaza archivos `.env` privados y artefactos de datos. El hook
> `pre-commit` con `detect-secrets` está **planificado pero todavía no existe**;
> se añadirá cuando aparezcan credenciales reales o notebooks.

## 6. Configuración de dbt

`transform/profiles.yml` (o en `~/.dbt/`):

```yaml
fx_aeropuertos:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: "../data/fx.duckdb"
      threads: 4
      extensions: [httpfs, parquet]
```

`transform/dbt_project.yml`:

```yaml
name: fx_aeropuertos
version: '1.0.0'
profile: fx_aeropuertos

model-paths:    ["models"]
snapshot-paths: ["snapshots"]
macro-paths:    ["macros"]
test-paths:     ["tests"]

models:
  fx_aeropuertos:
    staging:
      +materialized: view      # silver: barato de recalcular
      +schema: silver
    marts:
      +materialized: table     # gold: se consulta mucho
      +schema: gold
```

> 💡 **`view` en staging, `table` en marts**
> Las vistas no ocupan espacio y siempre reflejan el bronze actual; el coste de
> recalcular es despreciable con estos volúmenes. Los marts se materializan
> porque Power BI y los modelos los leen muchas veces. Ninguno es
> `incremental`: recalcular todo tarda segundos y así **la idempotencia es
> gratis**.

## 7. Ejecución local

```powershell
# Dagster con interfaz web
dagster dev -f src/fx/definitions.py           # → http://localhost:3000

# Solo dbt
cd transform
dbt build              # run + test
dbt docs generate; dbt docs serve              # linaje navegable

# Exploración ad hoc
duckdb data/fx.duckdb
```

## 8. CI en GitHub Actions

**`ci.yml`** — en cada push:
1. `ruff check` y `ruff format --check`
2. `pytest` (tests unitarios del simulador y de las utilidades)
3. `dbt parse` y `dbt compile` con datos semilla
4. Validación de que las specs de `docs/05` coinciden con los `schema.yml`

**`daily.yml`** — cron diario:
1. Ingesta de las fuentes
2. `dbt build`
3. Publicación de `dbt docs` en GitHub Pages
4. Alerta si algún test falla

> ⚠️ **Trampa: estado en CI**
> El runner de GitHub Actions es efímero: no conserva `data/`. Opciones:
> (a) que la CI diaria solo valide que las fuentes responden y el esquema no ha
> cambiado — barato y suficiente; (b) persistir `data/` en un artefacto o en
> almacenamiento externo. **Este proyecto usa (a)**, y el pipeline completo corre
> en local. Documentarlo así es más honesto que fingir producción.

## 9. Estructura de notebooks

Numerados, y **ninguno contiene lógica de producción** — solo exploran o validan
lo que ya vive en `src/`:

```
notebooks/
├── 01_exploracion_fuentes.ipynb
├── 02_calibracion_simulador.ipynb
├── 03_validacion_simulador.ipynb    ← el que va enlazado en el README
├── 04_eda_demanda.ipynb
├── 05_baselines_forecast.ipynb
├── 06_modelo_cuantiles.ipynb
├── 07_politica_inventario.ipynb
├── 08_aml_exploracion.ipynb
└── 09_evaluacion_rag.ipynb
```

> ⚠️ Los notebooks con salidas hacen los diffs de git ilegibles. `nbstripout`
> como hook de pre-commit limpia las salidas al commitear. Excepción:
> `03_validacion_simulador.ipynb`, que **se commitea con las salidas** porque es
> la evidencia que se enseña.

---

Siguiente: [`04-fuentes-de-datos.md`](04-fuentes-de-datos.md)
