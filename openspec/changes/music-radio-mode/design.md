# Design

## Context

Lo que condiciona el diseño, verificado contra el código actual:

**1. `player.html` es un semáforo de tres señales.** `window.pd` expone `load`, `play`, `pause` y
`setVolume`, y el JS solo llama al bridge en `onReady`, `onStateChange` y `onError`. La IFrame
Player API **no tiene ningún evento de playlist**: no existe `onPlaylistChange` ni
`onIndexChange`. El índice actual solo se puede leer preguntando (`getPlaylistIndex()`), así que el
aviso hay que deducirlo comparando en cada cambio de estado.

**2. `QWebChannel` cruza datos, no objetos.** Los slots reciben `str`, `int`, `bool` y `double` con
fiabilidad; un array de JavaScript llega como `QVariantList` y hay que convertirlo. El código
existente ya esquiva ese problema en la otra dirección con `json.dumps`: la única forma limpia de
mandar una lista desde la página es un `str` con JSON.

**3. `MusicWidget` tiene un solo constructor de datos.** `PlayQueue` es la única fuente del vídeo
actual, del siguiente y del anterior, y los tres se leen en `_load_current`, `_previous_video`,
`_next_video`, `_on_player_state` y `_on_player_error`. El modo radio introduce una segunda fuente
con la misma forma de uso, y esos cinco métodos son el punto exacto donde se separan.

**4. La lista de la pestaña es un `QListWidget` de texto plano.** Hoy cada fila es
`"título — canal"` con el prefijo `"▶ "` y el color de acento en la actual; no hay miniatura ni
`setIconSize`. `ResultItem` sí tiene miniatura, pero es una `ClickableCard` con acción de añadir y
reproducción con doble clic, que es justo lo que una lista de solo lectura no quiere.

**5. El servicio de YouTube es un solo cliente con la `key` dentro.** `YouTubeSearchClient` guarda
la `key`, detecta el 403 de cuota, traduce el cuerpo de error y extrae la miniatura del `snippet`.
`videos.list` necesita las cuatro cosas, así que o se duplican o se extraen.

**6. `tab_order_controls` ordena por `y` y a igualdad por construcción.** Los controles centrados
verticalmente en una fila tienen `y` distinto: hoy los tres botones están a `y = 0` y el slider
centrado debajo, y el orden sale bien por el orden de construcción. Añadir un `QCheckBox` al lado
introduce un quarto `y` en la misma fila, así que el orden de construcción vuelve a ser lo que
decide el recorrido.

**7. `ui-design` no admite tamaños propios.** `test_visual_constants_stay_on_the_scale` falla con
toda constante `*_SIZE`, `*_WIDTH`, `*_HEIGHT` o `*_RADIUS` de `ui/` que no sea múltiplo de 8, con
una lista de excepciones para lo que sale de una relación (`THUMBNAIL_HEIGHT` es el 16:9 de su
ancho). `QCheckBox` ya está tematizado con sus cuatro estados en la hoja global, así que el
interruptor no necesita reglas nuevas.

## Goals / Non-Goals

**Goals:**

- Que el spike decida antes de escribir código de producción, con la configuración real del
  reproductor y no con una variante.
- Que los dos modos tengan una frontera explícita y comprobable: un atributo con dos valores y
  ramas visibles, no un `if` disperso ni dos subclases.
- Que el widget nunca dependa de un dato crudo de la página: el JSON del puente se valida en el
  bridge y a partir de ahí solo circulan identificadores tipados.
- Que la resolución de metadatos respecten la regla de `AGENTS.md` de no hacer red en el hilo de la
  interfaz, y cueste una unidad de cuota por cada 50 canciones.

**Non-Goals:**

- No se modela la radio como una `PlayQueue` nueva ni se generaliza `PlayQueue` (ver D5).
- No se toca `PlayQueue`, ni el comportamiento de la búsqueda, ni el de la pestaña de resultados.
- No se añaden dependencias ni una copia del `iframe_api` en local.

## Decisions

### D1. El spike es una puerta, no una sugerencia

`scripts/spike_youtube_player.py --mix` carga el Mix con la misma configuración que usa producción
(`host: https://www.youtube-nocookie.com`, `origin: https://pydesktop.local`, `autoplay: 1`,
`PlaybackRequiresUserGesture = False`) e imprime `onStateChange`, `getPlaylist()` y
`getPlaylistIndex()`. Si el mix no suena o la lista viene vacía, el resto del cambio no se
escribe y se informa con la salida real.

