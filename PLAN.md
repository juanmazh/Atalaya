# PLAN.md — PyDesktop

Plan por fases para construir PyDesktop. Lee antes `AGENTS.md`: sus reglas se aplican en todas las fases.
Cada fase se ejecuta con `/fase N`, termina con sus criterios de aceptación en verde y se cierra con **un commit**.

---

## 0. Contexto y decisiones cerradas

### Objetivo
Dashboard a pantalla completa para la pantalla del portátil (la que queda "muerta" al trabajar con dos monitores).
Todo tiene que leerse a un metro de distancia, así que se usan tipografías grandes, mucho contraste y poca densidad.

### Layout (fijo)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ TopBar: "PyDesktop" · estado global                        21:47  jue 24 │
├───────────────────────────┬──────────────────────┬───────────────────────┤
│  MÚSICA (stretch 4)       │  NOTICIAS (stretch 3)│  AoE2 LIVE (stretch 3)│
│  ┌─────────────────────┐  │  [Todos][IA][Jaén].. │  ● Conectado · 12 live│
│  │ Reproductor 16:9    │  │  ┌────────────────┐  │  ┌─────────────────┐  │
│  └─────────────────────┘  │  │ Destacada      │  │  │ Partida en curso│  │
│  ⏮ ⏯ ⏭  ──●── vol  título │  │ (rota cada 12s)│  │  │ ...             │  │
│  [ buscar en YouTube   ]  │  └────────────────┘  │  └─────────────────┘  │
│  Resultados | Cola (3)    │  lista de noticias   │  Top 250 (● jugando)  │
│  ...                      │  ...                 │  ...                  │
└───────────────────────────┴──────────────────────┴───────────────────────┘
```

> **Cambio 2026-09-25 (2):** el reparto de columnas pasa de 4:3:3 a **3:3:4** (Música, Noticias, AoE2): AoE2 es el widget con más datos y Música tenía espacio vacío. En `MatchCard` cada jugador va en su propia fila (color, nombre, #rank, ELO, civilización) y los equipos se apilan en vertical separados por "vs".
>
> **Cambio 2026-09-25:** se elimina la TopBar (título y reloj). Ocupaba altura útil en una pantalla pequeña y la hora ya está en la barra de tareas de Windows. Las tres tarjetas ocupan toda la ventana. Lo que describe la Fase 2 sobre `TopBar` queda obsoleto.

`QGridLayout` con tres columnas y stretch 4:3:3. Cada widget va dentro de un `Card` común (cabecera, cuerpo y estado).

### Fuentes de datos (decididas)

| Widget | Fuente | Autenticación | Por qué |
|---|---|---|---|
| Música: búsqueda | YouTube Data API v3 `search.list` | API key en `.env` | Oficial y estable. Cuota gratuita de 10 000 unidades al día; cada búsqueda cuesta 100, así que salen unas 100 búsquedas diarias (más que suficiente con caché) |
| Música: reproducción | YouTube IFrame Player API dentro de `QWebEngineView` | — | Es la única forma legítima de reproducir YouTube embebido |
| Noticias | Google News RSS `https://news.google.com/rss/search?q=...` | — | Gratis, sin key, acepta cualquier tema y operadores (`OR`, comillas, `-excluir`, `when:7d`) |
| AoE2: ranking | `GET https://data.aoe2companion.com/api/leaderboards/rm_1v1?page=N&per_page=P` | — | API pública de aoe2companion |
| AoE2: partidas en directo | WebSocket `wss://socket.aoe2companion.com/listen?handler=ongoing-matches&profile_ids=1,2,3&language=es` | — | Envía eventos `matchAdded`, `matchUpdated` y `matchRemoved` en tiempo real. Es lo mismo que usa la web de aoe2companion |

Limitaciones asumidas (no son bugs):
- Google News RSS **no trae imágenes** y sus enlaces son redirecciones de Google que se resuelven al abrirlos en el navegador. El atractivo visual sale del color por tema y de la tarjeta destacada rotativa.
- aoe2companion pide identificar la app con un `User-Agent` propio y no abusar de la API. Por eso el ranking se refresca cada 15 min y el directo va por WebSocket, no por polling.
- Hay vídeos de YouTube que no permiten incrustarse (errores 101 y 150). Se saltan automáticamente.

### Tema visual (tokens, única fuente de verdad)

```python
# src/pydesktop/ui/theme/tokens.py
COLORS = {  # Tema "Medianoche" (cambio 2026-09-25)
    "bg": "#141826", "surface": "#1C2233", "surface_alt": "#262E44", "border": "#343E5A",
    "text": "#E8ECF6", "text_muted": "#A3ACC6",
    "accent": "#8FA8FF", "success": "#7FD8A6", "warning": "#F5C26B", "danger": "#FF8A8A",
}
WIDGET_ACCENTS = {"music": "#F28FB0", "news": "#8FA8FF", "aoe2": "#F5C26B"}  # identidad de cada widget
TOPIC_PALETTE = ["#7C9CFF", "#3DDC97", "#F5B84C", "#FF6B9A", "#4FD1E8", "#B28DFF"]
FONT_FAMILY = '"Segoe UI Variable Display", "Segoe UI", "Inter", sans-serif'
FONT_SIZES = {"caption": 13, "body": 15, "title": 18, "heading": 22, "display": 34}  # px, se multiplican por ui_scale
RADIUS = 14
SPACING = 8  # escala de 8 pt: 8, 16, 24, 32
```

El QSS se genera a partir de los tokens (`string.Template`), así que no hay colores escritos a mano en los widgets.
Tema oscuro azul pizarra. Cada widget tiene su color de identidad (`WIDGET_ACCENTS`) en la cabecera de su Card, con icono SVG de Tabler (`ui/theme/icons/`). Sin gradientes ni sombras exageradas.

