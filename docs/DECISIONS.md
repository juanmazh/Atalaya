# Decisiones técnicas

Las decisiones se añaden aquí con su fecha, fuente y motivo.

## 2026-09-24 — Límite del leaderboard de AoE2

La API de aoe2companion aceptó `per_page=100` y devolvió `perPage=100`; las peticiones `per_page=101`, `200` y `1000` respondieron HTTP 422. La fase 7 usará `PER_PAGE = 100`.

## 2026-09-24 — Forma de los eventos en directo de AoE2

El WebSocket entrega una lista de eventos y usa camelCase: `matchId`, `profileId`, `civName`, `colorHex` y `gameModeName`, entre otros. Los campos coinciden con los modelos previstos. El sondeo de 30 s produjo un único mensaje con ocho eventos `matchAdded`; ese mensaje real se conserva como fixture.

## 2026-09-24 — Variante del reproductor de YouTube

La variante A es la seleccionada: con el vídeo `n61ULEU7CO0` emitió `onReady` y pasó a `onStateChange 1`. El vídeo por defecto `jfKfPfyJRdk` devolvió error 150, ya contemplado como incrustación no permitida. La variante B no se necesita con esta estrategia; queda confirmar el audio manualmente.

## 2026-09-25 — Tamaño de control de 48 px en vez de 44

El requisito de objetivos táctiles fija un suelo de 44 × 44 px, pero 44 no es múltiplo de 8 y la app tenía tres tamaños distintos en controles contiguos: 44 en los controles de Música, 40 en los botones de cabecera de Noticias y unos 38 en los botones de texto como "Reintentar", cuyo alto sale del `padding` de la plantilla y no de ninguna constante. Se adopta `CONTROL_LARGE = 48` como único tamaño de control: cumple el suelo de 44 sin tocar el texto del requisito, cabe exacto en la cabecera de 64 px (`8 + 48 + 8 = 64`) y cierra la escala de 8 sin excepciones. Se mantiene 44 solo como suelo declarado para los tests, no como valor de layout. Los botones de texto alcanzan los 48 px con una regla global de altura mínima en el QSS y no con una constante por widget, para que los que se añadan después queden cubiertos solos.

## 2026-09-25 — `min-height` del QSS se calcula, no se escribe a mano

En Qt el modelo de caja de las hojas de estilo es `content + padding + border`, así que el `min-height` de un `QPushButton` con `padding: 8px` y `border: 1px` vale el alto total menos 18. Poner `min-height: 48px` daría botones de 66 px. El valor correcto sale de un helper en `ui/theme/qss.py` (`_min_height`) que resta el padding y el borde a partir del token, y no de un literal en la plantilla: un 30 escrito a mano parece un error y alguien lo "arreglaría" a 48. La razón se deja escrita en un comentario de la plantilla porque el número no se explica solo.

## 2026-09-25 — `country=es` en el leaderboard de AoE2 es un parámetro sin documentar

`GET /api/leaderboards/rm_1v1?country=es&page=1&per_page=5` devuelve cinco jugadores y los cinco traen `country: "es"` y `rankCountry` 1, 2, 3, 4 y 5: el parámetro filtra y el valor esperado es el código ISO en minúsculas, no en mayúsculas. Con `per_page=100` en las páginas 1, 2 y 3 salen 300 jugadores, todos `es`, con `rank` y `rankCountry` continuos del 1 al 300, así que el top de 250 en modo España cuesta las mismas tres peticiones que el mundial. El ranking español tiene 2078 jugadores (`total` en la respuesta), de sobra para 250.

El proveedor no documenta el parámetro, así que la decisión queda anotada aquí y no solo en el código: si algún día la API deja de filtrar en silencio, el síntoma es una lista de "ES #1" que nadie reconoce, y la comprobación para repetir es una petición real a la misma URL. En el ámbito mundial el parámetro no se envía en absoluto, para que la petición sea idéntica a la que ya se hacía.