Alternativa descartada: implementar y depurar contra la app. El `RD` es comportamiento de YouTube,
no un contrato de la IFrame API, así que la primera pregunta (¿funciona con este host y este
origen?) sale más barato con 30 líneas de script que con un puente nuevo, un cliente nuevo y sus
tests. El resultado se anota en `docs/DECISIONS.md`, que ya tiene la entrada equivalente para la
variante del reproductor.

### D2. El Mix se pide con `loadPlaylist`, no con la API de datos

`player.loadPlaylist({list: "RD" + videoId, listType: "playlist", index: 1})`. No cuesta cuota, no
necesita `key` y devuelve exactamente la lista que el reproductor va a usar, que es la que
necesitamos para que ⏮ y ⏭ vayan a la misma canción que el sitio.

Alternativa descartada: `search.list` con `relatedToVideoId`. La API de datos ya no ofrece ese
parámetro y, si lo ofreciera, serían 100 unidades por salto y una lista distinta de la del
reproductor, o sea dos verdades.

### D3. `index: 1`, y el vídeo semilla se ve en la lista

El índice 0 de un `RD` es el propio vídeo del que parte el mix; el índice 1 es el primer tema
parecido, que es lo que quiere quien pulsa el botón. La lista se pinta tal como la devuelve
`getPlaylist()`, sin filtrar el índice 0, para que lo que se ve sea lo que el reproductor tiene: la
primera fila es el vídeo semilla y sale sin marcar mientras suena la segunda.

Alternativa descartada: quitar de la vista el elemento del índice 0. Sería más limpio visualmente
pero obligaría a mantener un desfase entre la lista mostrada y el índice del reproductor, y
cualquier salto descolocaría el marcado. El coste es una fila sin marcar al principio, que es
información cierta, no un error.

### D4. El índice se deduce comparando en cada `onStateChange`

El JS guarda el último índice informado (con un centinela inicial para forzar el primer aviso) y en
cada `onStateChange` compara `getPlaylistIndex()` y `getPlaylist()` con lo último que mandó. Solo
avisa si algo cambió. Cuando el reproductor salta de canción siempre hay un cambio de estado (a `1`
o a `3` y luego a `2`), así que no hace falta ningún temporizador.

Alternativa descartada: un `setInterval` de un segundo en el JS. Es una fuente de vida permanente en
la vista, con la mitad de los avisos de sobra, y su coste se paga aunque no haya reproducción. Si
el spike enseñara un salto sin cambio de estado, es el plan B, porque es un añadido de tres líneas.

### D5. El modo es un atributo con dos valores, no dos clases

`MusicWidget` gana `_mode` con las constantes `QUEUE_MODE` y `RADIO_MODE`, y las cinco méthodes que
hoy leen `PlayQueue` bifurcan por ese valor. La radio **no** se modela como una `PlayQueue` porque
no se le puede quitar nada (el contexto "Quitar de la cola" no tiene sentido sobre una playlist de
YouTube), `play_index` no aplica (saltar a un índice exigiría `playVideoAt` y su propia validación)
y el contenido no lo construye el usuario sino el puente.

Alternativa descartada: una interfaz `Playlist` con `QueuePlaylist` y `RadioPlaylist`. `AGENTS.md`
ya dice que una clase base con una sola implementación sobra; aquí serían dos implementaciones de
una interfaz que solo usaría `MusicWidget`, para veinte líneas de bifurcación.

### D6. La lista de la cola es el mismo `QListWidget` con dos contenidos

La pestaña tiene una sola lista que se repuebla según el modo: en cola, con `PlayQueue`; en radio,
con los identificadores que llegan del puente y sus metadatos. Los clics y el menú contextual
comprueban el modo y no hacen nada en radio. Una segunda lista dentro de un `QStackedWidget`
duplicaría el widget, el vaciado, el tamaño de icono y los tests de la hoja, y el test de recorrido
con Tab vería dos `QListWidget` en la misma pestaña.

### D7. Las filas de radio llevan miniatura como icono del `QListWidget`