### Configuración

- **Secretos** en `.env` (pydantic-settings, prefijo `PYDESKTOP_`): `PYDESKTOP_YOUTUBE_API_KEY`.
- **Preferencias de usuario** en `prefs.json` dentro de `platformdirs.user_config_dir("PyDesktop", appauthor=False)`. Si no existe se crea con los valores por defecto. Se guarda de forma atómica (escribir en `.tmp` y hacer `replace`).

Valores por defecto de `prefs.json`:

```json
{
  "ui": {"screen_index": null, "ui_scale": 1.0},
  "music": {"music_category_only": true, "max_results": 15, "volume": 60},
  "news": {
    "refresh_minutes": 10, "max_items": 60, "max_age_days": 7, "featured_rotation_seconds": 12,
    "topics": [
      {"id": "real-jaen", "name": "Real Jaén", "query": "\"Real Jaén\"", "lang": "es", "color": "#3DDC97", "enabled": true},
      {"id": "ia", "name": "IA", "query": "\"inteligencia artificial\" OR \"IA generativa\"", "lang": "es", "color": "#7C9CFF", "enabled": true},
      {"id": "informatica", "name": "Informática", "query": "informática OR programación OR ciberseguridad", "lang": "es", "color": "#4FD1E8", "enabled": true},
      {"id": "aoe", "name": "Age of Empires", "query": "\"Age of Empires\" OR AoE2", "lang": "en", "color": "#F5B84C", "enabled": true}
    ]
  },
  "aoe2": {
    "leaderboard_id": "rm_1v1", "top_n": 250, "language": "es",
    "leaderboard_refresh_minutes": 15,
    "watch_profile_ids": [3810018, 25193605]
  }
}
```

`watch_profile_ids` son cuentas propias o favoritas. Se vigilan aunque no estén en el top y sus partidas salen fijadas arriba.

### No-goals (no se hace)
- Nada de login de Google ni de Steam, ni cuentas de usuario.
- Nada de descargar audio o vídeo de YouTube.
- Nada de empaquetar como `.exe` en este plan.
- Nada de base de datos: todo el estado vive en memoria, salvo `prefs.json`.
- Nada de widgets arrastrables o redimensionables: el layout es fijo.

### Estructura final del repositorio

```
PyDesktop/
├─ AGENTS.md  PLAN.md  README.md  pyproject.toml  .python-version  .gitignore  .env.example  run.bat
├─ docs/DECISIONS.md
├─ scripts/
│  ├─ probe_apis.py
│  └─ spike_youtube_player.py
├─ src/pydesktop/
│  ├─ __init__.py  __main__.py  app.py  config.py
│  ├─ core/        __init__.py  http.py  workers.py  images.py  logging_setup.py  paths.py
│  ├─ services/
│  │  ├─ __init__.py
│  │  ├─ youtube/  __init__.py  models.py  search.py  queue.py
│  │  ├─ news/     __init__.py  models.py  google_news.py  aggregator.py
│  │  └─ aoe2/     __init__.py  models.py  client.py  live_store.py  urls.py
│  └─ ui/
│     ├─ __init__.py  main_window.py  top_bar.py
│     ├─ theme/       __init__.py  tokens.py  qss.py  style.qss.tmpl
│     ├─ components/  __init__.py  card.py  chip.py  state_view.py
│     └─ widgets/
│        ├─ music/    __init__.py  music_widget.py  player_view.py  player_bridge.py  player.html  result_item.py
│        ├─ news/     __init__.py  news_widget.py  news_card.py  featured_card.py  topics_dialog.py
│        └─ aoe2/     __init__.py  aoe2_widget.py  live_socket.py  match_card.py  top_players_list.py
└─ tests/
   ├─ conftest.py
   ├─ fixtures/  (generados en la Fase 1)
   └─ test_*.py
```

---

## Fase 0: Scaffold del proyecto

**Objetivo:** proyecto instalable y ejecutable, con configuración, logging y selección de pantalla, pero sin widgets.

**Archivos (crear):** `pyproject.toml`, `.python-version`, `.gitignore`, `.env.example`, `src/pydesktop/__init__.py`, `src/pydesktop/__main__.py`, `src/pydesktop/app.py`, `src/pydesktop/config.py`, `src/pydesktop/core/__init__.py`, `src/pydesktop/core/paths.py`, `src/pydesktop/core/logging_setup.py`, `tests/conftest.py`, `tests/test_config.py`, `docs/DECISIONS.md`.

**Contratos:**

- `pyproject.toml`
  - `requires-python = ">=3.12,<3.14"`, layout `src/`, build backend `hatchling`.
  - Dependencias: `pyside6>=6.9`, `httpx>=0.28`, `feedparser>=6.0.11`, `pydantic>=2.9`, `pydantic-settings>=2.6`, `platformdirs>=4.3`.
  - Grupo `dev` (`[dependency-groups]`): `pytest>=8`, `pytest-qt>=4.4`, `ruff>=0.8`, `websockets>=13`.
  - `[project.scripts] pydesktop = "pydesktop.app:main"`.
  - ruff: `line-length = 100`, `target-version = "py312"`, `select = ["E","F","W","I","UP","B","SIM","RUF"]`.
  - pytest: `testpaths = ["tests"]`, `qt_api = "pyside6"`.
