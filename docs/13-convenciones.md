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

**Una rama y un *pull request* por operación, también trabajando solo.** La CI ya
escucha `pull_request`, así que no cuesta nada, y cambia dos cosas que se notan:
el historial deja ver **por qué** entró cada bloque, y la descripción del PR se
convierte en la mini-ADR de esa operación (qué problema resuelve, qué se descartó,
cómo se comprobó). Quien abra el repositorio para evaluarte va a leer eso antes
que el código. Auto-merge con las puertas en verde.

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

**Type hints obligatorios** en toda función pública, **y comprobados**:
`mypy --strict` sobre `src/` es una puerta de la CI. Sin un comprobador, un type
hint es un comentario con sintaxis bonita: puede estar mal y nadie se entera.
`ruff` no comprueba tipos.

Los scripts de `scripts/` quedan fuera del alcance de mypy a propósito: usan
librerías sin tipos publicados y comprobar su firma no aporta nada.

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

Estructura real hoy, que va creciendo con cada operación:

```
tests/
├── fixtures/frankfurter/       # respuestas grabadas, con su origen documentado
├── unit/
│   ├── test_frankfurter_normalize.py
│   ├── test_fx_policy.py       # el guardián semántico: 2 modos, frescura, YAML
│   └── test_io.py              # escritura atómica e idempotencia
└── integration/
    └── test_op01_normalizar_y_validar.py   # normalizador → política
```

Un fichero de test por módulo, con el mismo nombre. Nombre de test = la frase que
describe el comportamiento (`test_un_puente_ya_no_se_confunde_con_un_dato_rancio`),
no `test_funcion_1`.

**Qué merece test unitario:**
- Los perfiles de desagregación suman 1
- La misma semilla produce el mismo output (V6)
- Los importes respetan la denominación mínima
- El mapeo país → ISO2 es exhaustivo
- La escritura atómica no deja ficheros `.tmp`

**Qué no:** las llamadas a APIs externas dentro de la suite (usa fixtures con
respuestas grabadas). Un test que depende de que el INE esté disponible no es un
test, es una alarma.

**Y la alarma hace falta igual.** El modo de fallo número uno de este proyecto es
que una fuente pública cambie de esquema o de URL sin avisar, y eso ninguna
fixture lo detecta. Lo estándar es tener las dos cosas: fixtures en la suite **y**
una *prueba de contrato de red* aparte —marcada `@pytest.mark.red`, excluida por
defecto y ejecutada en un trabajo programado— que no bloquea el merge pero avisa.
Cuando exista el cliente HTTP, el marcador se declara en `pyproject.toml` y la
suite ordinaria corre con `-m "not red"`.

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
# FX_SIM_SEED vive en .env (ver .env.example)
secuencia = np.random.SeedSequence(
    entropy=FX_SIM_SEED,
    spawn_key=(int(fecha.strftime("%Y%m%d")), FLUJO),   # fecha Y flujo
)
rng = np.random.default_rng(secuencia)   # generador local, NO np.random global
```

> ⚠️ **No derives semillas sumando.** `FX_SIM_SEED + AAAAMMDD` parece inofensivo y
> tiene dos problemas: días contiguos dan semillas contiguas, que según el
> generador producen estados iniciales correlacionados, y cualquier otro esquema
> que sume al mismo valor base colisiona con éste. `SeedSequence` está hecha
> exactamente para esto: hashea y descorrelaciona, y `spawn_key` deja declarar de
> qué depende cada flujo — que es también lo que exige el pipeline: la semilla
> depende de la fecha **y del flujo**.

> ⚠️ **Lo que la semilla no cubre.** `random_state` de scikit-learn y LightGBM va
> aparte. Y ni DuckDB ni dbt garantizan el orden de las filas sin `ORDER BY`: si
> algo depende del orden (un hash de fila, un muestreo), hay que ordenarlo
> explícitamente o dejará de ser reproducible sin previo aviso.

> ⚠️ **`np.random.seed()` global está prohibido en este proyecto.** Es estado
> compartido: cualquier librería que consuma números aleatorios altera tu
> secuencia, y el resultado deja de ser reproducible sin que te enteres. Usa
> siempre `default_rng()` con un generador local.

## 6 bis. Tiempo, dinero y relojes

**Dinero.** `DECIMAL`, nunca `float`. Sin redondeos intermedios: se redondea una
vez, al presentar, y con los decimales que declare la divisa (`dim_divisa`; el yen
tiene cero, el dinar kuwaití tres).

**Relojes.** Todo instante se almacena en **UTC**, con columna aparte para la hora
local si hace falta. Nada de *datetimes* ingenuos. Importa más de lo que parece
aquí: Canarias está en otro huso que la Península, las APIs devuelven UTC, la
ejecución diaria está declarada en hora local y los cambios de hora de marzo y
octubre producen errores de una hora que nadie detecta hasta que alguien compara
dos aeropuertos.

**Excepciones.** Además de ser específicas, conservan la causa:
`raise MiError(...) from exc`. Sin el `from`, se pierde la traza real y se depura
a ciegas.

## 7. Checklist antes de cada commit

- [ ] `ruff check` y `ruff format` sin cambios pendientes
- [ ] `mypy` en verde
- [ ] `pytest` en verde
- [ ] `dbt build` en verde si tocaste modelos
- [ ] Documentación actualizada **en este mismo commit** si cambió el comportamiento
- [ ] Sin secretos, sin datos personales, sin rutas absolutas de tu máquina
- [ ] Mensaje de commit que explica el porqué, en español y con **cuerpo**
- [ ] Si el cambio rompe un contrato, `!` en el tipo o `BREAKING CHANGE:` en el pie
- [ ] Entrada de bitácora con su campo `Tiempo:` relleno

---

Siguiente: [`14-glosario.md`](14-glosario.md)
