# 08 — Forecasting y política de tesorería

> Esta fase es la que decide si el proyecto es "otro forecast más" o un trabajo
> de decisión bajo incertidumbre. La diferencia está en el planteamiento, no en
> el modelo.

## 1. Planteamiento: no es un problema de predicción

**La pregunta que responde el sistema no es** «¿cuánta demanda habrá mañana?».
Es:

> **¿Cuánto efectivo de cada divisa debe haber mañana en cada oficina?**

Predecir es un **medio**. La salida del sistema es una **decisión**, y la métrica
final está en **euros**, no en unidades de error.

En este documento, **demanda significa exclusivamente `VENTA_DIVISA` solicitada
por clientes**: divisa extranjera que sale del stock. `COMPRA_DIVISA` es una
entrada orgánica incierta y se pronostica aparte. FRONTUR/EGATUR informan sobre
esta entrada; ETR/FAMILITUR informa sobre la salida. El saldo neto no sustituye
a ninguna de las dos series porque elimina la secuencia y oculta rupturas.

## 2. El modelo de costes

Dos errores, precios distintos:

| Error | Coste | Símbolo |
|---|---|---|
| **Sobra** efectivo | Capital inmovilizado + riesgo FX + custodia + transporte | `h` por € y día |
| **Falta** efectivo | Margen perdido, y el cliente **no vuelve** (se ha ido en avión) | `p` por € |

Con `p ≫ h`, la cantidad óptima **no es la media prevista**.

### El problema del vendedor de periódicos (*newsvendor*)

Clásico de investigación operativa. Si la demanda `D` de **un único ciclo**
tiene distribución `F`, coste unitario de falta `p` y coste unitario acumulado
de sobrante durante ese mismo ciclo `h_ciclo`, la cantidad óptima es:

```
q* = F⁻¹( p / (p + h_ciclo) )
```

El cociente `p/(p+h_ciclo)` se llama **ratio crítico** y es el **cuantil**
que hay que pedir.

| Si quedarse corto cuesta… | Ratio crítico | Cuantil objetivo |
|---|---|---|
| 3× lo que cuesta sobrar | 0,75 | **p75** |
| 9× | 0,90 | **p90** |
| 19× | 0,95 | **p95** |

**Consecuencia que reorganiza todo el modelado:**

> El modelo **no debe predecir un número. Debe predecir una distribución** — o al
> menos varios cuantiles.

🔒 **Comprobado numéricamente** (`scripts/validar_diseno.py`, V4). En el ejemplo
abstracto de un periodo, con demanda log-normal y `p/h_ciclo = 9`:

| Política | Coste esperado | Probabilidad sin ruptura |
|---|---|---|
| Pedir la **media** prevista | 3.107 € | **61,8 %** |
| Pedir el **cuantil 0,90** | **1.946 €** (−37,4 %) | ~90 % |

Y el óptimo hallado por búsqueda exhaustiva coincide con el cuantil teórico
dentro del 0,2 %. Es decir: **la fórmula del newsvendor no es una aproximación
elegante, es el óptimo **del problema simplificado de un solo periodo, sin
entradas aleatorias intraperiodo ni restricciones adicionales**. Aquí sirve como
baseline y como explicación del ratio crítico; la política final se valida con
la dinámica completa del inventario.

> 💡 Fíjate en el segundo número: pedir la media da un **61,8 % de probabilidad
> de no romper stock**. No es el *fill rate*: este último pondera cuánto volumen
> se atiende. Cuatro de cada diez periodos tienen alguna ruptura. Es la demostración
> más clara de por qué minimizar el error cuadrático —que te da la media
> condicionada— responde a una pregunta que nadie ha hecho.

> 🎯 **Entrevista**
> «Lo planteé como un newsvendor: como el coste de ruptura es un orden de
> magnitud mayor que el de mantener, el óptimo es un cuantil alto, no la media.
> Por eso entreno regresión cuantílica en vez de minimizar el error cuadrático:
> minimizar MSE te da la media condicionada, que es la respuesta a una pregunta
> que nadie ha hecho.»

### Calibrar `h` y `p` de forma defendible

No hacen falta cifras internas de nadie; se construyen con parámetros públicos y
se declara la sensibilidad:

```
h (coste diario de mantener 1 €)
  = coste de capital anual / 365
  + prima de riesgo FX (volatilidad de la divisa × factor)
  + custodia y seguro (% anual / 365)

p (coste de no poder atender 1 € de demanda)
  = margen unitario perdido
  × factor de pérdida de cliente (> 1: no vuelve)
```

Para un ciclo de `L` días se deriva `h_ciclo` del saldo esperado durante el
ciclo; la aproximación simple es `h_diario × L`, declarando que ignora el perfil
de consumo. Dividir `p` entre un coste diario mezclaría unidades.

**Y luego se hace análisis de sensibilidad**: cómo cambia la política y el ahorro
al variar `p/h` en un rango razonable. Presentar una curva en vez de un número
único es lo correcto cuando un parámetro es incierto, y se nota.

> ⚠️ **p90 no garantiza un fill rate del 97,5 %.** El ratio crítico optimiza el
> coste del modelo newsvendor; el objetivo de servicio es una restricción de
> negocio distinta. Se reportan por separado probabilidad sin ruptura y tasa de
> demanda atendida. Si el cuantil de coste no cumple el objetivo, se eleva la
> política o se reformula el coste, y se muestra el intercambio en la frontera
> de eficiencia.

## 3. Estructura del problema

### 3.1 Jerárquico

La demanda existe a varios niveles y las predicciones deben ser **coherentes**:

```
Divisa
 └── Total España de esa divisa
      └── Aeropuerto
           └── Oficina
```

Si predices cada nivel por separado, **no suman**. Eso es inaceptable para un
usuario de negocio: destruye la confianza en el sistema al primer vistazo.

**Solución para medias:** reconciliación jerárquica; **MinT** (*minimum trace*)
es una referencia disponible en `hierarchicalforecast`. Los cuantiles no son aditivos:
no se les aplica MinT directamente. Para distribuciones se generan
trayectorias conjuntas, se reconcilia cada trayectoria y después se recalculan
los cuantiles. El MVP puede omitir esa reconciliación probabilística.

**Beneficio adicional:** los niveles altos son menos ruidosos, así que la
reconciliación **mejora** las predicciones de los niveles bajos, además de
hacerlas coherentes. Se gana por partida doble.

### 3.2 Intermitente

La demanda de baht en un aeropuerto regional es cero casi todos los días con
picos ocasionales. Los modelos de series temporales estándar fallan aquí:
predicen algo cercano a la media, que es un número pequeño constante y no se
parece a nada real.

**Clasificación de series** (criterio de Syntetos–Boylan, 2005 — 🔒 umbrales
verificados):
- **ADI** (*Average Demand Interval*) = intervalo medio entre demandas no nulas
- **CV²** = coeficiente de variación al cuadrado de los **tamaños** de demanda

| Categoría | Condición | Tratamiento |
|---|---|---|
| **Suave** (*smooth*) | ADI < 1,32 y CV² < 0,49 | LightGBM cuantílico |
| **Errática** (*erratic*) | ADI < 1,32 y CV² ≥ 0,49 | LightGBM cuantílico + más peso a la cola |
| **Intermitente** | ADI ≥ 1,32 y CV² < 0,49 | **Croston / SBA / TSB** |
| **Grumosa** (*lumpy*) | ADI ≥ 1,32 y CV² ≥ 0,49 | TSB o SBA, o modelo compuesto (probabilidad × tamaño) |

> 💡 **SBA** (*Syntetos–Boylan Approximation*) es la corrección de sesgo del método
> de Croston: Croston sobreestima sistemáticamente. Si mencionas Croston en una
> entrevista, menciona también que su versión corregida es SBA — es la señal de
> que has leído del tema y no solo copiado el nombre.

> 💡 **Segmentar las series y aplicar el método adecuado a cada grupo** es de las
> cosas que más distinguen a un candidato. Casi todo el mundo aplica un solo
> modelo a todas las series y reporta la media del error, que queda dominada por
> las series fáciles y esconde que las difíciles van fatal.

**Además:** para las series muy intermitentes, el enfoque **compuesto** funciona
bien y es fácil de explicar: un clasificador estima `P(demanda > 0)` y un
regresor estima el tamaño condicionado a que la haya. La distribución resultante
es la mezcla.

## 4. Variables predictoras