- `.python-version`: `3.12`.
- `.gitignore`: estándar de Python, más `.env`, `probe_output/` y `.venv/`.
- `.env.example`: `PYDESKTOP_YOUTUBE_API_KEY=`.
- `core/paths.py`: `config_dir() -> Path`, `log_dir() -> Path` (platformdirs, crean la carpeta si no existe).
- `core/logging_setup.py`: `setup_logging(level: int = logging.INFO) -> None`. Consola más `RotatingFileHandler` (1 MB × 3) en `log_dir()/pydesktop.log`.
- `config.py`:
  - `class Settings(BaseSettings)`: `youtube_api_key: str | None = None`, `env_prefix="PYDESKTOP_"`, `env_file=".env"`.
  - Modelos pydantic de preferencias: `UiPrefs`, `MusicPrefs`, `Topic`, `NewsPrefs`, `Aoe2Prefs`, `Prefs` (campos y valores por defecto exactamente como en la sección 0). **Excepción a la regla de inmutabilidad:** las preferencias son mutables (sin `frozen`), porque los widgets las editan en caliente. `Topic.lang: Literal["es", "en"]`. `Topic.color` validado como hex `#RRGGBB`.
  - `load_prefs(path: Path | None = None) -> Prefs`: si no existe, crea el archivo con los valores por defecto. Si el JSON está corrupto, lo renombra a `prefs.json.bak`, registra un warning y devuelve los valores por defecto.
  - `save_prefs(prefs: Prefs, path: Path | None = None) -> None`: escritura atómica.
- `app.py`:
  - `parse_args(argv) -> argparse.Namespace` con `--windowed`, `--screen N` y `--list-screens`.
  - `main(argv: list[str] | None = None) -> int`: logging, `AA_ShareOpenGLContexts`, `import PySide6.QtWebEngineWidgets` **antes** de `QApplication`, carga de prefs, `--list-screens` imprime `índice: nombre (ancho×alto)` y sale. De momento abre un `QMainWindow` vacío con título "PyDesktop" en la pantalla elegida (prioridad: `--screen`, luego `prefs.ui.screen_index`, luego la pantalla principal), a pantalla completa salvo que se pase `--windowed`. Atajos: `F11` alterna pantalla completa y `Ctrl+Q` cierra.
- `__main__.py`: `raise SystemExit(main())`.
- `tests/conftest.py`: activa `AA_ShareOpenGLContexts` e importa `PySide6.QtWebEngineWidgets` a nivel de módulo. Fixture `tmp_prefs_path` (ruta dentro de `tmp_path`).
- `tests/test_config.py`: crea los valores por defecto si falta el archivo; ida y vuelta de `save_prefs`/`load_prefs`; un JSON corrupto genera `.bak` y devuelve los valores por defecto; un color de tema inválido lanza `ValidationError`.
- `docs/DECISIONS.md`: cabecera `# Decisiones técnicas` y una línea explicando que se añaden entradas con fecha.

**Aceptación:**
```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
uv run python -m pydesktop --list-screens     # lista las pantallas
uv run python -m pydesktop --windowed         # abre una ventana vacía; Ctrl+Q la cierra
```

---

## Fase 1: Sondeo de APIs y spike del reproductor

**Objetivo:** capturar respuestas **reales** para construir fixtures fiables y confirmar que YouTube se reproduce dentro de QtWebEngine. Esta fase reduce el riesgo de todo lo que viene después.

**Archivos (crear):** `scripts/probe_apis.py`, `scripts/spike_youtube_player.py`, `tests/fixtures/` (salida del script), entradas en `docs/DECISIONS.md`.

**Contratos:**

- `scripts/probe_apis.py` (puede usar `print`; usa `httpx` síncrono y `websockets` con `asyncio.run`). Header `User-Agent: PyDesktop/0.1 (personal desktop dashboard)`.
  1. **Google News**: GET `https://news.google.com/rss/search?q=%22Real%20Ja%C3%A9n%22%20when:7d&hl=es&gl=ES&ceid=ES:es`. Guarda el XML completo en `probe_output/google_news.xml` y una versión recortada a 5 `<item>` en `tests/fixtures/google_news_sample.xml`.
  2. **YouTube** (solo si hay key en `.env`): GET `https://www.googleapis.com/youtube/v3/search` con `part=snippet&type=video&videoEmbeddable=true&videoCategoryId=10&maxResults=5&q=lofi hip hop&key=...`. Guarda el resultado en `tests/fixtures/youtube_search_sample.json` **sin la key**. Si no hay key, avisa y sáltalo.
  3. **AoE2 leaderboard**: GET `https://data.aoe2companion.com/api/leaderboards/rm_1v1?page=1&per_page=100`. Guarda la respuesta completa en `probe_output/` y en `tests/fixtures/aoe2_leaderboard_sample.json` una versión con solo los 10 primeros jugadores (conservando el resto de campos de la raíz).
  4. **AoE2 WebSocket**: conecta a `wss://socket.aoe2companion.com/listen?handler=ongoing-matches&language=es&profile_ids=<ids del top 100 separados por comas>`, escucha 30 s y guarda cada mensaje como una línea en `probe_output/aoe2_ongoing.jsonl`. En `tests/fixtures/aoe2_ongoing_sample.jsonl` guarda los 6 primeros mensajes.
  5. Imprime un **resumen** con: código HTTP de cada llamada, número de elementos, claves del primer elemento, `per_page` real devuelto (y si el servidor lo limita), tipo del primer mensaje del socket, si los eventos traen `matchId` o `match_id` y las claves de un jugador dentro de una partida.
- `scripts/spike_youtube_player.py [--variant a|b] [--video ID]` (por defecto `a` y el vídeo `jfKfPfyJRdk`):
  - Abre un `QWebEngineView` de 960×540 que carga un HTML mínimo con la IFrame API (`host: 'https://www.youtube-nocookie.com'`).
  - Variante **a**: `setHtml(html, QUrl("https://pydesktop.local/"))` y `<meta name="referrer" content="strict-origin-when-cross-origin">`.
  - Variante **b**: lo mismo, más un `QWebEngineUrlRequestInterceptor` que añade `Referer: https://pydesktop.local/` a las peticiones a `youtube.com`, `youtube-nocookie.com` y `googlevideo.com`.
  - `PlaybackRequiresUserGesture = False`. Muestra en consola los eventos `onReady`, `onStateChange` y `onError` (vía `console.log` y `javaScriptConsoleMessage`).

