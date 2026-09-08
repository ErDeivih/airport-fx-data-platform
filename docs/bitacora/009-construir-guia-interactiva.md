# 009 — Construir la guía interactiva

**Fecha:** 2026-09-08  
**Fase:** 1, antes de la primera extracción  
**Tiempo:** no medido

## 1. Objetivo

Convertir la documentación extensa en una ruta de aprendizaje que acompañe al
código. Debía distinguir lo implementado de lo planificado y enseñar capas,
decisiones, alternativas, fallos silenciosos y pruebas antes de descargar datos.

## 2. Qué se hizo

Se creó `learning-site/`, una web interactiva con nueve módulos. El mapa permite
inspeccionar fuentes, raw, bronze, silver y gold; cada módulo reúne modelo mental,
flujo, herramientas, fragmentos de código, trampas y un checkpoint. El progreso
personal se guarda solo en el navegador.

También se añadió un manifiesto comprobable, un validador sin dependencias y una
puerta de CI que analiza y construye la web. `AGENTS.md` obliga a actualizarla
cuando avance el proyecto.

## 3. Lo que salió mal

La plantilla instaló muchos componentes de interfaz no usados. El analizador
marcaba problemas dentro de esos ejemplos, ocultando los dos fallos propios:
el progreso se cargaba mediante un efecto innecesario y el porcentaje usaba mal
la interfaz del componente base. Se corrigió nuestro código y el análisis excluye
la biblioteca generada que no forma parte de la aplicación.

La primera actualización de dependencias falló porque el servidor de desarrollo
mantenía archivos bloqueados en Windows. Tras detenerlo, se actualizaron las
dependencias sin forzar versiones incompatibles; compilación y auditoría quedaron
limpias.

## 4. Decisiones

- Web local y versionada frente a otro Markdown largo: permite explorar por
  capas y verificar comprensión sin reemplazar la documentación profunda.
- Contenido explícito en TypeScript más manifiesto JSON: la experiencia puede
  ser rica y el estado se puede comprobar automáticamente.
- Progreso local, no cuenta de usuario: evita credenciales y no confunde haber
  pulsado un botón con completar una operación.
- Guía en el mismo cambio que el código: una actualización posterior siempre
  acaba quedándose atrás.

## 5. Conceptos aplicados

Contrato ejecutable, documentación viva, trazabilidad, defensa en profundidad,
separación de estados y *shift-left*: detectar incoherencias antes de operar.

## 6. Qué queda pendiente

Los módulos planificados son esqueletos educativos honestos. Se completarán con
código, evidencia y resultados reales a medida que se implemente cada operación.
La extracción sigue bloqueada; el próximo incremento técnico continúa siendo el
cliente HTTP de OP-01.
