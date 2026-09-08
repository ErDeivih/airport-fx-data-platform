# 15 — Preparación: qué haces tú y qué hago yo

> Este documento existe para que, cuando empecemos a programar, **no haya ninguna
> sorpresa**. Todo lo que no puedo comprobar desde aquí está listado abajo con su
> criterio exacto de éxito o fallo.

## 0. Reparto de trabajo

| Lo haces tú | Lo hago yo |
|---|---|
| Instalar y verificar el entorno en tu Windows | Escribir el código, comentado y explicado |
| Comprobar lo que solo se ve en tu máquina (Power BI, Dagster en Windows) | Diseñar esquemas, contratos y tests |
| Conseguir las URLs de Dataestur con el generador del portal | Escribir la bitácora de cada etapa |
| Crear el repo y las cuentas | Documentar decisiones y trampas |
| Decidir el alcance (cuántas oficinas, divisas, años) | Recomendarte un alcance y sus implicaciones |

**Tiempo total de tu parte: ~2 horas.** Merece la pena hacerlo entero antes de
escribir la primera línea de código.

---

## A. Instalación (≈40 min)

### A1. Python 3.12+

```powershell
winget install Python.Python.3.12
python --version
```
✅ **Éxito:** imprime `Python 3.12.x` o superior.

### A2. Git

```powershell
winget install Git.Git
git --version
git config --global user.name "Tu Nombre"
git config --global user.email "tu@email.com"
```

### A3. uv

```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
uv --version
```
✅ Si `uv` no se reconoce, cierra y abre PowerShell (falta refrescar el PATH).

### A4. Power BI Desktop

Desde la Microsoft Store (se actualiza solo) o desde la web de Microsoft.
✅ **Éxito:** abre y muestra la pantalla de inicio.

### A5. VS Code + extensiones (recomendado)

```powershell
winget install Microsoft.VisualStudioCode
```
Extensiones: **Python**, **Ruff**, **dbt Power User**, **Jupyter**, **Rainbow CSV**.

### A6. Prueba de fuego del stack

```powershell
mkdir F:\aprendizaje\datos-e-ia\fx-aeropuertos-test
cd F:\aprendizaje\datos-e-ia\fx-aeropuertos-test
uv venv
.\.venv\Scripts\Activate.ps1
uv pip install duckdb polars pyarrow dbt-core dbt-duckdb dagster dagster-webserver
python -c "import duckdb, polars, pyarrow; print('núcleo OK')"
dbt --version
dagster --version
```
✅ **Éxito:** las tres líneas responden sin error.
⚠️ Si algo falla, **cópiame el error entero** — no lo arregles a ciegas.

---

## B. Verificaciones que solo puedes hacer tú (≈40 min)

Estas son las que no puedo comprobar desde aquí, y **cada una tiene un plan B**
por si falla. Ninguna es bloqueante; solo cambian decisiones de diseño.

### B1. ¿Lee Power BI ficheros Parquet? ⭐ la más importante

La documentación pública del conector de carpeta no lo confirma explícitamente,
así que hay que verlo en tu máquina.

```powershell
# Genera un parquet de prueba
python -c "import polars as pl; pl.DataFrame({'fecha':['2026-01-01','2026-01-02'],'divisa':['GBP','USD'],'importe':[100.5,200.25]}).write_parquet('prueba.parquet')"
```

Luego, en Power BI Desktop:
1. `Obtener datos` → busca **"Parquet"** en el cuadro de búsqueda.
2. Si aparece, selecciónalo y abre `prueba.parquet`.
3. Prueba también `Obtener datos` → **Carpeta** → la carpeta que contiene el fichero.

| Resultado | Qué significa | Plan |
|---|---|---|
| ✅ Conector Parquet presente y carga bien | Perfecto | Seguimos con el plan |
| 🟠 Carga el fichero suelto pero **Carpeta → Combinar** falla | Limitación conocida en algunas versiones | Exportamos **un parquet por tabla**, no carpetas particionadas |
| ❌ No hay conector Parquet | Versión antigua o restricción | **Plan B:** exportamos la capa gold a **CSV UTF-8** o instalamos el **driver ODBC de DuckDB** |

