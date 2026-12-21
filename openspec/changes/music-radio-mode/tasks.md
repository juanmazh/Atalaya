# Tasks

## 1. Spike del Mix automático (puerta)

- [x] 1.1 Añadir a `scripts/spike_youtube_player.py` la opción `--mix`, que carga el Mix del vídeo
  de `--video` con la configuración real del reproductor (`host: https://www.youtube-nocookie.com`,
  `origin: https://pydesktop.local`, `autoplay: 1` y `PlaybackRequiresUserGesture = False`) con
  `player.loadPlaylist({list: "RD" + videoId, listType: "playlist", index: 1})`, e imprime por
  consola cada `onStateChange` y, en cuanto el estado es 1 o 3, el `getPlaylistIndex()` y el
  `getPlaylist()` completo. Verificar ejecutando
  `uv run python scripts/spike_youtube_player.py --mix --video jfKfPfyJRdk` y comprobando en la
  salida que hay un estado 1 y que la lista de ids no está vacía.
- [x] 1.2 Si el mix no suena o la lista de ids sale vacía, **parar aquí**, no implementar nada más y
  informar con la salida real del spike. Si suena, anotar en `docs/DECISIONS.md` la fecha, el vídeo
  usado, si se reprodujo, cuántos ids devolvió la lista y qué índice tenía al empezar, junto al
  motivo de elegir `index: 1`. Verificar que la entrada existe y que sus valores son los
  observados, no los supuestos.

## 2. Base compartida de la API y cliente de vídeos

- [x] 2.1 Crear `services/youtube/api.py` con `API_BASE`, las excepciones `YouTubeError`,
  `MissingApiKeyError` y `QuotaExceededError` (movidas desde `search.py`), la llamada común que
  añade la `key` y traduce el 403 de cuota y el cuerpo no JSON, la extracción de
  `snippet.thumbnails.medium.url` con `default` como alternativa, y el parseo de un elemento de
  `videos.list` a `VideoResult`. Adaptar `services/youtube/search.py` para que use ese módulo sin
  cambiar su caché ni sus parámetros, e importar las excepciones desde `api` en
  `tests/test_youtube_search.py`. Verificar con `uv run pytest -q tests/test_youtube_search.py`.
- [x] 2.2 Ampliar `scripts/probe_apis.py` para que, con los ids que devuelve su propia captura de
  `search.list`, llame a `videos.list` con `part=snippet` y escriba la respuesta real en
  `tests/fixtures/youtube_videos_sample.json` (con la `key` retirada del texto, como hace con la
  otra captura), y añadir su línea al resumen. Verificar que el fixture existe y que sus elementos
  traen `id`, `snippet.title`, `snippet.channelTitle` y `snippet.thumbnails`.
- [x] 2.3 Crear `services/youtube/videos.py` con `VIDEOS_URL`, `BATCH_SIZE = 50` y
  `YouTubeVideosClient.videos(video_ids) -> dict[str, VideoResult]`, que trocea los identificadores
  en lotes de 50 en el orden en que se reciben, lanza `MissingApiKeyError` antes de pedir nada si no
  hay `key` y devuelve un diccionario indexado por identificador, con los que YouTube no devuelve
  simplemente ausentes. Verificar con un test unitario del troceado: 37 identificadores dan un
  lote, 120 dan tres de 50, 50 y 20 en ese orden, y una lista vacía no hace ninguna petición.
- [x] 2.4 Crear `tests/test_youtube_videos.py` con el caso feliz sobre el fixture real (título con
  entidades HTML desescapadas, canal y miniatura `medium`), la respuesta vacía, menos elementos de
  los pedidos, la `key` ausente y el error HTTP, contando las peticiones con `MockTransport`.
  Verificar con `uv run pytest -q tests/test_youtube_videos.py`.

## 3. Preferencia de radio automática

- [x] 3.1 Añadir `autoplay_radio: bool = True` a `MusicPrefs` en `config.py`. Verificar con un test
  en `tests/test_config.py` que `Prefs().music.autoplay_radio` vale `True`.