**Aceptación:**
- `uv run python scripts/probe_apis.py` termina sin excepciones y crea los fixtures.
- **Manual (lo hace Juanma):** `uv run python scripts/spike_youtube_player.py --variant a` suena. Si aparece el error 153 ("Video player configuration error"), se prueba `--variant b`.
- Se añade a `docs/DECISIONS.md`: la variante del reproductor que funciona, el `per_page` máximo real del leaderboard y si los eventos del socket vienen en camelCase o snake_case.
- **Si la forma de los datos no coincide con los modelos de las Fases 3, 5 y 7, PARA e informa de las diferencias.** No adaptes el plan tú.
- `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` sigue en verde.

---

## Fase 2: Núcleo de UI, tema y ventana principal

**Objetivo:** la ventana definitiva con TopBar, tres Cards vacías, el tema aplicado y la infraestructura de workers e imágenes.

**Archivos (crear):** `core/http.py`, `core/workers.py`, `core/images.py`, `ui/__init__.py`, `ui/theme/__init__.py`, `ui/theme/tokens.py`, `ui/theme/qss.py`, `ui/theme/style.qss.tmpl`, `ui/components/__init__.py`, `ui/components/card.py`, `ui/components/chip.py`, `ui/components/state_view.py`, `ui/top_bar.py`, `ui/main_window.py`, `tests/test_workers.py`, `tests/test_main_window.py`.
**Archivos (modificar):** `app.py` (usar `MainWindow` y aplicar el QSS).

**Contratos:**

- `core/http.py`: `USER_AGENT = "PyDesktop/0.1 (personal desktop dashboard)"`. `create_http_client(timeout: float = 10.0) -> httpx.Client` con el UA, `follow_redirects=True` y `httpx.HTTPTransport(retries=2)`. Un único cliente para toda la app, creado en `app.py` e inyectado en los servicios.
- `core/workers.py`:
  ```python
  class WorkerSignals(QObject):
      succeeded = Signal(object)
      failed = Signal(str)       # mensaje legible para el usuario
  class Worker(QRunnable):       # ejecuta fn(*args, **kwargs) en el QThreadPool global
      ...
  def run_in_thread(fn, *args, on_success, on_error, **kwargs) -> Worker
  ```
  `run_in_thread` mantiene una referencia al worker en un `set` del módulo hasta que termina, para que no lo recoja el GC. Las excepciones se registran con `logger.exception` y se emiten como `failed(str(exc))`.
- `core/images.py`: `class ImageLoader(QObject)` con `load(url: str, callback: Callable[[QPixmap], None])`. Descarga los bytes en un worker con el cliente HTTP compartido, crea el `QPixmap` en el hilo de UI y guarda una caché LRU en memoria de 200 entradas.
- `ui/theme/tokens.py`: exactamente los tokens de la sección 0.
- `ui/theme/qss.py`: `build_stylesheet(ui_scale: float = 1.0) -> str` rellena `style.qss.tmpl` (se lee con `importlib.resources`) usando `string.Template`. Estiliza como mínimo: `QMainWindow`, `QWidget#Card`, `QLabel[role="heading"|"title"|"body"|"muted"|"display"]`, `QLineEdit`, `QPushButton` (normal, `[variant="ghost"]`, `[variant="icon"]`), `QListWidget`, `QScrollBar` (fina y discreta), `QSlider`, `QTabBar`, `QToolTip` y `QPushButton#Chip` con `[checked="true"]`.
- `ui/components/card.py`: `class Card(QFrame)` con `objectName="Card"`, cabecera (título, subtítulo opcional y una zona a la derecha para acciones) y un cuerpo que es un `QStackedWidget` con tres páginas: contenido, `StateView` de carga y `StateView` de error. API: `set_content(widget)`, `show_content()`, `show_loading(text="Cargando…")`, `show_error(message, on_retry)`, `header_actions_layout() -> QHBoxLayout`.
- `ui/components/state_view.py`: `StateView(QWidget)` con icono de texto, mensaje y botón opcional.
- `ui/components/chip.py`: `Chip(QPushButton)`, checkable, `objectName="Chip"`, con un color de acento opcional (borde e indicador).
- `ui/top_bar.py`: `TopBar(QWidget)` con "PyDesktop" a la izquierda y, a la derecha, la hora `HH:MM` (tamaño `display`) y la fecha en español (`jue 24 sep`, formateada a mano, sin depender del locale). Un `QTimer` alineado al minuto.
- `ui/main_window.py`: `MainWindow(QMainWindow)` con la TopBar arriba y un `QGridLayout` con tres `Card` ("Música", "Noticias", "AoE2 en directo") y stretch 4:3:3. De momento cada card muestra un placeholder. Constructor: `MainWindow(prefs: Prefs, settings: Settings, http: httpx.Client, persist_prefs: Callable[[], None])`. `MainWindow` es la **raíz de composición**: crea los servicios y se los inyecta a los widgets. Los widgets nunca crean sus propias dependencias. `persist_prefs` guarda el `Prefs` compartido en disco.
- Tests: `test_workers.py` (éxito y error con `qtbot.waitSignal`); `test_main_window.py` (se construye, tiene 3 `Card` y `build_stylesheet()` no deja ningún `$` sin sustituir).

**Aceptación:** criterio mínimo en verde. **Manual:** `uv run python -m pydesktop --windowed` muestra la TopBar con la hora y tres tarjetas oscuras con el layout 4:3:3.

