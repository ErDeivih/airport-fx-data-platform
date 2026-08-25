# 19 — Arnés de agentes con DeepSeek: económico, seguro y revisable

> **Decisión de alcance:** DeepSeek Flash se usa como modelo económico para
> tareas acotadas de desarrollo. Codex y Claude se reservan para orientación y
> revisión. El agente acelera el trabajo; nunca adquiere autoridad para decidir
> arquitectura, publicar, gastar, manejar secretos o aceptar su propio código.

## 1. Decisión y límites

El proyecto ya usa Python, `pytest`, `ruff`, dbt y Dagster. La opción coherente
es un **arnés Python pequeño y explícito**, no una plataforma nueva de agentes:

```
tarea escrita → contexto mínimo → DeepSeek Flash → cambio en rama aislada
      → ruff / pytest / dbt → diff legible → revisión humana → commit o descarte
```

DeepSeek documenta compatibilidad con el formato OpenAI y soporte para JSON y
llamadas a herramientas; por tanto el cliente puede configurarse con una URL y
modelo por variables de entorno, sin atar el código a un framework de agentes.
Consulta siempre la [documentación de modelos y precios](https://api-docs.deepseek.com/quick_start/pricing)
antes de recargar saldo: los nombres, límites y tarifas pueden cambiar.

**No se adopta por ahora** LangChain, AutoGen, CrewAI ni un sistema de agentes
autónomos. Añaden estado, dependencias y superficie de ataque antes de demostrar
que un único agente con herramientas limitadas resuelve una tarea real. Si más
adelante hacen falta varios roles, el protocolo se conserva y el framework se
evalúa en un ADR separado.

## 2. Qué puede hacer cada actor

| Actor | Responsabilidad | Puede modificar archivos | Puede publicar o ejecutar acciones externas |
|---|---|---:|---:|
| DeepSeek Flash | Implementación mecánica, tests, explicación de un diff | Solo rama/sandbox y rutas permitidas | No |
| Persona responsable | Define tarea, revisa evidencia, aprueba merge/secretos/coste | Sí | Sí, con decisión explícita |
| Codex / Claude | Diseño, revisión crítica, depuración y aprendizaje | Solo si se les encarga | No por defecto |

El agente no recibe permisos de administrador, credenciales cloud, tokens de
GitHub con escritura, acceso a cuentas ni conectores de correo/Drive. Ninguna
llamada real a un proveedor, despliegue, borrado, `git push`, `git commit` o
instalación de dependencias se ejecuta sin aprobación humana explícita.

## 3. Configuración mínima y secretos

Mantén las variables en `.env` local, ignorado por Git, y versiona únicamente
`.env.example` sin valores. No pongas una clave en un prompt, notebook, log,
captura de pantalla, workflow o fichero de configuración.

```dotenv
# .env.example — valores de ejemplo, nunca una clave real
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash

# Límites locales del arnés, no límites del proveedor
FX_AGENT_MAX_TASKS_PER_RUN=3
FX_AGENT_MAX_TOOL_CALLS=12
FX_AGENT_MAX_OUTPUT_TOKENS=4000
FX_AGENT_MAX_COST_USD_PER_RUN=0.25
FX_AGENT_MAX_COST_USD_PER_DAY=1.00
FX_AGENT_ALLOW_WRITE=false
```

En desarrollo, carga `.env` con `python-dotenv`; en CI usa secretos del gestor
de CI y nunca los imprimas. Usa una clave exclusiva, de saldo limitado, para el
arnés; no reutilices una clave personal o de producción. Rota/revoca de inmediato
una clave expuesta. El hook `detect-secrets` previsto en
[`03-stack-y-entorno.md`](03-stack-y-entorno.md) es obligatorio antes de commits.

> ⚠️ Un `.gitignore` evita un `git add` accidental, pero no impide que un agente
> lea o copie un secreto al texto de una petición. El arnés debe construir su
> contexto desde una lista de archivos permitidos y filtrar `.env`, `data/`,
> credenciales, artefactos y directorios del entorno.

## 4. Presupuesto, concurrencia y límites técnicos

El coste se calcula con tokens de entrada y salida. DeepSeek publica precios en
USD, por eso los límites internos usan USD; una conversión informativa a EUR se
registra aparte con fecha y fuente, pero nunca decide si se supera el límite.
Registra en cada llamada los
campos de uso devueltos por la API, incluido cache hit/miss cuando estén
presentes. La caché de contexto puede reducir coste si se preservan prefijos
idénticos, pero no es una garantía; DeepSeek explica sus reglas en su
[guía de caché](https://api-docs.deepseek.com/guides/kv_cache/).

Empieza con **una tarea y una llamada concurrente**. Aunque el proveedor publique
límites de concurrencia altos, un arnés de aprendizaje no necesita saturarlos:
más paralelismo multiplica coste, conflictos de ficheros y dificultad de
revisión. Trata `429`, `500` y `503` como fallos reintentables con backoff y
jitter, y corta al agotar el presupuesto; los códigos de error oficiales están
en la [referencia de DeepSeek](https://api-docs.deepseek.com/quick_start/error_codes/).

La estimación previa es deliberadamente conservadora:

```
coste_estimado = (input_tokens × precio_input_actual
                   + output_tokens_max × precio_output_actual) / 1_000_000
```

El arnés rechaza la tarea si supera el límite por ejecución o el acumulado del
día. Revisa precios en la página oficial en vez de escribirlos en código: cambian.
Registra moneda, modelo, fecha, presupuesto, estimación y coste real. Un saldo
pequeño es una barrera de seguridad útil, no una molestia.

> ⚠️ Una rama Git separa el historial, pero **no limita permisos de lectura ni
> protege archivos**. El aislamiento real usa un worktree/directorio dedicado y
> una lista positiva aplicada por el propio arnés.

## 5. Herramientas y permisos: lista positiva

El agente recibe herramientas por necesidad, nunca una shell sin límites.

| Nivel | Herramientas permitidas | Uso |
|---|---|---|
| L0 — lectura | listado de archivos, búsqueda textual y lectura de rutas permitidas | Comprender una tarea |
| L1 — edición aislada | parche solo en `src/`, `tests/`, `transform/` o `docs/` | Cambio pequeño en rama/sandbox |
| L2 — verificación | `ruff`, `pytest`, `dbt parse/compile` y validadores locales | Evidencia del cambio |
| Prohibido por defecto | red arbitraria, credenciales, shell destructiva, procesos persistentes, Git remoto, cloud, correo y conectores | Intervención humana |

El primer arnés no necesita plugins externos. Si se incorpora GitHub para crear
un PR, debe ser un conector separado, con permiso de **escritura solo tras
revisión**, repositorio explícito y sin acceso a organizaciones completas. No
instales un plugin solo para que el agente parezca más capaz. Las "skills" del
arnés son documentos versionados: este protocolo, `13-convenciones.md`, la
operación de `16-catalogo-operaciones.md` y el contrato afectado. Se inyectan
como contexto breve, no como una copia completa del repositorio.

## 6. Protocolo de una tarea

1. **Persona:** define un resultado, alcance, rutas permitidas, criterio de
   hecho, comandos de verificación y prohibiciones.
2. **Arnés:** calcula presupuesto, crea identificador y reúne solo contrato,
   tests y archivos necesarios. Si falta una decisión, se detiene.
3. **Agente:** propone o aplica un parche pequeño. No inventa endpoints, tablas,
   cifras ni secretos; marca incertidumbres.
4. **Arnés:** ejecuta verificaciones permitidas y guarda salida resumida. Un
   fallo no se "explica" como éxito.
5. **Persona:** revisa diff, tests, coste y consecuencias. Decide aceptar,
   pedir corrección o descartar. Solo entonces hace commit/PR.

Tarea adecuada: «añade un test unitario que pruebe que el parser rechaza una
divisa sin `rate`; solo `tests/unit/` y `src/fx/schemas/`; ejecuta ese test; no
cambies dependencias». Tarea inadecuada: «termina la fase 1».

## 7. Trazabilidad y evaluación

Por ejecución guarda un JSONL local en `logs/agent_runs/` (ignorado por Git) y
un resumen no sensible en la bitácora cuando produzca un cambio:

```text
run_id, fecha_utc, task_id, git_sha_inicial, modelo, prompt_hash,
archivos_contexto, herramientas_autorizadas, tokens_entrada, tokens_salida,
cache_hit_tokens, coste_estimado, coste_real, comandos_verificacion,
resultado, diff_hash, revisor, decision
```

No guardes prompts o respuestas crudas si contienen datos privados o secretos;
usa hashes y referencias. Mide semanalmente aceptación sin retoque, fallos
detectados por tests, tiempo de revisión, coste por tarea, reintentos y cambios
revertidos. Si aumentan reversiones o tests rotos, reduce alcance/permisos: no
aumentes autonomía.

Crea un conjunto de 10–20 tareas repetibles (tests, documentación, parsers y
modelos dbt), con diff esperado o tests de aceptación. Compara el arnés con una
ejecución manual y conserva fallos útiles en la bitácora. Se evalúa como una
herramienta de ingeniería, no por la fluidez de su explicación.

## 8. Cómo encaja con IA aplicada sin dependencia ciega

El arnés ayuda a construir el sistema; no decide datos ni resultados de negocio.
Los datos reales siguen pasando por contratos, dbt y checks; los sintéticos
siguen siendo reproducibles por semilla. El RAG de fase 7 mantiene corpus,
conjunto dorado y evaluación propios. No mezcles logs del agente con el corpus
normativo ni uses la respuesta de un agente como fuente regulatoria.

La dependencia ciega aparece sin especificación, tests, presupuesto y revisión.
Este diseño conserva el aprendizaje: tú defines el contrato, lees el diff,
ejecutas pruebas, entiendes la decisión y puedes continuar aunque la API caiga.

## 9. Criterio de hecho antes de habilitar escritura

- [ ] `.env` ignorado, `.env.example` sin secretos y escáner de secretos activo.
- [ ] Límite por ejecución y día probado con tarea simulada.
- [ ] Contexto por lista positiva; no se envían `data/` ni `.env`.
- [ ] `FX_AGENT_ALLOW_WRITE=false` es el valor por defecto.
- [ ] El agente solo edita rama/sandbox y ejecuta verificaciones locales.
- [ ] Cada ejecución deja trazabilidad y exige decisión humana de aceptación.
- [ ] Hay tareas de evaluación y revisión de coste/errores tras diez ejecuciones.
