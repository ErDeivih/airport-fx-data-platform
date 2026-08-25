# 13 — Convenciones

## 1. Nombres

### Ficheros y módulos

| Elemento | Convención | Ejemplo |
|---|---|---|
| Módulos Python | `snake_case`, en inglés | `frankfurter.py` |
| Clases | `PascalCase` | `SimuladorTransacciones` |
| Funciones | `snake_case`, verbo primero | `generar_dia()` |
| Constantes | `MAYUSCULAS` | `UMBRAL_REPORTE_EUR` |
| Notebooks | `NN_descripcion.ipynb` | `03_validacion_simulador.ipynb` |
| Configuración | `snake_case.yml` | `parametros_simulador.yml` |

### Modelos dbt

```
stg_<fuente>__<entidad>     staging (silver)   → stg_ine__frontur_turistas
int_<descripcion>           intermedios        → int_demanda_potencial_mensual
dim_<entidad>               dimensiones        → dim_oficina
fct_<proceso>               hechos             → fct_transacciones
br_<a>_<b>                  tablas puente      → br_festivo_pais
```

> 💡 **El doble guion bajo en staging** (`stg_ine__frontur`) separa la fuente de
> la entidad. Es la convención oficial de dbt y con 20 modelos se agradece mucho.

### Columnas