## 2026-09-26 — El Mix automático se carga con `loadPlaylist` y `index: 1`

`uv run python scripts/spike_youtube_player.py --mix --video n61ULEU7CO0` con la configuración real del reproductor (`host: https://www.youtube-nocookie.com`, `origin: https://pydesktop.local`, `autoplay: 1` y `PlaybackRequiresUserGesture = False`) emite `onReady 5`, `onStateChange -1`, `onStateChange 3` y `onStateChange 1`: el Mix suena sin pedir permisos ni consumir cuota. Al empezar a sonar, `getPlaylistIndex()` devuelve `1` y `getPlaylist()` devuelve 50 identificadores. La lista cambia entre ejecuciones (el primer id fue `LDYUeI9wzEY` en una y `JTD_1mhZu2o` en otra), así que es contenido generado por YouTube y no un contrato: nada del widget puede depender de que haya 50 canciones ni de cuáles son.

Se empieza por el índice 1 y no por el 0 porque el índice 0 de un `RD` es el propio vídeo del que parte el mix, y quien pulsa el botón quiere el primer tema parecido. La consecuencia es que la lista que se muestra incluye el vídeo semilla como primera fila y sale sin marcar mientras suena la segunda; se acepta para no mantener un desfase entre el índice mostrado y el del reproductor.

Dos detalles que salieron del spike y condicionan el código: no hay que pasar `videoId` en el constructor de `YT.Player` cuando se carga un Mix (con `videoId: null` el reproductor lanza `Uncaught Error: Invalid video id` y no llega a emitir `onReady`), y no hay que llamar a `playVideo()` después de `loadPlaylist` (provoca `onError 2`; con `autoplay: 1` el Mix ya arranca solo). El vídeo por defecto `jfKfPfyJRdk` tampoco sirve para el Mix: con él el spike falla con el mismo `Invalid video id`.


## 2026-12-21 — PyDesktop pasa a llamarse Atalaya

El nombre se cambia antes de publicar el repositorio: paquete `atalaya`, comando `atalaya`, variable
`ATALAYA_YOUTUBE_API_KEY` y carpeta `%LOCALAPPDATA%\Atalaya`. Al arrancar, `migrate_legacy_prefs()`
copia el `prefs.json` de `%LOCALAPPDATA%\PyDesktop` si todavía no existe el nuevo, sin tocar el
antiguo. El `origin` del reproductor pasa a `https://atalaya.local`, que es igual de ficticio que el
anterior. Las entradas anteriores de este archivo, `PLAN.md` y los cambios archivados de openspec
conservan el nombre antiguo porque son historia.

## 2026-12-21 — Distribución: PyInstaller onedir + Inno Setup, por usuario y sin firma

Atalaya se distribuye como instalador de Windows publicado en GitHub Releases. El ejecutable se
genera con PyInstaller en modo **onedir** y no onefile: onefile descomprime ~300 MB de Qt WebEngine
en `%TEMP%` en cada arranque (lento y molesto para los antivirus) y además mete las DLL de Qt dentro
del `.exe`, mientras que la LGPL de Qt pide que el usuario pueda sustituirlas. El instalador es Inno
Setup, **por usuario** (`%LOCALAPPDATA%\Programs\Atalaya`, sin UAC), y su casilla de "abrir al
iniciar sesión" escribe el mismo valor de la clave `Run` que Ajustes, para que ambos sitios vean el
mismo estado. Desinstalar no borra preferencias ni la clave del llavero, para que actualizar no
pierda la configuración.

La v1 sale **sin firma de código**: un certificado cuesta dinero cada año y no tiene sentido antes
de saber si alguien lo descarga. A cambio, cada versión publica su SHA-256 y la página explica el
aviso de SmartScreen. Se revisará si hay usuarios reales (Azure Trusted Signing es la opción barata).

La CI de Windows hace una prueba de humo antes de publicar: arranca el `.exe`, comprueba que sigue
vivo a los 25 s y que el registro no tiene trazas, e instala y desinstala en silencio.