---

## Fase 3: Servicio de YouTube (búsqueda y cola)

**Objetivo:** lógica de música en Python puro, testeada con fixtures.

**Archivos (crear):** `services/__init__.py`, `services/youtube/__init__.py`, `services/youtube/models.py`, `services/youtube/search.py`, `services/youtube/queue.py`, `tests/test_youtube_search.py`, `tests/test_play_queue.py`.

**Contratos:**

```python
# models.py
class VideoResult(BaseModel):          # frozen
    video_id: str
    title: str                          # con html.unescape aplicado
    channel: str
    thumbnail_url: str | None
    @property
    def watch_url(self) -> str: ...     # https://www.youtube.com/watch?v={video_id}

# search.py
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
class YouTubeError(Exception): ...
class MissingApiKeyError(YouTubeError): ...
class QuotaExceededError(YouTubeError): ...
class YouTubeSearchClient:
    def __init__(self, http: httpx.Client, api_key: str | None, *, max_results: int = 15,
                 music_only: bool = True, cache_size: int = 20) -> None: ...
    def search(self, query: str) -> list[VideoResult]: ...
```
- Parámetros: `part=snippet`, `type=video`, `videoEmbeddable=true`, `maxResults`, `q` y `key`. Si `music_only`, añade `videoCategoryId=10`.
- La miniatura sale de `snippet.thumbnails.medium.url`, con `default` como alternativa.
- Caché LRU en memoria por consulta normalizada (`strip().casefold()`). Una consulta vacía devuelve `[]` sin llamar a la API.
- Si falta la key, lanza `MissingApiKeyError` antes de hacer ninguna petición. Un 403 con `reason == "quotaExceeded"` lanza `QuotaExceededError`. Cualquier otro error HTTP lanza `YouTubeError` con un mensaje en español.

```python
# queue.py
class PlayQueue:
    def play_now(self, video: VideoResult) -> VideoResult     # lo inserta tras el actual y salta a él
    def add(self, video: VideoResult) -> None                 # al final; ignora duplicados consecutivos
    def next(self) -> VideoResult | None
    def previous(self) -> VideoResult | None
    def remove(self, index: int) -> None
    def clear(self) -> None
    @property current -> VideoResult | None
    @property items -> tuple[VideoResult, ...]
    @property current_index -> int | None
```

**Tests:** parseo del fixture real (títulos con entidades desescapados); la caché evita una segunda petición (contada con `MockTransport`); key ausente; cuota agotada (403 simulado con el cuerpo de error de Google); cola: play_now, next y previous en los extremos, remove del elemento actual, clear.

**Aceptación:** criterio mínimo en verde.

---

## Fase 4: Widget de Música

**Objetivo:** reproductor funcional con búsqueda, resultados, cola y controles.

**Archivos (crear):** `ui/widgets/__init__.py`, `ui/widgets/music/__init__.py`, `ui/widgets/music/player.html`, `ui/widgets/music/player_bridge.py`, `ui/widgets/music/player_view.py`, `ui/widgets/music/result_item.py`, `ui/widgets/music/music_widget.py`, `tests/test_music_widget.py`.
**Archivos (modificar):** `ui/main_window.py` (sustituir el placeholder de Música).

**Contratos:**

- `player.html`: plantilla que carga la IFrame API con `host: 'https://www.youtube-nocookie.com'` y `playerVars {autoplay:1, controls:1, rel:0, playsinline:1, origin:'https://pydesktop.local'}`. El contenido de `qwebchannel.js` se **inyecta en línea** desde Python (leyendo `QFile(":/qtwebchannel/qwebchannel.js")`) en el marcador `/*__QWEBCHANNEL_JS__*/`, porque una página con `baseUrl` https no puede cargar recursos `qrc:`. Expone a Python `window.pd = {load(id), play(), pause(), setVolume(v)}` y llama al bridge en `onReady`, `onStateChange` y `onError`.
- `player_bridge.py`: `PlayerBridge(QObject)` con las señales `ready`, `state_changed(int)` y `error(int)`, y los slots `@Slot() on_ready`, `@Slot(int) on_state` y `@Slot(int) on_error`, que llama el JS.
- `player_view.py`: `PlayerView(QWebEngineView)` configurado según la variante que ganó en `docs/DECISIONS.md`, con `PlaybackRequiresUserGesture = False` y un `QWebChannel` asignado con `page().setWebChannel()` que registra el bridge con el nombre `"bridge"`. Mantiene la relación 16:9 (`hasHeightForWidth`). API: `load_video(video_id)`, `play()`, `pause()`, `set_volume(int)`. Las llamadas a JS se construyen con `json.dumps` (nunca con f-strings sin escapar). Las llamadas que llegan antes de `ready` se encolan.
- `result_item.py`: `ResultItem(QWidget)` con miniatura de 120×68 (vía `ImageLoader`), título (2 líneas, elidido), canal en `muted` y botones `▶` y `＋`.
- `music_widget.py`: `MusicWidget(search: YouTubeSearchClient, images: ImageLoader, prefs: Prefs, persist_prefs: Callable[[], None], player: PlayerView | None = None)` (si `player` es `None` crea uno real). Contiene: `PlayerView`, fila de controles (⏮ ⏯ ⏭, `QSlider` de volumen que persiste en prefs y título de lo que suena), `QLineEdit` de búsqueda (Enter lanza la búsqueda en un worker) y `QTabWidget` con "Resultados" y "Cola (n)".
  - Al terminar un vídeo (estado 0) pasa a `queue.next()`.
  - Los errores 101 y 150 muestran un aviso breve ("Este vídeo no permite reproducción embebida") y saltan al siguiente.
  - Sin API key, la pestaña de resultados muestra un `StateView` con instrucciones: "Añade PYDESKTOP_YOUTUBE_API_KEY a tu .env".
  - Al agotar la cuota, muestra un aviso y deja la cola como está.