Ver [`05-modelo-de-datos.md §0`](05-modelo-de-datos.md#0-convenciones-transversales).
Resumen: `snake_case` en español, `_sk`/`_nk` para claves, `es_` para booleanos,
`_` inicial para metadatos técnicos.

## 2. Git

### Ramas

```
main            siempre funcional, siempre publicable
feat/<nombre>   una funcionalidad
fix/<nombre>    una corrección
docs/<nombre>   solo documentación
```

### Commits — *conventional commits*

```
<tipo>(<ámbito>): <descripción en imperativo>

[cuerpo opcional: EL PORQUÉ, no el qué]
```

| Tipo | Uso |
|---|---|
| `feat` | Funcionalidad nueva |
| `fix` | Corrección |
| `docs` | Documentación |
| `refactor` | Cambio sin alterar el comportamiento |
| `test` | Tests |
| `chore` | Dependencias, config |
| `perf` | Rendimiento |

**Ejemplos buenos:**

```
feat(ingest): añadir paginación a la ingesta del INE

La API devuelve máximo 500 filas por página y estábamos perdiendo
datos en silencio para tablas con más de 500 combinaciones
país × mes. Verificado contra la tabla 10822: 7.812 filas reales
frente a las 500 que traíamos.

fix(sim): derivar la semilla de la fecha en vez de usar una global

Con semilla global, regenerar un día alteraba todos los posteriores,
lo que rompía la idempotencia del simulador.

docs(fuentes): corregir Frankfurter v1 → v2

v1 solo cubre las 31 divisas de referencia del BCE y omite MAD, ARS
y el resto de exóticas sin dar error.
```

> 💡 **El cuerpo del commit explica el porqué.** El qué ya está en el diff. Un
> historial donde cada commit justifica su decisión es, en sí mismo, parte del
> portfolio: un revisor técnico lo lee y ve cómo piensas.

### `.gitignore`

```gitignore
# Datos: se ignora todo MENOS las semillas versionadas
data/*
!data/seeds/
data/seeds/*
!data/seeds/**

.venv/
__pycache__/
*.duckdb
.env
target/          # dbt
dbt_packages/
logs/
.ipynb_checkpoints/
muestras/        # ficheros de muestra de las fuentes, pueden pesar
powerbi/*.pbix   # salvo el final, y sin datos dentro
```

> ⚠️ **La trampa del `!` en `.gitignore`.** Lo intuitivo sería escribir
> `data/**` seguido de `!data/seeds/**`. **No funciona**, y Git no avisa: la
> documentación oficial dice que *no es posible volver a incluir un fichero si un
> directorio padre suyo está excluido*. Con `data/**` el propio directorio
> `data/seeds` queda excluido, Git ni siquiera desciende a mirar dentro, y la
> negación no se aplica nunca.
>
> 🔒 **Comprobado en la auditoría del 19-08-2026** con un repo de prueba: con el
> patrón intuitivo, `data/seeds/festivos.csv` **no se versiona**; con el patrón
> de arriba, sí. Hay que **reincluir el directorio antes que su contenido**.
>
> **Verifícalo tú también, cuesta cinco segundos:**
> ```powershell
> git check-ignore -v data/seeds/festivos_paises_emisores.csv
> ```
> Si no imprime nada, el fichero **sí** se versiona (que es lo que queremos). Si
> imprime la regla que lo excluye, el patrón está mal.
>
> 💡 **Por qué importa aquí más que en otros proyectos**: las semillas de
> festivos escolares británicos y zonas francesas se escriben a mano, son de
> altísimo valor predictivo y **no se pueden regenerar desde ninguna API**. Si no
> están en git, se pierden.

## 3. Código

### Estilo

`ruff` con la configuración de [`03-stack-y-entorno.md`](03-stack-y-entorno.md).
`ruff format` antes de cada commit. La CI lo exige; la automatización local con
`pre-commit` está planificada, no implementada todavía.

### Tipado

**Type hints obligatorios** en toda función pública.

```python
def generar_dia(self, fecha: date, *, semilla: int | None = None) -> pl.DataFrame:
    ...
```

### Docstrings

Solo donde aportan. Un docstring que repite el nombre de la función es ruido.
**Donde sí aportan siempre: cuando hay una decisión no obvia.**

```python
def calcular_volatilidad(df: pl.DataFrame, ventana: int = 30) -> pl.DataFrame:
    """Volatilidad entre observaciones comparables del mismo proveedor.

    La serie blended de Frankfurter combina proveedores y calendarios. Los
    valores rellenados para valoración diaria no son observaciones de mercado y
    no pueden entrar en esta estimación.
    """
```

### Errores

Excepciones específicas, nunca `except:` a secas.

```python
class FuenteNoDisponibleError(Exception): ...
class EsquemaInvalidoError(Exception): ...
class ReconciliacionFallidaError(Exception): ...
```

### Configuración

**Ningún número mágico en el código.** Todo parámetro de negocio va a YAML, con
comentario que lo justifique.

```python
# ❌
if importe > 1000:

# ✅
if importe > config.umbral_reporte_eur:
```

## 4. Tests

```
tests/
├── unit/
│   ├── test_simulador.py       # perfiles suman 1, semilla reproducible…
│   ├── test_schemas.py
│   └── test_utils.py
├── integration/
│   └── test_pipeline_dia.py    # un día extremo a extremo con datos falsos
└── data/
    └── test_reconciliacion.py  # sintético ≈ oficial
```

**Qué merece test unitario:**
- Los perfiles de desagregación suman 1
- La misma semilla produce el mismo output (V6)
- Los importes respetan la denominación mínima
- El mapeo país → ISO2 es exhaustivo
- La escritura atómica no deja ficheros `.tmp`

**Qué no:** las llamadas a APIs externas (usa fixtures con respuestas grabadas).
Un test que depende de que el INE esté disponible no es un test, es una alarma.

## 5. Documentación

- **Los documentos de `docs/` son contratos.** Cambiar el comportamiento sin
  actualizar la spec es un bug.
- **Un endpoint verificado lleva la fecha de verificación.**
- **Nunca inventes un endpoint, un id de tabla o una cifra.** Si no lo has
  comprobado, escribe explícitamente que está pendiente de verificar. Un hueco
  declarado es infinitamente mejor que un dato falso: el hueco se rellena, el
  dato falso te hace construir tres semanas sobre arena.
- **Los avisos ⚠️ 💡 🎯 🔒** siguen la convención de [`docs/README.md`](README.md).

## 6. Reproducibilidad

Toda aleatoriedad se deriva de una semilla documentada:

```python
FX_SIM_SEED = 20260819                       # en .env
semilla_dia = FX_SIM_SEED + int(fecha.strftime("%Y%m%d"))
rng = np.random.default_rng(semilla_dia)     # generador local, NO np.random global
```

> ⚠️ **`np.random.seed()` global está prohibido en este proyecto.** Es estado
> compartido: cualquier librería que consuma números aleatorios altera tu
> secuencia, y el resultado deja de ser reproducible sin que te enteres. Usa
> siempre `default_rng()` con un generador local.

## 7. Checklist antes de cada commit

- [ ] `ruff check` y `ruff format` sin cambios pendientes
- [ ] `pytest` en verde
- [ ] `dbt build` en verde si tocaste modelos
- [ ] Documentación actualizada **en este mismo commit** si cambió el comportamiento
- [ ] Sin secretos, sin datos personales, sin rutas absolutas de tu máquina
- [ ] Mensaje de commit que explica el porqué

---

Siguiente: [`14-glosario.md`](14-glosario.md)
