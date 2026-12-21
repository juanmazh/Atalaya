# Proposal

## Why

El widget de Música se queda sin música. La `PlayQueue` solo avanza por lo que el usuario
encoló a mano, así que cuando la cola se agota el reproductor se para y muestra "Fin de la cola":
para escuchar diez minutos en la pantalla del portátil hay que volver a buscar y añadir canción
por canción. Es el peor defecto posible en un widget que existe para dar música de fondo, y es
visible sin tocar nada: la etiqueta de la pestaña dice "Cola (0)" durante toda la sesión y el
`ElidedLabel` de "lo que suena" se queda en "Nada reproduciéndose".

YouTube ya resuelve esto con el Mix automático, que encadena canciones parecidas a la que
suena. La fuente elegida es la propia playlist `RD<videoId>` del reproductor IFrame, cargada
con `player.loadPlaylist({list: "RD" + id, listType: "playlist", index: 1})`: es la única vía que
no necesita API key, no cuesta cuota y es exactamente el mismo contenido que el autoplay del
sitio. La IFrame Player API no expone ningún evento de cambio de posición de playlist, así que
lo que falta no es solo un botón: hay que añadir un puente entre JS y Python que anuncie la lista
y el índice actual, y un servicio que traiga los títulos de esos ids.

El modo es **explicito y excluyente**: "cola" (lo de hoy, manda `PlayQueue`) o "radio" (manda la
playlist del reproductor), nunca los dos. La regla de arquitectura de `AGENTS.md` que la UI no
hace peticiones HTTP por su cuenta se mantiene: los ids los resuelve un worker a través del
servicio de YouTube.

## What Changes

- **Spike obligatorio antes de implementar nada.** `scripts/spike_youtube_player.py` gana la
  opción `--mix`, que carga el mix de un vídeo con la configuración real del reproductor
  (`host: https://www.youtube-nocookie.com`, `origin: https://pydesktop.local`) e imprime por
  consola `onStateChange`, `getPlaylist()` y `getPlaylistIndex()` en cuanto empieza a sonar. Si el
  mix no se reproduce o `getPlaylist()` devuelve vacío, **el resto del cambio no se implementa** y
  se informa. El resultado se anota en `docs/DECISIONS.md` junto a las decisiones del reproductor.
- **Dos modos excluyentes en `MusicWidget`.** Atributo de modo con valores `queue` y `radio`. En
  `queue` mandan `PlayQueue` y el estado 0 del reproductor; en `radio` manda la playlist del
  reproductor y `state_changed` e `error` dejan de tocar la cola.
- **Botón "Radio"** con el icono SVG de Tabler `radio` en la fila de controles, a la derecha de
  ⏭. Mide `CONTROL_LARGE` (48 × 48 px) con icono `ICON_LARGE` (24 px), igual que los otros tres
  controles: es el valor de la fila y el único que cumple el suelo táctil de 44 px. Arranca el mix
  del vídeo que está sonando y se desactiva cuando no hay ninguno.
- **Interruptor "Auto"** (`QCheckBox`) a su lado, marcado por defecto, que decide si al acabar la
  cola se entra en radio automáticamente. Se guarda en `prefs.json` como
  `music.autoplay_radio` en el momento de cambiarlo, igual que el volumen al soltar el slider.
- **Preferencia `music.autoplay_radio`** (bool, por defecto `true`) en `MusicPrefs`, con la
  ausencia del valor tratándose como "activado" para que un `prefs.json` viejo siga arrancando.
- **Pestaña Cola con dos títulos.** "Cola (n)" en modo cola, "Radio" en modo radio. En radio
  lista los vídeos del mix, con el actual marcado, y es de solo lectura: quitarla de la lista o
  hacer clic en una fila serían decisiones sobre una playlist que manda YouTube, no el usuario.
- **Metadatos del mix con `videos.list`.** Servicio nuevo `YouTubeVideosClient` que resuelve ids
  a `VideoResult` (`part=snippet`, lotes de 50 ids, 1 unidad de cuota por lote) y se ejecuta en
  un worker. La lista muestra los ids en muted mientras llegan y los títulos cuando llegan; si
  la llamada falla, el mix sigue sonando y el aviso va al `_status_label`.
- **Puente JS → Python.** `window.pd` gana `startMix(videoId)`, `next()` y `previous()`, y el JS
  anuncia al bridge cada cambio de índice de playlist con `on_playlist_changed` (JSON con la
  lista de ids y el índice). `PlayerBridge` lo parsea y lo valida antes de emitir la señal; el
  JSON se pasa como `str` porque es lo único que cruza `QWebChannel` sin sorpresas.
- **Base común de la API de YouTube.** `search.py` y el cliente nuevo comparten endpoint, manejo
  de `key`, detección de cuota, parseo de `snippet` y excepciones tipadas, que hoy viven enteros
  dentro de `search.py`. Sin ese módulo compartido habría que duplicar ~40 líneas de manejo de
  errores, y una `QuotaExceededError` definida dos veces es una `QuotaExceededError` que no se
  puede capturar.

### Antes / Después

**Antes**

- Se reproduce lo último buscado, se añade a la cola y cuando acaba el último vídeo la etiqueta
  dice "Fin de la cola" y el reproductor se queda en silencio. La pestaña dice "Cola (0)" hasta
  que el usuario añade algo.
- Para alargar la sesión hay que volver al buscador, escribir el siguiente artista y volver a
  añadir a la cola, un vídeo cada vez.