📝 **Dime cuál de los tres es**, y si aparece algún aviso raro al cargar.

### B2. ¿Funciona Dagster en Windows?

```powershell
mkdir dagster-test; cd dagster-test
@"
from dagster import asset, Definitions

@asset
def hola() -> str:
    return "funciona"

defs = Definitions(assets=[hola])
"@ | Out-File -Encoding utf8 defs.py

dagster dev -f defs.py
```
Abre `http://localhost:3000` y materializa el asset `hola`.

| Resultado | Plan |
|---|---|
| ✅ Arranca la web y el asset se materializa | Perfecto |
| ❌ Error de arranque, de permisos o de puerto | **Plan B:** WSL2, o empezar con scripts + GitHub Actions y meter Dagster en la semana 2 |

> ⚠️ La CLI de Dagster ha ido cambiando (existe también `dg dev`). Si `dagster dev`
> no existe en tu versión, prueba `dg dev` y **dímelo**, para fijar el comando
> correcto en toda la documentación.

### B3. ¿Está disponible el formato PBIP?

En Power BI Desktop: `Archivo → Opciones y configuración → Opciones →
Características de vista previa` → busca **"Power BI Project (.pbip)"**.

| Resultado | Plan |
|---|---|
| ✅ Existe la opción | Actívala. Es lo que permite versionar el modelo en git |
| ❌ No aparece | Versionamos solo el `.pbix` y documentamos las medidas en `powerbi/medidas.md` |

### B4. Prueba de acceso a las fuentes desde tu red

Algunas redes corporativas o algunos antivirus bloquean llamadas salientes.

```powershell
uv run --frozen python -X utf8 scripts/preflight.py --network
curl.exe "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/10822?nult=2&tip=A"
```
✅ **Éxito:** el preflight compara el catálogo remoto con la política sin
descargar tasas; la segunda llamada devuelve JSON no vacío del INE. Ambos accesos
se verificaron desde esta máquina el 08-09-2026 (HTTP 200).
⚠️ Si el INE devuelve un error 403, prueba a añadir cabecera de *User-Agent*.
Dímelo y lo dejamos resuelto en el código de ingesta.

### B5. Ollama (solo si haremos la fase 7 — RAG)

```powershell
winget install Ollama.Ollama
ollama pull qwen2.5:7b
ollama run qwen2.5:7b "Responde solo: OK"
```
✅ **Éxito:** responde. Necesita ~5 GB de disco y va mucho mejor con GPU.
Si no tienes GPU, funciona pero lento — es aceptable para evaluar 50 preguntas.

📝 **Dime también cuánta RAM y qué GPU tienes** (si la hay), y cuánto espacio
libre queda en `F:`. Condiciona el alcance de las fases 6 y 7.

---

## C. Cuentas y repositorio (≈15 min)

### C1. GitHub

- [ ] Cuenta creada
- [ ] Repositorio **público** llamado `fx-aeropuertos` (o el nombre que prefieras)
- [ ] Clonado en `F:\aprendizaje\datos e ia\`

> 💡 **Público desde el primer commit.** El historial que muestra la evolución
> del proyecto forma parte del portfolio. Un repo que aparece de golpe con un
> único commit de 200 ficheros levanta sospechas razonables.

### C2. Kaggle (solo para la fase 6 — AML)

- [ ] Cuenta creada
- [ ] Descargado **SAML-D** (Berkan Oztas)
- [ ] Opcional: **IBM AML**, variante HI-Small (las Large no aportan aquí)

No corre prisa: hace falta en la semana 6.

---

## D. Lo que hay que conseguir a mano (≈25 min) ⭐

Esto es lo único que **no puedo hacer yo** y que **bloquea parte de la semana 1**.

### D1. URLs de la API de Dataestur

La documentación pública **no publica un patrón de endpoint estable**: las URLs
se generan desde el propio portal. Por eso no las he inventado.

1. Entra en `https://www.dataestur.es/apidata/`
2. Localiza los conjuntos de datos y pulsa **"Pruébalo"**
3. Define los parámetros y ejecuta
4. El portal genera el **`curl` y la Request URL** → cópialos
5. Pégamelos, o guárdalos en `config/dataestur_endpoints.yml`