- `tests/test_music_widget.py`: construir el widget con un `YouTubeSearchClient` falso, simular resultados, `play_now` actualiza la etiqueta y la pestaña Cola muestra el contador. **Sin cargar YouTube de verdad:** el `PlayerView` se sustituye por un doble con la misma API.

**Aceptación:** criterio mínimo en verde. **Manual:** buscar "lofi", reproducir, añadir 2 temas a la cola, comprobar que al terminar pasa solo al siguiente y que el volumen se conserva al reiniciar la app.

---

## Fase 5: Servicio de Noticias

**Objetivo:** agregador multitema en Python puro.

**Archivos (crear):** `services/news/__init__.py`, `services/news/models.py`, `services/news/google_news.py`, `services/news/aggregator.py`, `tests/test_google_news.py`, `tests/test_news_aggregator.py`.

**Contratos:**

```python
# models.py
class NewsItem(BaseModel):              # frozen
    id: str                             # sha1 del link
    title: str
    source: str | None
    url: str
    published: datetime                 # timezone-aware, UTC
    topic_id: str

@dataclass(frozen=True, slots=True)
class NewsBatch:
    items: list[NewsItem]
    errors: dict[str, str]              # topic_id -> mensaje
    fetched_at: datetime

# google_news.py
LOCALES = {"es": {"hl": "es", "gl": "ES", "ceid": "ES:es"},
           "en": {"hl": "en-US", "gl": "US", "ceid": "US:en"}}
class NewsError(Exception): ...
def build_search_url(topic: Topic, max_age_days: int) -> str        # q = f"{topic.query} when:{max_age_days}d"
def parse_feed(xml: str, topic_id: str) -> list[NewsItem]           # puro, usa feedparser.parse
class GoogleNewsProvider:
    def __init__(self, http: httpx.Client) -> None: ...
    def fetch(self, topic: Topic, max_age_days: int) -> list[NewsItem]

# aggregator.py
class NewsAggregator:
    def __init__(self, provider: GoogleNewsProvider, *, max_items: int = 60, max_workers: int = 4) -> None: ...
    def fetch_all(self, topics: list[Topic], max_age_days: int) -> NewsBatch
```
- `parse_feed`: el título quita el sufijo `" - {fuente}"` cuando coincide con `entry.source.title`. La fecha sale de `published_parsed` convertida a UTC. Las entradas sin link o sin fecha se descartan.
- `fetch_all`: solo temas con `enabled`. Descarga en paralelo con `ThreadPoolExecutor`. Si un tema falla, se registra en `errors` y el resto sigue. Deduplica por título normalizado (NFKD, sin acentos, `casefold`, solo alfanuméricos y espacios) conservando la primera aparición. Ordena por `published` descendente y recorta a `max_items`.

**Tests:** parseo del fixture real (número de items, limpieza del título, fechas aware); URL construida con cada locale y con comillas codificadas; agregador con un proveedor falso (deduplicación, orden, recorte, tema desactivado ignorado, un tema que falla no rompe los demás).

**Aceptación:** criterio mínimo en verde.

---

## Fase 6: Widget de Noticias

**Objetivo:** noticias vistosas que se refrescan solas y abren su origen al hacer click.

**Archivos (crear):** `ui/widgets/news/__init__.py`, `ui/widgets/news/news_card.py`, `ui/widgets/news/featured_card.py`, `ui/widgets/news/topics_dialog.py`, `ui/widgets/news/news_widget.py`, `tests/test_news_widget.py`.
**Archivos (modificar):** `ui/main_window.py`.

**Contratos:**

- `news_card.py`: `NewsCard(QFrame)` clicable con barra lateral de 4 px del color del tema, título (máximo 2 líneas, elidido), fila `muted` con "fuente · hace 2 h" y badge "NUEVO" si el id no estaba en el refresco anterior. El click llama a `QDesktopServices.openUrl`. Cursor de mano y hover con `surface_alt`.
- Función pura `format_relative_time(dt: datetime, now: datetime) -> str` ("ahora", "hace 5 min", "hace 3 h", "hace 2 d"), con test.
- `featured_card.py`: `FeaturedCard(QFrame)` que muestra una noticia grande (título en `heading`, chip del tema, fuente y tiempo). Rota entre las 5 más recientes cada `featured_rotation_seconds` con un fundido corto (`QPropertyAnimation` sobre `QGraphicsOpacityEffect`, 250 ms). Se pausa con el ratón encima. Indicador de puntos (● ○ ○ ○ ○).
- `topics_dialog.py`: `TopicsDialog(QDialog)` con una lista de temas y un formulario (nombre, consulta, idioma es/en, color elegido de `TOPIC_PALETTE` y activo). Permite añadir, editar y borrar. El id es un slug del nombre, único. Ayuda visible sobre la sintaxis: `"frase exacta"`, `OR`, `-excluir`. Devuelve `list[Topic]`.
- `news_widget.py`: `NewsWidget(aggregator: NewsAggregator, prefs: Prefs, persist_prefs: Callable[[], None])`, con fila de `Chip` ("Todos" más uno por tema activo, filtro exclusivo), `FeaturedCard` y un `QScrollArea` con `NewsCard`. En la cabecera de la Card van "hace X min" (última actualización), el botón ⟳ y el botón ⚙ (abre el diálogo, guarda las prefs y refresca). Refresco automático cada `refresh_minutes` con `QTimer`, en un worker. Si hay errores parciales, un aviso discreto indica los temas que fallaron. Si falla todo, `Card.show_error` con reintento.
- Tests: construir con un `NewsBatch` de ejemplo; el filtro por chip reduce las tarjetas; `format_relative_time`; al cerrar `TopicsDialog` con un tema nuevo se devuelve la lista actualizada.