| Grupo | Variables | Nota |
|---|---|---|
| **Calendario** | Día de la semana, mes, semana ISO, festivo nacional, festivo de la CCAA, **festivo del país emisor**, puente, días al festivo más cercano, temporada | El festivo del país emisor es la variable diferencial |
| **Rezagos** | `t-1`, `t-7`, `t-14`, `t-28`, `t-364` | `t-364` preserva el día de la semana respecto al año anterior. **Usa 364, no 365** |
| **Ventanas móviles** | Media, mediana y desviación a 7/28/91 días; misma media pero **solo del mismo día de la semana** | |
| **Tipo de cambio** | Nivel, variación a 7/30 d, volatilidad a 30 d | Hipótesis a contrastar |
| **Tráfico aéreo** | Pasajeros **totales** del aeropuerto (**AENA**) | Proxy mensual, no tráfico internacional; desfasar sin fingir dato diario |
| **Turismo receptor** | FRONTUR/EGATUR | Predictor de `COMPRA_DIVISA`, no de salida de stock |
| **Viajes emisores** | Total extranjero mensual ETR 12497 + mezcla anual Eurostat | Predictor estimado de `VENTA_DIVISA`; conservar ambos granos y fecha disponible |
| **Capacidad aérea** | Asientos programados | 🟠 Solo si se consigue en formato tabular; los informes de Dataestur son PDF |
| **Meteorología** | Temperatura, precipitación (Dataestur) | Efecto de segundo orden |
| **Estáticas** | `tipo_trafico` de la oficina, `es_exotica` de la divisa, región | Permiten un modelo global |

> ⚠️ **`t-364` y no `t-365`.** 364 = 52 × 7, así que el rezago cae en el **mismo
> día de la semana** del año anterior. Con 365 comparas un martes con un
> miércoles y metes ruido gratis. Es un detalle pequeño con efecto real.

> ⚠️ **Variables agregadas en un modelo diario.** AENA y FRONTUR son mensuales
> y ETR/FAMILITUR ofrece periodicidad mensual, trimestral o anual según tabla/cruce;
> la demanda es diaria. **No repartas el valor mensual entre los días como si
> fuera diario** —crearías escalones artificiales el día 1 de cada mes que el
> modelo aprendería como señal—. Trátalas como **nivel del mes anterior
> disponible**, constante dentro del mes, y deja que el perfil intramensual lo
> aporten las variables de calendario.