- [x] 3.2 Cubrir en `tests/test_config.py` el viaje de ida y vuelta (cambiar la preferencia,
  guardar y recargar) y el archivo antiguo sin la clave, que debe cargar con la radio automática
  activa y sin tocar el resto de preferencias. Verificar con
  `uv run pytest -q tests/test_config.py`.
- [x] 3.3 Mencionar en el `README.md`, en el apartado de `prefs.json`, que el interruptor "Auto"
  del widget de Música se guarda ahí como `music.autoplay_radio`. Verificar que la frase aparece
  junto a las demás preferencias y que el ejemplo de JSON del apartado sigue siendo válido.

## 4. Puente del reproductor

- [x] 4.1 Ampliar `player.html` con `window.pd.startMix(videoId)`, `window.pd.next()` y
  `window.pd.previous()`, que llaman a `loadPlaylist` con `RD` y `index: 1`, a `nextVideo` y a
  `previousVideo`, encolando el vídeo si el reproductor aún no está listo igual que hace `load`, y
  con el aviso de cambio de lista al bridge: guardar el último índice informado (con un centinela
  que fuerce el primer aviso) y en cada `onStateChange` mandar `on_playlist_changed` con el JSON de
  `getPlaylist()` y `getPlaylistIndex()` solo si han cambiado. Verificar con un test sobre el HTML
  que genera `PlayerView` que aparecen `startMix`, `next`, `previous` y `on_playlist_changed`.
- [x] 4.2 Añadir a `PlayerBridge` el slot `@Slot(str) on_playlist_changed(payload)` y la señal
  `playlist_changed = Signal(object, int)`, validando que la lista son cadenas y el índice un entero
  y descartando el aviso con `LOGGER.warning` cuando el JSON no lo es. Verificar con dos tests que
  lanzan el slot con un payload válido y con uno inválido, comprobando que el primero emite la señal
  con la lista y el índice y el segundo no emite nada.
- [x] 4.3 Reemitir `playlist_changed` en `PlayerView` y añadir `start_mix(video_id)`,
  `next_video()` y `previous_video()`, construidos con `json.dumps` y encolados por `_run_command`
  mientras no esté listo. Verificar con un test que sustituye `_run_command` por un espía y
  comprueba las tres órdenes exactas y que una llamada antes de `ready` no se ejecuta hasta que
  `_on_ready` vacía la cola.

## 5. Widget de Música: dos modos, botón e interruptor

- [x] 5.1 Añadir `ui/theme/icons/radio.svg` (Tabler, outline, `currentColor`) y el botón de radio
  en la fila de controles, a la derecha de siguiente, con `_control_button`, `CONTROL_LARGE` e
  `ICON_LARGE`, descripción "Radio", cursor de mano y deshabilitado mientras no haya un vídeo que
  sonorizar. Verificar con un test de `tests/test_music_widget.py` que los cuatro botones miden
  48 × 48 px con iconos de 24 px, que el botón arranca deshabilitado y que el SVG carga.
- [x] 5.2 Añadir el `QCheckBox` "Auto" a su derecha y antes del slider de volumen, inicializado
  desde `prefs.music.autoplay_radio` con `blockSignals` para no guardar al construir, que escribe la
  preferencia y llama a `persist_prefs()` en cada `toggle`, y construir los controles de la fila de
  izquierda a derecha para que el recorrido con Tab salga bien. Verificar con un test que el
  interruptor aparece marcado, que al desmarcarlo se guarda y persiste, y con otro de
  `tests/test_main_window.py` que en `tab_order_controls` el orden de la fila es anterior, reproducir,
  siguiente, radio, Auto y volumen.