**Aceptación:** criterio mínimo en verde. **Manual:** aparecen noticias de los 4 temas, la destacada rota, el click abre el navegador, añadir un tema (por ejemplo "Unicaja") lo muestra tras el refresco y se conserva al reiniciar.

---

## Fase 7: Servicio de AoE2

**Objetivo:** ranking y estado en directo en Python puro.

**Archivos (crear):** `services/aoe2/__init__.py`, `services/aoe2/models.py`, `services/aoe2/client.py`, `services/aoe2/live_store.py`, `services/aoe2/urls.py`, `tests/test_aoe2_client.py`, `tests/test_live_store.py`.

**Contratos:**

Todos los modelos usan `ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore", frozen=True)`, así que aceptan tanto camelCase como snake_case.

```python
# models.py
class LeaderboardPlayer(BaseModel):
    profile_id: int
    name: str
    rank: int
    rating: int
    country: str | None = None
    streak: int | None = None
    wins: int | None = None
    losses: int | None = None
    last_match_time: datetime | None = None

class LivePlayer(BaseModel):
    profile_id: int
    name: str | None = None
    rating: int | None = None
    civ_name: str | None = None
    color_hex: str | None = None
    team: int | None = None
    slot: int | None = None
    country: str | None = None
    verified: bool = False
    rank: int | None = None       # el socket ya lo trae (confirmado en la Fase 1)

class LiveMatch(BaseModel):
    match_id: int
    started: datetime | None = None
    map_name: str | None = None
    leaderboard_name: str | None = None
    game_mode_name: str | None = None
    average_rating: float | None = None
    server: str | None = None
    players: list[LivePlayer] = []
    def teams(self) -> dict[int | None, list[LivePlayer]]       # agrupado y ordenado por slot
    def elapsed(self, now: datetime) -> timedelta | None

# client.py
DATA_API = "https://data.aoe2companion.com/api"
PER_PAGE = 100            # ajustar al valor real anotado en DECISIONS.md (Fase 1)
class Aoe2Error(Exception): ...
class Aoe2CompanionClient:
    def __init__(self, http: httpx.Client) -> None: ...
    def fetch_top_players(self, leaderboard_id: str = "rm_1v1", top_n: int = 250) -> list[LeaderboardPlayer]
```
`fetch_top_players` pide las páginas necesarias (`ceil(top_n / PER_PAGE)`), concatena, recorta a `top_n` y ordena por `rank`.

```python
# urls.py
SOCKET_URL = "wss://socket.aoe2companion.com/listen"
def build_ongoing_socket_url(profile_ids: Iterable[int], language: str = "es") -> str
    # handler=ongoing-matches&language=es&profile_ids=1,2,3   (ids únicos y ordenados)
def player_url(profile_id: int) -> str          # https://www.aoe2companion.com/players/{id}
def match_url(profile_id: int, match_id: int) -> str   # .../players/{id}/matches/{match_id}

# live_store.py
class LiveMatchStore:
    def apply_message(self, raw: str) -> bool     # True si cambió algo
    def matches(self) -> list[LiveMatch]
    def playing_profile_ids(self) -> set[int]
    def clear(self) -> None
```
- `apply_message`: parsea JSON. `{"type": "pong"}` se ignora. Un mensaje es una **lista de eventos** `{type, data}`:
  - `matchAdded` inserta o reemplaza.
  - `matchUpdated` fusiona: `LiveMatch.model_validate({**actual.model_dump(by_alias=True), **data})`. Si no existía, lo trata como alta.
  - `matchRemoved` borra por `matchId` o `match_id`. Si no existe, lo ignora.
  - Un JSON inválido o un evento desconocido se registra con `logger.warning` y no lanza excepción.

**Tests:** parseo del fixture real del leaderboard; paginación (varias páginas simuladas con `MockTransport`, recorte a `top_n`); URL del socket; reproducir línea a línea `aoe2_ongoing_sample.jsonl` sobre el store sin errores; add, update y remove con eventos construidos a mano; remove de un id inexistente; pong ignorado; JSON basura ignorado.

**Aceptación:** criterio mínimo en verde.

---

## Fase 8: Widget de AoE2 en directo

**Objetivo:** ver qué partidas del top 250 se están jugando ahora mismo, al estilo del Spectator Dashboard de aoe2recs.

**Archivos (crear):** `ui/widgets/aoe2/__init__.py`, `ui/widgets/aoe2/live_socket.py`, `ui/widgets/aoe2/match_card.py`, `ui/widgets/aoe2/top_players_list.py`, `ui/widgets/aoe2/aoe2_widget.py`, `tests/test_aoe2_widget.py`.
**Archivos (modificar):** `ui/main_window.py`.

**Reglas visuales (añadidas tras el cambio de tema, 2026-09-25):**
- La Card de AoE2 se crea con `accent=WIDGET_ACCENTS["aoe2"]` e `icon="sword"`, igual que las otras dos.
- Los nombres de jugador, mapas y cualquier texto que pueda desbordar usan `ElidedLabel`. Nada de `setText` en `resizeEvent` (ver AGENTS.md).
- Los iconos de botones son SVG de `ui/theme/icons/` cargados con `icon_for`. Nunca caracteres Unicode ni emojis como icono.
- Ningún color hex fuera de `tokens.py`: los colores de jugador (`color_hex`) vienen de los datos y se pueden usar tal cual; el resto sale de `COLORS` y `WIDGET_ACCENTS`.
- Fondos transparentes en scroll areas y splitters, como en Música y Noticias.

**Contratos:**