Cada fila muestra la miniatura que devuelve `videos.list` como icono del item, con
`setIconSize(QSize(48, 27))`: 48 px de ancho (6 × `SPACE_XS`) y los 27 px que salen de su relación
16:9, que es el mismo caso exento que `THUMBNAIL_HEIGHT` en `ResultItem`. Un `QIcon` de un pixmap se
escala al tamaño pedido conservando la proporción, así que 48 × 27 no deforma. La miniatura se carga
con el `ImageLoader` que ya usa `ResultItem` y sustituye a la anterior de la fila cuando llega.

Alternativa descartada: reutilizar `ResultItem` en un `QScrollArea`. Trae botón de añadir y
doble clic para reproducir, o sea exactamente las dos acciones que la lista de radio no puede
ofrecer, y obligaría a neutralizarlas.

### D8. `videos.list` en un cliente propio, con la base compartida en `api.py`

`services/youtube/videos.py` aporta `YouTubeVideosClient.videos(ids) -> dict[str, VideoResult]` y el
troceado en lotes de 50, que es su única responsabilidad. Lo que ambos clientes repiten —endpoint,
`key`, 403 de cuota, cuerpo no JSON, `thumbnail_url` del `snippet`— se extrae a
`services/youtube/api.py`, que pasa a ser el dueño de `YouTubeError`, `MissingApiKeyError` y
`QuotaExceededError`. `search.py` conserva su caché, sus parámetros y su `_parse_item` (que es
otro cosa: en `search.list` el id viene en `item.id.videoId` y en `videos.list` en `item.id`), y
pasa a usar las utilidades compartidas.

Alternativas descartadas: (a) duplicar el manejo de errores en `videos.py`, que produce dos
`QuotaExceededError` distintas y un `except` que solo captura una; (b) importar las excepciones
desde `search.py`, que ata dos módulos hermanos que no tienen relación entre sí; (c) añadir
`videos()` a `YouTubeSearchClient`, que evita el parámetro nuevo del widget pero mete en un cliente
llamado "búsqueda" una segunda operación con otros parámetros, sin caché y con otro modo de fallo.

Coste asumido: `tests/test_youtube_search.py` cambia sus imports a `pydesktop.services.youtube.api`.
Es el único archivo existente que se rompe y no hay ningún otro importador de esas excepciones.

### D9. El puente valida; el widget nunca ve JSON

`PlayerBridge` gana `@Slot(str) on_playlist_changed(payload)`, que hace `json.loads`, comprueba que
la lista son cadenas y el índice un entero, y emite `playlist_changed(object, int)` con la lista y
el índice. `PlayerView` reemite esa señal y añade `start_mix`, `next_video` y `previous_video` que
encolan su comando igual que `load_video`. El tipo de la señal es `object` y no `list` porque
`QWebChannel` no tiene un tipo de array con conversiones fiables y `object` llega a Python como lo
que es, sin copias intermedias.

Alternativa descartada: que `PlayerBridge` reemita el `str` y que lo valide `PlayerView`. Deja el
formato del cable en dos sitios y mete parseo de JSON en la clase que hoy solo construye HTML y
encola comandos.

### D10. El botón de radio no es un conmutador

Pulsarlo arranca el Mix del vídeo que está sonando. En modo radio, el "vídeo que está sonando" es
la canción actual del mix, así que pulsarlo otra vez vuelve a sembrar la radio desde esa canción. Se
deshabilita solo cuando no hay ningún vídeo que sonorizar, nunca por falta de `key`: el Mix suena
igual sin `key` y lo único que se pierde son los títulos, que es un aviso y no un bloqueo.

Alternativa descartada: pulsarlo por segunda vez para apagar la radio y volver a la cola. Sería un
tercer estado, y las salidas del modo radio acordadas son reproducir o encolar un resultado de
búsqueda.

### D11. Mientras no hay metadatos, la fila muestra su identificador

La lista se puebla en cuanto llega `on_playlist_changed`, con el identificador en `muted`, y las
filas se sustituyen por `"título — canal"` en cuanto `videos.list` responde. Un `StateView` de carga
no encaja aquí: la lista tiene veinte filas, no es el cuerpo completo de un widget, y llenarse de
ids y luego de títulos no salta el layout porque el alto de la fila no cambia (la marca de "▶ " y la
miniatura ya fijan la altura).