**Los que interesan, por orden de prioridad:**

| Prioridad | Dataset | Para qué |
|---|---|---|
| 1 | Gasto turístico por país emisor | Calibrar el simulador |
| 2 | Llegadas de turistas internacionales | Contraste con INE |
| 3 | Valores climatológicos | Variable predictora |
| 4 | Capacidad aérea programada (si está en tabla, no en PDF) | Variable adelantada |

> ⚠️ **Lo que NO buscamos ahí: pasajeros por aeropuerto.** Comprobado el
> 19-08-2026: los informes de transporte aéreo de Dataestur son **PDF**, vienen de
> **ForwardKeys** y son una **muestra**, no el tráfico total. Los pasajeros salen
> de **AENA**. Ver [`04-fuentes §3 y §3 bis`](04-fuentes-de-datos.md#3-aena--pasajeros-por-aeropuerto--fuente-principal-de-tráfico).

### D2. Un informe mensual de AENA, de muestra

Necesito ver la **estructura real** del fichero para escribir el parser sin
adivinar.

1. Entra en `https://www.aena.es/es/estadisticas/informes-mensuales.html`
2. Descarga **un** informe mensual en **XLSX** (julio de 2026 ya fue perfilado)
3. Ponlo en `F:\aprendizaje\datos e ia\muestras\`

📝 La estructura ya se verificó el 05-09-2026: `Ranking mensual` frente a
acumulado, bloques pasajeros/operaciones/carga, totales y redes de tres países.
Antes del parser se recorta una fixture legal y pequeña que conserve esos casos.

> 💡 **Fíjate también en cómo se construye la URL de descarga** al pulsar sobre un
> mes. Si sigue un patrón (`..._Junio_2026.xls`), la ingesta se automatiza sin
> escrapear el listado, que es mucho más robusto.

### D3. Confirmar cómo se localizan las tablas del INE

Ejecuta y pégame el resultado (o guárdalo en `muestras/`):

```powershell
curl.exe "https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/FRONTUR?det=2&tip=A" -o muestras\tablas_frontur.json
curl.exe "https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/EGATUR?det=2&tip=A" -o muestras\tablas_egatur.json
curl.exe "https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/ETR?det=2&tip=A" -o muestras\tablas_etr.json
```

EGATUR 24746 y ETR 12497 ya están fijadas. Falta localizar los ids exactos de
FRONTUR por CCAA/vía y congelar variables/unidades. Un HTTP 200 con cuerpo vacío
se considera error de fuente, no catálogo vacío válido.

---

## E. Decisiones que te tocan a ti

### E1. Alcance del universo simulado

| Opción | Oficinas | Divisas | Años | Transacciones | RAM | Recomendación |
|---|---|---|---|---|---|---|
| Ligera | 10 | 20 | 4 | ~3–6 M | 8 GB | Si vas justo de máquina |
| **Media** | **25** | **40** | **8** | **~15–30 M** | **16 GB** | **Recomendada** |
| Amplia | 40 | 60 | 8 | ~30–50 M | 32 GB | Solo si te sobra máquina |

> 💡 **El rango no es imprecisión: es la asimetría del negocio.** El número de
> transacciones depende de cuántas oficinas sean hubs y cuántas regionales. Un
> hub grande hace 1.000–3.000 operaciones al día; una oficina regional en
> temporada baja, 5–40. Ver la tabla de distribución esperada en
> [`05-modelo-de-datos §5`](05-modelo-de-datos.md#5-volúmenes-estimados).

**La arquitectura es idéntica en las tres.** Solo cambia el tiempo de generación
y de refresco. Empezar por la ligera y escalar después es perfectamente válido.

### E2. ¿Hacemos las fases 6 y 7?

Mi recomendación: **decídelo al cerrar el MVP**, no ahora. Publica primero las
fases 1–5 y añade después. Si te fuerzas a decidir hoy, decidirás con menos
información de la que tendrás entonces.

### E3. Nombre del repositorio

`fx-aeropuertos` es descriptivo pero castellano-inglés mezclado. Alternativas:
`fx-treasury-airports`, `divisa-aeropuertos`, `airport-fx-demand`. Es tuyo:
elige el que te resulte cómodo de decir en una entrevista.

---

## F. Riesgos abiertos y su plan B

Todo lo que podría torcerse, con su mitigación ya pensada. **Ninguno es
bloqueante.**

| # | Riesgo | Prob. | Impacto | Plan B |
|---|---|---|---|---|
| R1 | Power BI no lee parquet en tu versión | Baja | Medio | Exportar a CSV, o driver ODBC de DuckDB |
| R2 | Dagster da problemas en Windows | Media | Medio | WSL2, o scripts + GitHub Actions al principio |
| R3 | El XLS de AENA es un infierno de parsear | **Alta** | Medio | Medio día presupuestado; control cruzado con Eurostat `avia_paoc` |
| R4 | Las URLs de Dataestur no dan lo que esperamos | Media | Bajo | Solo aporta calibración y clima; el núcleo no depende de ello |
| R5 | El INE bloquea peticiones automáticas | Baja | Alto | User-Agent identificable, baja concurrencia, caché en bronze |
| R6 | El IPF no converge por marginales inconsistentes | Media | Medio | Reescalar marginales al total común y registrar el ajuste |
| R7 | El simulador resulta circular y el forecast acierta demasiado | Media | **Alto** | Las 4 mitigaciones de [`06-simulador §7`](06-simulador.md#7-evitar-la-circularidad) + techo teórico documentado |
| R8 | `avia_par_es` sigue dando timeout | **Alta** | Bajo | Ya descartado del núcleo; *bulk download* si se quiere |
| R9 | El proyecto se alarga y no se publica | Media | **Muy alto** | Congelar alcance del MVP al cerrar el Ciclo 4; no publicar resultados si fallan reconciliación, seguridad u honestidad |

> 💡 **R9 es el riesgo más grave de la lista**, y es de comportamiento, no
> técnico. Los proyectos de portfolio no mueren por fallos técnicos: mueren por
> no terminarse.

---

## G. Checklist final antes de empezar la semana 1

```
INSTALACIÓN
[x] A1  Python 3.12+
[x] A2  Git configurado
[x] A3  uv
[ ] A4  Power BI Desktop
[ ] A5  VS Code + extensiones
[x] A6  Puertas actuales + preflight local/de red sin errores

VERIFICACIONES (dime el resultado de cada una)
[ ] B1  Power BI ↔ Parquet          → resultado: ______
[ ] B2  Dagster en Windows          → resultado: ______
[ ] B3  PBIP disponible             → resultado: ______
[x] B4  Acceso a Frankfurter e INE  → HTTP 200 el 08-09-2026
[ ] B5  Ollama (opcional)           → resultado: ______
[ ] --  RAM / GPU / disco libre     → resultado: ______

CUENTAS
[x] C1  Repo GitHub público creado y clonado
[ ] C2  Kaggle (puede esperar a la semana 6)

MATERIAL (esto me bloquea a mí)
[ ] D1  URLs de Dataestur
[x] D2  Estructura de un XLSX mensual AENA perfilada; fixture recortada pendiente
[ ] D3  FRONTUR por CCAA/vía pendiente; EGATUR 24746 y ETR 12497 identificadas

DECISIONES
[ ] E1  Alcance elegido: ______
[x] E2  OP-01 empieza con 8 divisas: ECB para 7 y BAM para MAD; 3 pendientes
[x] E3  Nombre del repo: airport-fx-data-platform
```

**OP-01 ya puede empezar.** A4/A5 son comodidad de trabajo y B1–B3 pertenecen a
capas posteriores; no bloquean la primera descarga de siete días. D1–D3 tampoco
bloquean OP-01 y se resuelven justo antes de su fuente correspondiente.

---

Siguiente: [`16-catalogo-operaciones.md`](16-catalogo-operaciones.md)
