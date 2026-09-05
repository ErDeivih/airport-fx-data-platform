# 00 — Visión y negocio

## 1. El problema, en una frase

Una operadora de cambio de divisa en aeropuertos tiene que decidir, cada día y
para cada una de sus oficinas, **cuánto efectivo mantener de cada moneda**. Esa
decisión se toma bajo incertidumbre y con costes de error asimétricos.

Hay dos flujos distintos:

- **VENTA_DIVISA:** una persona que sale de España compra GBP a la oficina; baja
  el stock GBP y entra EUR.
- **COMPRA_DIVISA:** una visitante británica entrega GBP y recibe EUR; sube el
  stock GBP y baja el stock EUR.

Confundirlos invertiría la señal de inventario sin provocar ningún error de
código. FRONTUR explica principalmente el segundo; ETR/FAMILITUR se incorpora
para aproximar el primero.

## 2. Por qué es un problema difícil de verdad

Un mostrador en la T4 de Barajas con 40.000 £ paradas tiene:

- **Coste de capital**: ese dinero no rinde nada.
- **Riesgo de tipo de cambio**: si la libra se deprecia un 2 %, ha perdido 800 €
  sin haber hecho nada.
- **Coste de custodia y transporte**: seguros, valija, personal.
- **Riesgo operativo**: efectivo físico en un aeropuerto.

Y un mostrador **sin** libras tiene:

- **Venta perdida**, con su margen.
- Y —esto es lo específico del canal aeropuerto— **el cliente no vuelve mañana**.
  Se ha subido a un avión. En un banco de barrio la venta perdida se recupera; en
  una terminal, no.

> 💡 **Por qué esto define todo el proyecto**
> Los dos errores no cuestan lo mismo. Si quedarse corto cuesta 9 veces más que
> sobrar, la cantidad óptima **no es la demanda media prevista**: es un cuantil
> alto de la distribución de la demanda. Eso convierte el problema de "predecir
> un número" en "estimar una distribución y tomar una decisión sobre ella", que
> es un proyecto sustancialmente más serio. Desarrollado en
> [`08-forecasting.md`](08-forecasting.md).

## 3. La escala del problema

En una operadora internacional pueden existir decenas o cientos de oficinas y
decenas de divisas. La escala exacta depende de la empresa y no se usa como dato
de este proyecto.

**Alcance de referencia del proyecto completo:** 25 oficinas × 40 divisas =
**1.000 series oficina–divisa**. El MVP de aprendizaje empieza con 5 oficinas ×
8–10 divisas. Incluso 1.000 decisiones diarias, con jerarquías y demanda
intermitente, ya justifican automatización; no hace falta inflar el volumen para
demostrarlo.

Y es un problema **jerárquico y disperso**: la demanda de baht tailandés en un
aeropuerto regional es cero casi todos los días con picos ocasionales; la de
libras en Málaga es masiva y estacional. El mismo modelo no sirve para las dos.

## 4. Preguntas de negocio que el proyecto debe responder

Estas son el criterio de éxito. Si al final el sistema no las contesta, el
proyecto no está terminado por muchas líneas de código que tenga.

### Analíticas (Fase 4 — Power BI)

| # | Pregunta | Por qué importa |
|---|---|---|
| A1 | ¿Qué divisas concentran el 80 % de la demanda por aeropuerto? | Dónde poner la atención de gestión |
| A2 | ¿Cómo cambia la mezcla de divisas entre julio y noviembre? | Estacionalidad del inventario |
| A3 | ¿Qué oficinas tienen la demanda más volátil (CV)? | Dónde hace falta más colchón |
| A4 | ¿Qué proporción del volumen depende del top-5 de divisas? | Concentración = riesgo |
| A5 | ¿Cómo se reparte la demanda por franja horaria y día de la semana? | Dimensionamiento de turnos |

### Predictivas y de decisión (Fase 5)