> ⚠️ **El desfase por retraso de publicación es obligatorio.** Toda variable
> externa debe entrar al modelo desfasada por su `lag_publicacion_dias` real. Si
> usas "turistas del mes actual" para predecir el mes actual, en producción ese
> dato no existe todavía y tu backtesting es una fantasía. Ver
> [`01-conceptos §14`](01-conceptos-fundamentales.md#14-fuga-de-datos-temporal).

**Modelo global vs. modelo por serie.** El alcance completo tiene unas **1.000
series** (25 × 40), no 26.000. Aun así, entrenar un modelo independiente para
cada serie produce muchos modelos con pocos datos. Se compara un **modelo
global** LightGBM, con identificadores y atributos estáticos, contra baselines y
métodos específicos de demanda intermitente. “Global” es una hipótesis útil que
debe ganar en backtesting; no una conclusión decidida por popularidad.

## 5. Evaluación

### 5.1 Validación temporal deslizante — obligatoria

```
Ventana 1: entreno [2019-01 → 2024-12]  predigo [2025-01 .. 2025-01 +14d]
Ventana 2: entreno [2019-01 → 2025-01]  predigo [2025-02 ...]
Ventana 3: entreno [2019-01 → 2025-02]  predigo [2025-03 ...]
...
```

Con **ventana expansiva** (todo el histórico) o **deslizante** (últimos N años).
Prueba las dos: si la deslizante gana, es señal de que hay *drift* y el pasado
lejano estorba — un hallazgo interesante en sí mismo.

> ⚠️ **Jamás `train_test_split(shuffle=True)`.** Entrena con el futuro para
> predecir el pasado. Es la fuga de datos más común y más grave, y descalifica.

**Gap de horizonte.** Si predices a 14 días, hay 14 días entre el final del
entrenamiento y el final de la predicción. La validación debe reproducirlo: nada
del periodo de predicción puede estar en el entrenamiento, ni siquiera para
calcular rezagos.

### 5.2 Baselines primero, siempre

**Antes de tocar ningún modelo**, implementa y evalúa:

| Baseline | Definición |
|---|---|
| **Naive estacional** | El valor de `t-364` |
| **Media móvil por día de la semana** | Media de las últimas 4 apariciones del mismo día |
| **Naive estacional con deriva** | `t-364` × factor de crecimiento anual |
| **Cuantil empírico histórico** | El p90 de los últimos 91 días — el rival directo de la política de inventario |

> 💡 **El último es el importante.** Es lo que haría un gestor de tesorería
> sensato sin ningún modelo. Si tu sistema no le gana, no aporta. Que ese sea el
> punto de comparación —y no un "no hacer nada" absurdo— es lo que hace creíble
> la evaluación.

> 🎯 Si el modelo **no** gana a los baselines, **repórtalo**. «Probé LightGBM
> global y no superó al naive estacional en las series intermitentes, así que en
> ese segmento la política se basa en el cuantil empírico» transmite más criterio
> que cualquier número inflado. Los entrevistadores con experiencia lo saben.

### 5.3 Métricas

| Métrica | Qué mide | Por qué |
|---|---|---|
| **MASE** | Error relativo al naive | Admite ceros, pero es indefinido si el denominador naive es cero |
| **Pinball loss** (por cuantil) | Calidad de cada cuantil | La métrica correcta para regresión cuantílica |
| **Cobertura empírica del cuantil** | % de reales por debajo del p90 predicho | Debe salir ≈ 90 %. Calibración estadística, no fill rate |
| **Fill rate** | Demanda satisfecha / demanda total | Métrica de servicio operativo |
| **RMSSE** | Variante cuadrática de MASE | La de la competición M5 |
| **CRPS** | Calidad de la distribución completa | Si predices la distribución entera |

> ⚠️ **MAPE está prohibido en este proyecto.** Con demanda intermitente hay ceros
> y el MAPE se va a infinito; y aunque no los hubiera, penaliza asimétricamente
> las sobrepredicciones. Usar MAPE con demanda intermitente es un error de
> principiante que un entrevistador detecta al instante.

**La cobertura empírica es el chequeo más importante y el más olvidado.** En
demanda discreta/intermitente puede no existir cobertura exacta del 90 %: se
reporta el intervalo alcanzable o PIT aleatorizado, no se bloquea por una
igualdad matemáticamente imposible. Si tu p90 solo cubre el 72 % de los casos
alcanzables, el modelo está **mal calibrado** y la
política de inventario que construyas encima fallará sistemáticamente —
independientemente de lo bueno que sea el MASE.

### 5.4 La métrica final: euros

Sobre el periodo de test, **simula la operativa en orden temporal**. Este bucle
es deliberadamente más rico que el baseline newsvendor:

```python
ultima_hora = inicio
for evento in eventos_ordenados:
    coste += coste_custodia_por_tiempo(stock, evento.hora - ultima_hora)
    if evento.tipo == "REPOSICION":
        stock += evento.unidades
    elif evento.tipo == "COMPRA_DIVISA":
        stock += evento.unidades                 # entrada orgánica
    elif evento.tipo == "VENTA_DIVISA":
        atendida = min(stock, evento.unidades)
        stock -= atendida
        no_atendida = evento.unidades - atendida
        coste += p * no_atendida
    ultima_hora = evento.hora
coste += coste_custodia_por_tiempo(stock, fin - ultima_hora)
```

La reposición se decide con información disponible en ese instante y llega tras
su *lead time*. Se evalúan aparte fill rate, probabilidad de no ruptura, capital
medio, coste y volumen orgánico de compras; compensar compras y ventas al final
del día produciría un resultado optimista.

Y se comparan las políticas:

| Política | Efectivo medio | Nivel de servicio | Coste total |
|---|---|---|---|
| Heurística: 3 semanas de demanda media | — | — | — |
| Cuantil empírico seleccionado (91 d) | — | — | — |
| **Modelo cuantílico seleccionado** | — | — | — |
| Óptimo con conocimiento perfecto (cota inferior) | — | — | — |

> 💡 **La fila del "conocimiento perfecto" es el detalle que cierra la mesa.** Es
> el coste que tendrías si supieras la demanda exacta de antemano. Da el suelo
> teórico y permite decir «mi sistema captura el 68 % de la mejora teóricamente
> disponible», que es infinitamente más informativo que «MASE 0,82».

**Y la frontera de eficiencia.** En vez de un solo punto, barre el cuantil de
0,50 a 0,99 y dibuja por separado **fill rate, probabilidad sin ruptura y
efectivo inmovilizado**. Le
das al negocio la posibilidad de elegir su punto en vez de imponerle uno. Ese
gráfico es el que va en la portada del README.

## 6. Modelos

| Modelo | Uso | Librería |
|---|---|---|
| Naive estacional, media móvil | Baselines | `statsforecast` |
| **Croston (SBA) / TSB** | Series intermitentes | `statsforecast` |
| **LightGBM cuantílico** | Caballo de batalla (`objective='quantile'`, `alpha=q`) | `lightgbm` |
| ETS / AutoARIMA | Comparación en series suaves y agregadas | `statsforecast` |
| **MinT** | Reconciliación jerárquica | `hierarchicalforecast` |

MinT se usa para medias. No se aplica por separado a p50/p90; para conservar una
distribución coherente hacen falta trayectorias o muestras conjuntas.

> **Prophet no es prioritario aquí.** Puede incluirse como comparación si hay una
> hipótesis concreta, pero no sustituye baselines estacionales ni métodos para
> demanda intermitente. Se acepta o descarta por backtesting, no por reputación.

**Un modelo por cuantil.** LightGBM cuantílico entrena un modelo por cada `alpha`.
Con 4 cuantiles (0,5 / 0,8 / 0,9 / 0,95) son 4 modelos. Es normal.

> ⚠️ **Cruce de cuantiles** (*quantile crossing*): al entrenar cada cuantil por
> separado, nada garantiza que `p90 ≥ p80` en todas las predicciones. Ocurre, y
> produce políticas incoherentes. **Solución inicial:** reordenar los cuantiles
> fila a fila (*rearrangement*). Eso impone monotonía pero puede cambiar la
> calibración, así que se vuelven a medir cobertura y pinball loss después. Un
> método conjunto o monotónico se evalúa si el arreglo degrada las métricas.

## 7. De la predicción a la decisión

La política de inventario no es solo `q = p90`. En la práctica hay más:

1. **Horizonte de reposición.** Si el efectivo se repone cada 3 días, tienes que
   cubrir la demanda de **3 días acumulada**, no de 1. Y la varianza de una suma
   no es la suma de varianzas si hay autocorrelación → hay que predecir la
   demanda **acumulada al horizonte**, no sumar predicciones diarias.
2. **Stock de seguridad ya incluido.** El cuantil *es* el stock de seguridad. No
   se le suma otro colchón encima: sería contar dos veces.
3. **Restricciones prácticas.** Denominación mínima de billete, capacidad de la
   caja fuerte, lote mínimo de pedido.
4. **Coste de transporte.** Reponer tiene un coste fijo → política `(s, S)`:
   cuando el saldo baja de `s`, se repone hasta `S`. Es el siguiente escalón
   natural del proyecto y merece mencionarse aunque no se implemente.

## 8. Interpretabilidad

- **Importancia por permutación** por grupo de variables (calendario vs. rezagos
  vs. tipo de cambio vs. turismo), no variable a variable. Responde a la pregunta
  de negocio real: **¿qué manda?**
- **SHAP** sobre una muestra, para explicar predicciones concretas.
- **Gráficos de dependencia parcial** para el efecto del tipo de cambio: ¿de
  verdad cambian más los británicos cuando la libra se fortalece? Contrastar esa
  hipótesis explícitamente es un mini-hallazgo que da personalidad al proyecto.

## 9. Criterios de "hecho"

- [ ] Series clasificadas por Syntetos–Boylan, con tratamiento distinto por grupo
- [ ] 4 baselines implementados y evaluados
- [ ] Validación deslizante con gap de horizonte, sin fuga
- [ ] Todas las variables externas desfasadas por su retraso real de publicación
- [ ] Modelo cuantílico con **cobertura empírica verificada** (≈ nominal)
- [ ] Cuantiles ordenados (sin cruces)
- [ ] Reconciliación jerárquica: los niveles suman
- [ ] Simulación de la política y comparativa **en euros**
- [ ] Fila de "conocimiento perfecto" como cota inferior
- [ ] Frontera de eficiencia servicio vs. inmovilizado
- [ ] Análisis de sensibilidad al ratio `p/h`
- [ ] Limitaciones documentadas honestamente

---

Siguiente: [`09-aml.md`](09-aml.md)