- La fila de controles son tres botones y el volumen, y no hay ninguna forma de pedir música
  parecida a la que está sonando.

**Después**

- Al pulsar el botón de radio (icono de Tabler, 48 px, acento rosa de Música) arranca el Mix
  automático de lo que está sonando: la pestaña pasa a llamarse "Radio" y lista las canciones
  del mix con títulos, canal y miniatura, marcando la que suena. Un fallo al traer los títulos
  deja los ids y avisa, pero la música sigue.
- Al terminar la cola, con "Auto" marcado (por defecto), la radio arranca sola y no hay que hacer
  nada para que la música no pare.
- ⏮ y ⏭ cambian de canción del mix, igual que en la cola cambian de canción encolada. El
  interruptor "Auto" y el botón de radio son los dos únicos controles nuevos de la fila, con el
  mismo tamaño, el mismo cursor de mano y el mismo anillo de foco que los otros tres.

## Capabilities

### New Capabilities

- `music`: el widget de Música como comportamiento observable: búsqueda, dos modos de
  reproducción excluyentes (cola y radio), entrada y salida del modo radio, la pestaña de
  cola en cada modo, la resolución de metadatos del mix y la preferencia que decide la radio
  automática.

### Modified Capabilities

Ninguna. El botón de radio y el interruptor se construyen con `CONTROL_LARGE`, `ICON_LARGE`,
`SPACE_XS` y el acento que ya son tokens, el `QCheckBox` ya está tematizado con sus cuatro
estados en la hoja global, y ningún requisito de `ui-design` cambia: el nuevo control cumple el
suelo táctil de 44 px que ese requisito ya exige a todos los controles.

## Fuera de alcance

- **Radio propia basada en búsquedas** (variantes "lofi como X", búsquedas encadenadas a partir
  de lo que suena). Queda como plan B si el spike falla, porque consume cuota en cada salto.
- **Historial de reproducción y "me gusta"**: no hay dónde guardarlos ni qué hacer con ellos
  después, y ninguno de los dos cabe en la tarjeta.
- **Filtros del mix** (idioma, década, "sinPEAT"). El `RD` de YouTube no los expone y no hay forma
  de pedirselo desde la IFrame Player API.
- **Un interruptor visible en la cabecera de la tarjeta** para la radio: el control va en la fila
  de controles, que es donde ya se pulsan anterior, reproducir y siguiente.
- **Poder quitar vídeos del mix o saltar a una fila concreta** de la pestaña Radio. La playlist
  la decide el reproductor, y saltar a un índice exigiría `playVideoAt` con su propia validación.
- **Reintentar la carga de títulos del mix.** Un fallo de `videos.list` avisa y deja los ids; el
  siguiente cambio de índice del mix vuelve a pedir los ids que falten.

## Impact

**Código.** `scripts/spike_youtube_player.py` (opción `--mix`); `services/youtube/api.py` nuevo
con las excepciones y el parseo compartidos; `services/youtube/videos.py` nuevo;
`services/youtube/search.py` pasa a usar `api.py`; `ui/widgets/music/player.html` (mix, next,
previous, notificación de playlist); `ui/widgets/music/player_bridge.py` (slot con JSON y señal
`playlist_changed`); `ui/widgets/music/player_view.py` (señal y API); `ui/widgets/music/music_widget.py`
(modo, botón, interruptor, pestaña en dos estados); `ui/main_window.py` (construye el cliente de
vídeos y se lo inyecta); `ui/theme/icons/radio.svg` nuevo; `config.py` (`MusicPrefs.autoplay_radio`).

**Tests.** `tests/test_youtube_videos.py` nuevo (parseo del fixture, lotes de 50, respuesta vacía,
error HTTP); `tests/test_music_widget.py` gana los casos de cambio de modo con el botón y al
reproducir un resultado, el de radio automática al acabar la cola, el de `playlist_changed` y el
de la lista de solo lectura; `tests/test_config.py` gana el valor por defecto y el viaje de ida y
vuelta de `autoplay_radio`; `tests/test_music_widget.py` y `tests/test_youtube_search.py` se
adaptan al cliente de vídeos y a los imports de `api.py`.

**Dependencias.** Ninguna. Solo llamadas nuevas a la YouTube Data API que ya está configurada
(`videos.list`, 1 unidad por lote de 50) y al `iframe_api` que ya se carga.

**Riesgos.**

- El Mix automático es un comportamiento de YouTube, no una API: el contenido del `RD` y su
  duración no están garantizados y pueden cambiar sin aviso. La mitigación es el spike, que
  comprueba con la configuración real antes de escribir una línea de producción.
- La IFrame Player API no emite ningún evento de cambio de posición de playlist, así que el aviso
  se deduce comparando `getPlaylistIndex()` en cada `onStateChange`. Si el reproductor no pasa por
  ningún cambio de estado al saltar de canción, el índice no se avisaría: el spike lo enseña y,
  si se ve, se avisa también con un temporizador.
- `QWebChannel` no tiene un tipo `list` cómodo y Qt mantiene referencias a los objetos JS que le
  llegan por `QVariant`: el payload viaja como `str` con JSON y lo valida el bridge. Si el
  `QWebChannel` trunca la lista, se ve en el spike y en el test del bridge.
- `MusicPrefs` gana un campo y `MusicWidget` gana un parámetro en el constructor, así que
  `tests/test_music_widget.py`, `tests/test_youtube_search.py` y `main_window.py` cambian a la vez.
  Es lo que obliga a hacer el spike antes que nada: si el mix no funciona, no se toca ninguno de
  los tres.