| # | Pregunta | Por qué importa |
|---|---|---|
| P1 | ¿Cuánta demanda de divisa D habrá en la oficina O en los próximos 14 días? | Base de todo |
| P2 | ¿Qué **cuantil** corresponde a los costes y al objetivo de servicio? | Determina el inventario; p90 es solo un escenario |
| P3 | ¿Cuánto efectivo inmovilizado ahorra una política basada en cuantiles frente a la heurística actual, a igual nivel de servicio? | **El número que vende el proyecto** |
| P4 | ¿Qué variables explican la demanda? ¿Manda el calendario, la capacidad aérea o el tipo de cambio? | Interpretabilidad |
| P5 | ¿Cuánto aportan las compras orgánicas de divisa a cubrir las ventas antes de pedir reposición? | Evita sobredimensionar efectivo |

### Cumplimiento (Fases 6–7)

| # | Pregunta | Por qué importa |
|---|---|---|
| C1 | De las 100 alertas que el equipo puede revisar hoy, ¿cuántas son realmente sospechosas? | La métrica operativa real del AML |
| C2 | ¿Por qué se ha marcado esta operación concreta? | En entorno regulado, sin explicación no hay reporte |
| C3 | ¿Qué obligación de identificación aplica a esta operación, y en qué artículo se apoya? | Trazabilidad normativa |

## 5. Los KPIs del sistema

| KPI | Definición | Objetivo |
|---|---|---|
| **Tasa de demanda atendida (fill rate)** | Demanda satisfecha / demanda total | Objetivo a contrastar: ≥ 97,5 % |
| **Probabilidad sin ruptura (cycle service)** | % de días sin ruptura | Reportar; no confundir con fill rate |
| **Efectivo medio inmovilizado** | Media del saldo diario en € | Minimizar sujeto al anterior |
| **Rotación** | Demanda anual / efectivo medio | Maximizar |
| **MASE del forecast** | Error relativo al naive estacional, solo si su denominador > 0 | < 1,0 por segmento elegible; series degeneradas se reportan aparte |
| **Pinball loss @ q90** | Calidad del cuantil de decisión | Mejor que el cuantil empírico histórico |
| **Precisión @ 100 alertas** | Alertas AML reales entre las 100 de mayor score | Reportada, no optimizada a ciegas |

## 6. Fuera de alcance (declarado a propósito)

Decir qué **no** haces es señal de criterio, no de pereza. Este proyecto **no**
aborda:

- **Pricing del spread**. Es el otro gran problema del sector, pero requiere
  datos de elasticidad de demanda que no se pueden simular con credibilidad.
- **Logística física de billetes** entre oficinas y países (vehicle routing).
  Problema de optimización interesante, proyecto distinto.
- **Tiempo real**. Todo el sistema es batch diario. El streaming aquí sería
  complejidad sin demanda de negocio: el inventario se decide una vez al día.
- **Cobertura de riesgo de tipo de cambio** (hedging). Se cuantifica el riesgo,
  no se propone la estrategia de cobertura.

> 🎯 **Entrevista**
> «Es un problema de inventario periódico bidireccional con demanda intermitente;
> uso el *newsvendor* como baseline didáctico. Reconstruí
> el dominio con fuentes públicas del INE, AENA y proveedores institucionales de
> tipos de cambio, generé la capa transaccional
> con un simulador validado contra los agregados oficiales, y el entregable no es
> un modelo sino una política de inventario evaluada en euros: cuánto efectivo
> ahorras a igual nivel de servicio.»

## 7. Nota ética y legal

- Ninguna fuente de este proyecto pertenece a ninguna empresa concreta. Todo es
  dato público oficial o sintético.
- No se hace scraping de webs de operadores ni de sus tipos de cambio publicados.
- El proyecto se presenta y se nombra como **problema genérico del sector**, no
  como análisis de una compañía. Es más honesto, evita cualquier incomodidad
  legal, y —en la práctica— transmite más criterio profesional.

---

Siguiente: [`01-conceptos-fundamentales.md`](01-conceptos-fundamentales.md)
