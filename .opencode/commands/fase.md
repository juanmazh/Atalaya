---
description: Ejecuta una fase de PLAN.md
agent: build
---
Lee @AGENTS.md y @PLAN.md y ejecuta SOLO la fase $ARGUMENTS.

Reglas:
- Crea o modifica únicamente los archivos listados en esa fase.
- Respeta los contratos (firmas, nombres, campos) tal cual están escritos.
- Si algo del plan es ambiguo, contradictorio o no cuadra con la realidad (por ejemplo, una API devuelve otros campos), PARA y pregunta. No improvises.
- No edites PLAN.md ni AGENTS.md.
- Al terminar, ejecuta los criterios de aceptación de la fase y muestra la salida real.
- Termina con un resumen de los archivos creados o modificados y de las comprobaciones manuales que quedan pendientes para el usuario.

Estado actual del repo:
!`git status --short`