### D12. `autoplay_radio` es un `bool` con valor por defecto, no un campo opcional

`MusicPrefs.autoplay_radio: bool = True`. Pydantic rellena el valor por defecto cuando la clave no
está, así que un `prefs.json` viejo valida y arranca con la radio automática activa, sin el
`Optional` ni el tratamiento de "clave ausente" que tiene `aoe2.country_filter` (que ahí sí hace
falta porque su valor por defecto no es el de un caso especial). `MusicPrefs` es mutable, como
`volume`, así que el interruptor escribe `prefs.music.autoplay_radio` y llama a `persist_prefs()` en
`toggle`, que se bloquea con `blockSignals` al inicializar para no guardar en el arranque.

## Risks / Trade-offs

- **El `RD` es comportamiento de YouTube, no una API.** Puede cambiar de contenido, de duración o
  dejar de existir, y no hay ninguna forma de detectar un cambio. → El spike D1 lo prueba con la
  configuración real antes de escribir nada, y ninguna parte de la app depende de que el mix tenga
  una duración concreta: si mañana devuelve una canción, la radio sigue siendo correcta.
- **El salto de índice depende de que haya un cambio de estado (D4).** Si el reproductor avanzara
  sin emitir `onStateChange`, la lista dejaría de marcar la canción correcta. → El spike imprime
  `getPlaylistIndex()` en cada cambio de estado, que es exactamente el caso que hay que ver, y si
  aparece, el plan B es un `setInterval` de un segundo en el JS.
- **`QWebChannel` y las listas son el punto más frágil del puente.** Una lista de veinte cadenas
  llega como `QVariantList` y hay que convertirla; si Qt la truncara o la serializara de otra
  forma, el JSON sería inválido. → El payload viaja como `str`, el bridge valida antes de emitir y
  un aviso mal formado se descarta con un `LOGGER.warning` en vez de propagar la excepción. El
  bridge tiene su propio test con un JSON bueno y otro con basura.
- **La fila de controles crece 56 px.** Cuatro botones, un interruptor y el slider en la columna
  más estrecha (stretch 3 de 10). → El interruptor va antes del slider para que el slider conserve
  el espacio sobrante, y la fila se revisa a pantalla completa en la verificación manual, que es el
  tamaño para el que existe la app.
- **El recorrido con Tab depende del `y` de cada control (D6 de Context, punto 6).** Los controles
  centrados verticalmente tienen `y` distintos y el orden sale del orden de construcción. → Los
  controles de la fila se construyen de izquierda a derecha y hay un test que comprueba el orden
  relativo de los cuatro botones, el interruptor y el slider en `tab_order_controls`.
- **`prefs.json` gana una clave y el constructor del widget gana un parámetro.** →
  `MusicPrefs` no es un modelo congelado y el valor por defecto cubre los archivos anteriores;
  `tests/test_music_widget.py` y `tests/test_youtube_search.py` se actualizan en las mismas tareas
  que los cambian, no al final.

## Migration Plan

No hay migración de datos: la única clave nueva tiene valor por defecto y los archivos de
preferencias existentes siguen validando. El orden importa porque el spike condiciona todo lo demás
y porque el puente tiene que existir antes de que el widget pueda pintar una lista de radio:

1. Spike `--mix`. Si falla, se para aquí y se informa.
2. `api.py` con lo compartido, `videos.py` con el cliente de vídeos y sus tests. No toca la UI.
3. `MusicPrefs.autoplay_radio` y su test.
4. `player.html`, `player_bridge.py` y `player_view.py`: mix, siguiente, anterior y aviso de lista.
5. `radio.svg`, botón e interruptor en `MusicWidget`, con los dos modos y la lista con dos
   contenidos, y `main_window.py` inyectando el cliente de vídeos.

Rollback: revertir el commit. La única traza en disco es `music.autoplay_radio` en `prefs.json`, y
un `prefs.json` con esa clave sigue validando sin el código que la lee.

## Open Questions

Ninguna que afecte a las specs, al enfoque o al desglose de tareas. La única incógnita real (si el
Mix automático suena con este host y este origen) se responde con el spike, que es la primera tarea,
y su resultado decide si el resto se implementa o si el cambio se cierra con la radio basada en
búsquedas como alternativa.