- [x] 5.3 Añadir el modo al widget (`QUEUE_MODE` y `RADIO_MODE`), la entrada en modo radio desde el
  botón (que llama a `start_mix` con el vídeo que suena) y desde el final de la cola, y la salida al
  reproducir o encolar un resultado de búsqueda; la entrada titula la pestaña "Radio", limpia la
  lista y la repuebla con lo que devuelve el reproductor, y la salida la vuelve a titular
  "Cola (n)" con el contenido de `PlayQueue`, que no se toca al entrar ni al salir de radio. Verificar
  con un test que pulsar el botón cambia el título de la pestaña y el modo, y que `play_now` y
  `add_to_queue` lo devuelven a cola con la lista de la cola intacta.
- [x] 5.4 Bifurcar por modo el botón de siguiente, el de anterior, el fin de reproducción y los
  errores 101 y 150: en radio, siguiente y anterior van al reproductor y ni el fin ni el error tocan
  la cola; en cola, el comportamiento no cambia. Verificar con tests que en radio se llaman
  `next_video` y `previous_video` del reproductor, que un estado 0 en radio deja la cola como está y
  que en cola un estado 0 sigue saltando al siguiente.
- [x] 5.5 Implementar la radio automática: al terminar el último vídeo de la cola, entrar en modo
  radio con el Mix de ese vídeo si el interruptor está marcado, y mostrar "Fin de la cola" si no lo
  está. Verificar con dos tests que el estado 0 con la cola agotada arranca el mix con la
  preferencia activa y que con la preferencia desactivada no arranca nada y avisa.
- [x] 5.6 Atender el aviso de lista del reproductor: guardar los identificadores y el índice, pintar
  las filas con el identificador en `muted` y la marca "▶ " en la actual, pedir los metadatos con
  `run_in_thread` al cliente de vídeos, sustituir cada fila por `"título — canal"` con su miniatura
  cuando lleguen, y avisar en la línea de estado sin detener la reproducción si la llamada falla.
  Verificar con un test que el aviso de lista pinta las filas y pide los metadatos, otro que
  comprueba las filas con título y miniatura cuando el cliente responde, y otro que comprueba que
  un fallo del cliente deja los identificadores y el aviso en la etiqueta de estado.
- [x] 5.7 Dejar la lista en solo lectura en modo radio (el clic y el menú contextual no hacen nada),
  poner el tamaño de icono de sus filas en 48 × 27 px y añadir el nombre de la nueva constante de
  alto a la lista de excepciones de `test_visual_constants_stay_on_the_scale`, con el mismo motivo
  que `THUMBNAIL_HEIGHT`: sale de la relación 16:9 del ancho. Verificar con un test de
  `tests/test_music_widget.py` que un clic en modo radio no llama al reproductor y que el tamaño de
  icono de la lista es 48 × 27, y con `uv run pytest -q tests/test_theme.py`.
- [x] 5.8 Construir `YouTubeVideosClient` en `MainWindow` con el mismo `httpx.Client` y la misma
  `key` que el de búsqueda, y pasarlo a `MusicWidget`, que gana el parámetro correspondiente; adaptar
  los dobles de `tests/test_music_widget.py` al constructor nuevo y al cliente de vídeos falso.
  Verificar con `uv run pytest -q tests/test_music_widget.py tests/test_main_window.py`.

## 6. Verificación

- [x] 6.1 Ejecutar `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` y dejar
  la salida real sin errores.
- [ ] 6.2 Verificar a pantalla completa en la pantalla del portátil: que la fila de controles no se
  apriete con los cuatro botones, el interruptor y el slider, y que el "▶" del reproductor siga
  alineado; que el botón de radio esté deshabilitado al arrancar y se encienda al elegir un vídeo;
  que la radio arranque al terminar la cola con "Auto" marcado y no arranque al desmarcarlo; que la
  pestaña se llame "Radio" y liste el mix con miniaturas marcando la canción que suena; que ⏮ y ⏭
  cambien de canción del mix sin tocar la cola; que un clic en la lista no haga nada; que al
  reproducir un resultado de búsqueda la pestaña vuelva a "Cola (n)" con la cola de antes; que al
  recorrer con Tab los controles de Música salgan en el orden visual; y que si la carga de los
  títulos del mix falla, la música sigue sonando y el aviso se lee.
