# Data Flight School

Guía interactiva y viva de `fx-aeropuertos`. No sustituye a `docs/`: organiza
el recorrido para aprender el proyecto mientras se construye.

## Abrirla

Requiere Node.js 22.13 o superior:

```powershell
npm ci
npm run dev
```

Abre la dirección local indicada en la terminal. Para verificarla sin arrancar
un servidor:

```powershell
npm run lint
npm run build
npm audit
```

No necesita credenciales, no lee `data/` y el progreso se guarda únicamente en
`localStorage` del navegador.

## Mantenerla

El contrato está en [`docs/22`](../docs/22-contrato-guia-aprendizaje.md). El
contenido está en `app/learning-data.ts` y su estado comprobable en
`content/manifest.json`. Ambos cambian junto con el código que explican.
