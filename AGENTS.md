# AGENTS.md — PyDesktop

Reglas permanentes del proyecto para cualquier agente (OpenCode u otro).
El plan de trabajo vive en `PLAN.md`. Este archivo explica **cómo** se trabaja y `PLAN.md` explica **qué** hay que hacer.

## Qué es

PyDesktop es un dashboard de escritorio en Python pensado para ocupar a pantalla completa
la pantalla del portátil mientras se trabaja con dos monitores externos. Tiene tres widgets:

1. **Música**: búsqueda en YouTube y reproductor embebido con cola.
2. **Noticias**: agregador por temas o palabras clave (Google News RSS), con refresco automático.
3. **AoE2 en directo**: partidas en curso de los jugadores del top 250 de RM 1v1 (aoe2companion).

Plataforma objetivo: **Windows 10/11**. Debe funcionar también en Linux, pero no es prioritario.

## Stack (cerrado, no añadir dependencias fuera de esta lista)

| Uso | Librería |
|---|---|
| Runtime | Python 3.12 (gestionado con `uv`) |
| GUI | PySide6 (Qt Widgets, QtWebEngine, QtWebChannel, QtWebSockets) |
| HTTP | httpx (cliente **síncrono**, siempre ejecutado fuera del hilo de UI) |
| RSS | feedparser |
| Modelos y validación | pydantic v2, pydantic-settings |
| Rutas de configuración | platformdirs |
| Tests | pytest, pytest-qt |
| Lint y formato | ruff |
| Solo para `scripts/probe_apis.py` | websockets (dependencia de desarrollo) |

Si una tarea parece necesitar otra librería, **para y pregunta**. No la instales.

## Comandos

```bash
uv sync                                  # instala dependencias (incluidas las de desarrollo)
uv run python -m pydesktop               # arranca la app a pantalla completa
uv run python -m pydesktop --windowed    # arranca en ventana (para desarrollo)
uv run python -m pydesktop --list-screens
uv run pytest -q                         # tests
uv run ruff check .                      # lint
uv run ruff format .                     # formatea
uv run ruff format --check .             # comprueba el formato sin tocar nada
```

**Criterio mínimo de "hecho" en cualquier fase:**
`uv run ruff check . && uv run ruff format --check . && uv run pytest -q` sin errores.

## Arquitectura: capas y reglas de dependencia

```
src/pydesktop/
  core/       utilidades transversales: cliente HTTP, workers Qt, logging, rutas
  services/   lógica y acceso a datos. PYTHON PURO: prohibido importar PySide6
  ui/         todo lo visual (PySide6). Nunca hace peticiones HTTP directamente
  config.py   ajustes (.env) y preferencias de usuario (prefs.json)
```

Reglas que no se negocian:

1. **`services/` no importa nada de `PySide6`.** Así se testea sin Qt y sin red.
2. **`ui/` no importa `httpx`.** La UI pide datos a los servicios a través de `core.workers.run_in_thread`.
   La única excepción es el WebSocket de AoE2, que usa `QWebSocket` en `ui/widgets/aoe2/live_socket.py`.
3. **Nada de red ni de E/S bloqueante en el hilo de UI.** Toda llamada a un servicio pasa por un worker.
4. **Los datos externos se validan con pydantic** en la frontera (`services/*/models.py`). Hacia dentro solo circulan modelos tipados, nunca `dict` crudos.
5. **Los errores de red no tumban la app.** Cada widget muestra su propio estado de error con un botón "Reintentar".

## Estilo de código

- **Identificadores en inglés; docstrings, comentarios y textos de la UI en español.**
- Type hints en todas las firmas públicas y privadas. Sintaxis moderna: `list[str]`, `X | None`.
- Docstring corto (una línea) en cada módulo, clase y función pública. Si el porqué no es obvio, añade un párrafo.
- Comenta el **porqué**, no el qué. Nada de comentarios que repitan el código.
- Funciones pequeñas con una sola responsabilidad. Si pasa de ~40 líneas, divídela.
- `pathlib.Path` para rutas. Nunca concatenes rutas como texto (Windows).
- Constantes en MAYÚSCULAS al inicio del módulo. Nada de números mágicos repartidos.
- Logging con `logging.getLogger(__name__)`. Prohibido `print` fuera de `scripts/`.
- Excepciones propias por servicio (`XxxError`). Prohibido `except Exception: pass`.
- Modelos de datos inmutables: `model_config = ConfigDict(frozen=True)` en pydantic.
- Signals y slots de Qt: nombres en `snake_case` (`search_requested = Signal(str)`). Los métodos que sobrescriben Qt conservan su nombre original (`resizeEvent`).
- Sin florituras: nada de metaclases, decoradores caseros ni abstracciones "por si acaso". Si una clase base tiene una sola implementación, probablemente sobra.

## Tests

- Los tests **nunca** acceden a la red. Usa `httpx.MockTransport` y los fixtures de `tests/fixtures/`.
- Los fixtures salen de respuestas reales capturadas en la Fase 1 con `scripts/probe_apis.py`. No los inventes.
- Cada servicio tiene tests de: caso feliz, respuesta vacía y error HTTP.
- La UI se cubre con smoke tests de pytest-qt (el widget se construye y responde a datos de ejemplo). Nada de tests de píxeles.

## Detalles de Qt que hay que respetar

- `PySide6.QtWebEngineWidgets` debe importarse **antes** de crear la `QApplication`, y hay que activar
  `Qt.ApplicationAttribute.AA_ShareOpenGLContexts` antes de crearla. Se hace en `app.py` y en `tests/conftest.py`.
- Guarda una referencia a los objetos `Worker` y `QWebSocket` mientras vivan. Si no, el recolector los destruye.
- Los timers (`QTimer`) se crean con el widget como padre para que mueran con él.
- **Prohibido llamar a `setText`, `setStyleSheet` o cambiar tamaños dentro de `resizeEvent`.** Si el nuevo contenido cambia el `sizeHint`, el layout vuelve a redimensionar y se entra en una recursión en C++ que acaba en *stack overflow* (ya pasó en la Fase 6). Para textos recortados con "…" usa siempre `ui.components.elided_label.ElidedLabel`, que recorta al pintar.

## Cómo trabajar con PLAN.md

- Ejecuta **solo** la fase que se te pida. No adelantes trabajo de fases posteriores.
- Crea o modifica **solo** los archivos que lista esa fase. Si necesitas tocar otro, para y pregunta.
- Si el plan es ambiguo, contradictorio o choca con la realidad (por ejemplo, una API responde con otros campos), **para e informa** con el detalle concreto. No improvises el diseño.
- **No edites `PLAN.md` ni `AGENTS.md`.** Solo se permite añadir entradas en `docs/DECISIONS.md` cuando una fase lo indique.
- Al terminar, ejecuta los criterios de aceptación de la fase y muestra la salida real.
