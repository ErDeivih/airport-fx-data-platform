# Contrato de la guía de aprendizaje

La guía interactiva de `learning-site/` es un producto del proyecto, no una
presentación decorativa. Su objetivo es que una persona pueda explicar qué hace
el sistema, por qué se diseñó así, qué puede fallar sin lanzar una excepción y
qué evidencia demuestra que funciona.

## Dos progresos que nunca se mezclan

- **Estado técnico:** planificado, contrato listo, implementado o verificado.
- **Progreso personal:** leído o comprendido por la persona que aprende.

Marcar una lección como comprendida no cambia el estado del software. La guía
no puede presentar un stub, un diseño o una cifra sintética como algo ejecutado.
El manifiesto `learning-site/content/manifest.json` mantiene esta separación y
es validado automáticamente.

## Entrega mínima de cada cambio

Todo cambio que añada o modifique una fuente, operación, capa, herramienta,
algoritmo, contrato o resultado debe actualizar la guía en el mismo cambio. La
explicación contendrá, cuando aplique:

1. problema de negocio y grano del dato;
2. entrada, salida y posición en raw/bronze/silver/gold;
3. herramienta elegida, alternativa razonable y motivo de la elección;
4. patrón, técnica o algoritmo que hay detrás;
5. recorrido de un fragmento pequeño del código real;
6. al menos un fallo silencioso y la defensa que lo vuelve visible;
7. prueba o evidencia reproducible;
8. checkpoint que obligue a razonar, no a memorizar vocabulario;
9. etiqueta inequívoca de dato real, estimado o sintético.

Si un cambio no tiene impacto educativo, la bitácora debe justificar brevemente
`guía: no aplica`. Esta excepción no sirve para cambios de comportamiento.

## Dónde se actualiza

- `learning-site/app/learning-data.ts`: contenido que ve la persona.
- `learning-site/content/manifest.json`: estado y evidencias comprobables.
- `learning-site/app/learning-guide.tsx`: interacción, solo cuando haga falta.
- `docs/bitacora/`: camino real, incluidos intentos fallidos y decisiones.

La documentación profunda sigue viviendo en `docs/`; la web la ordena y la
convierte en una experiencia guiada. No se copian bloques enteros de código:
se eligen las líneas que explican una invariante o una decisión.

## Privacidad y veracidad

La guía no incluye credenciales, `.env`, datos privados ni muestras raw que
puedan contener información sensible. Tampoco publica métricas o resultados
sin una ejecución reproducible. Una fuente externa se presenta como verificada
en una fecha, no como una verdad eterna.

## Definición de hecho

Una operación no está terminada hasta que código, pruebas, contrato, bitácora y
guía cuentan la misma historia. Deben pasar:

```text
python scripts/validar_guia.py
cd learning-site
npm run lint
npm run build
```

La revisión humana final debe poder responder: «¿puedo explicar la decisión,
detectar su principal fallo silencioso y señalar la prueba que la protege?»