- `live_socket.py`: `OngoingMatchesSocket(QObject)` sobre `QWebSocket`.
  - Señales: `message_received(str)` y `status_changed(str)` con los valores `"connecting"`, `"connected"`, `"reconnecting"` y `"disconnected"`.
  - `start(url)`, `stop()` y `restart(url)`.
  - La petición de apertura lleva el header `User-Agent` de `core.http`.
  - Reconexión con backoff exponencial (2, 4, 8… hasta 60 s) mediante `QTimer.singleShot`. El backoff se reinicia tras 60 s conectado.
  - `QWebSocket.ping()` cada 30 s.
  - `stop()` cancela las reconexiones pendientes.
- `match_card.py`: `MatchCard(QFrame)` clicable (abre `match_url` del jugador mejor clasificado). Cabecera con mapa, modo, "23 min" y media de ELO. Debajo, los equipos en columnas; cada jugador lleva un punto de su `color_hex`, el nombre, `#rank` si está en el top, el ELO y la civilización en `muted`. Si participa un jugador de `watch_profile_ids`, borde de color `accent` y etiqueta "★".
- `top_players_list.py`: `TopPlayersList(QWidget)` con un `QListWidget` compacto (rank, nombre, ELO, país y un punto `success` si está jugando), un toggle "Solo jugando" y un contador "12 jugando de 250". Doble click abre `player_url`.
- `aoe2_widget.py`: `Aoe2Widget(client: Aoe2CompanionClient, prefs: Prefs, socket: OngoingMatchesSocket | None = None)` (si `socket` es `None` crea uno real).
  - Arranque: descarga el top en un worker, construye el mapa `profile_id -> rank` y abre el socket con `top ∪ watch_profile_ids`.
  - Cada mensaje del socket va a `store.apply_message`. Si cambia algo, se re-renderiza con un debounce de 300 ms (un `QTimer` singleShot) para no redibujar en ráfagas.
  - Orden de las partidas: primero las que tienen un jugador vigilado y después por el mejor rank presente. El rank de cada jugador sale de `LivePlayer.rank` y, si viene vacío, del mapa del leaderboard.
  - `QTimer` de 30 s para actualizar los tiempos transcurridos.
  - Refresco del top cada `leaderboard_refresh_minutes`. Si cambia el conjunto de ids, `socket.restart(nueva_url)` y `store.clear()`.
  - La cabecera de la Card muestra un punto de estado (`success` si está conectado, `warning` si reconecta, `danger` si está desconectado) y "N en directo".
  - Layout del cuerpo: `QSplitter` vertical, partidas arriba (60 %) y top abajo (40 %).
  - `closeEvent` o destrucción: `socket.stop()`.
- `tests/test_aoe2_widget.py`: el widget recibe un top falso y mensajes del fixture a través de un método público `handle_message(raw)` (el mismo que conecta el socket) y se comprueba el número de `MatchCard` y el contador de "jugando". Sin red real: el socket se sustituye por un doble.

**Aceptación:** criterio mínimo en verde. **Manual:** con la app abierta durante 5 minutos aparecen partidas y desaparecen al terminar, el punto de estado está verde, al cortar la wifi pasa a "reconectando" y se recupera solo al volver.

---

## Fase 9: Pulido, README y arranque

**Objetivo:** dejarlo listo para el uso diario.

**Archivos (crear):** `README.md`, `run.bat`.
**Archivos (modificar):** solo si hace falta para lo que se lista a continuación, y **nombrando cada archivo tocado en el resumen final**.

**Tareas:**
- `run.bat`: `@echo off`, `cd /d "%~dp0"` y `uv run pythonw -m pydesktop %*` (sin consola).
- `README.md` (en español): qué es, captura (hueco reservado), requisitos (Windows, `uv`), instalación, cómo conseguir la API key de YouTube (Google Cloud Console → crear proyecto → habilitar "YouTube Data API v3" → Credenciales → Clave de API → restringirla a esa API → pegarla en `.env`), cómo elegir la pantalla (`--list-screens` y `prefs.ui.screen_index`), dónde está `prefs.json`, cómo arrancar con Windows (acceso directo a `run.bat` en `shell:startup`), atajos (F11, Ctrl+Q) y créditos de las fuentes de datos (aoe2companion, Google News, YouTube).
- Revisión de consistencia: todas las cards usan `show_loading` y `show_error`; ningún texto de la UI está en inglés; no queda ningún `print` fuera de `scripts/`; no hay colores hex fuera de `tokens.py`.
- Comprobar que el cierre de la app es limpio (sin warnings de QtWebEngine ni sockets abiertos en el log).
- **Pendientes acumulados durante el desarrollo:**
  - Volumen de música: guardar en `prefs.json` solo al soltar el slider (`sliderReleased`), no en cada paso de `valueChanged` (el reproductor sí se actualiza en cada paso).
  - Eliminar cualquier `setStyleSheet("font-size: ...")` suelto que quede en widgets: los tamaños salen del QSS por `role`.
  - Localizar y eliminar el aviso `QFont::setPointSize: Point size <= 0 (-1)` que aparece al arrancar (algo copia una fuente cuyo tamaño viene en píxeles desde el QSS y llama a `setPointSize`; usar `setPixelSize` o no tocar la fuente).
  - README: mencionar la licencia MIT de los iconos de Tabler (`ui/theme/icons/LICENSE-tabler.txt`) en los créditos.

**Aceptación:** criterio mínimo en verde. `run.bat` abre la app a pantalla completa en la pantalla configurada.

---

## Mejoras candidatas (fuera de este plan, no implementar)
- Miniaturas en las noticias resolviendo `og:image` (requiere decodificar los enlaces de Google News).
- Media Keys de Windows para controlar la música.
- Notificación cuando un jugador vigilado empieza partida.
- Empaquetado con PyInstaller.
