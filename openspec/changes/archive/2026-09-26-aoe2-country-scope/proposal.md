# Proposal

## Why

El widget de AoE2 vigila el top 250 **mundial** de RM 1v1, así que lo que enseña casi nunca le
interesa a quien lo mira: partidas entre jugadores de Corea o Brasil, con puestos que solo tienen
sentido en una clasificación global, y un contador ("3 en directo") que no dice nada del panorama
español. Para seguir la escena nacional hay que abrir aoe2companion en otra pestaña y buscar a mano
uno por uno, y el usuario no tiene forma de hacerlo desde el dashboard.

La API ya resuelve el problema: `GET /api/leaderboards/rm_1v1?country=es` devuelve el ranking
español y cada jugador trae `rankCountry`, su puesto nacional. Lo que falta es exponerlo.

## What Changes

- **Preferencia `aoe2.country_filter: str | None`** en `prefs.json`, con `None` = Global y `"es"`
  = España, mutada y guardada con el mismo callback `persist_prefs` que ya usan Música y Noticias.
- **`country` opcional en `Aoe2CompanionClient.fetch_top_players`**, enviado como query param
  `country`. En Global no se envía el parámetro, de modo que la petición es idéntica a la de hoy.
- **`rank_country: int | None` en `LeaderboardPlayer` y en `LivePlayer`.** El campo `rankCountry`
  ya viene en las respuestas reales (está en los fixtures y en el WebSocket) y hoy lo descarta
  `extra="ignore"`.
- **Selector segmentado de dos opciones en la cabecera de AoE2**, a la izquierda del indicador
  "● N en directo": dos `Chip` checkables en un `QButtonGroup` exclusivo, con el texto "Global" y
  "España" y sin emojis de bandera, que Windows no pinta. Reutiliza el `Chip` de los filtros de
  Noticias en lugar de un componente nuevo. Miden `CONTROL_LARGE` (48 px), el único tamaño de la
  escala que cumple el suelo táctil de 44 px y cabe en la cabecera de 64 px; ambos segmentos
  comparten el ancho del segmento más ancho, tomado de su tamaño natural y no de una constante.
- **Al cambiar de modo**: se guarda la preferencia, el widget pasa a estado de carga y descarga el
  top en el ámbito nuevo. Al llegar la respuesta, `_update_subscribed_profiles` ve que el conjunto
  de ids ha cambiado y hace lo que ya sabe hacer: `store.clear()` y `socket.restart(url)` con los
  ids del top español más `watch_profile_ids`. Si la descarga falla, la suscripción anterior se
  mantiene y se muestra el error con "Reintentar".
- **Puesto con ámbito.** En España, `MatchCard` y la fila del top muestran el puesto nacional como
  "ES #3", resuelto primero desde el `rankCountry` del evento en vivo y luego desde el top
  descargado, y **solo si el jugador es español**: el evento trae el puesto de cada jugador dentro
  de su propio país, así que un rival de otro país cae a su puesto mundial "#3" en vez de
  pintarse con un número del ranking equivocado. Si no se conoce ningún puesto, "#3" o "—", igual
  que en Global. En Global no cambia nada.
- **El contador inferior no se toca**: sigue diciendo "N jugando de 250" en los dos modos, porque
  el denominador es el tamaño real de la lista descargada.
- **`Aoe2Widget` recibe `persist_prefs`**, que hasta ahora solo recibían Música y Noticias.

### Antes / Después

**Antes**

- La cabecera de AoE2 pasa del título al indicador "● 3 en directo" sin un solo control: no hay
  forma de cambiar lo que se vigila sin editar `prefs.json` a mano.
- Toda partida que aparece es del top 250 mundial, con su puesto mundial. Un jugador español con
  puesto 3 en España y 118 en el mundo aparece como "#118", un número que no le dice nada a
  nadie.
- El "3 en directo" cuenta partidas de jugadores que el usuario no va a reconocer.

**Después**

- La cabecera lleva un selector de dos segmentos, "Global" y "España", de 48 px de alto, con el
  segmento activo marcado por el borde de acento que ya usa `Chip`. El indicador "● N en directo"
  se queda a su derecha y las dos cabeceras siguen midiendo 64 px.
- En "España" el widget vigila el top 250 español y cada puesto se lee "ES #3": el número que
  significa algo dentro de la escena local. Un rival de otro país conserva su "#640" mundial, sin
  el prefijo, porque su puesto 12 es de otro ranking. Al volver a "Global" vuelve a "#3" mundial.
- El selector recuerda su posición entre arranques, porque vive en `prefs.json`.

## Capabilities

### New Capabilities

- `aoe2-live`: el widget de partidas en directo de AoE2, su ámbito de vigilancia (mundial o
  filtrado por país), la preferencia que lo controla, el formato del puesto que muestra y el
  contador de jugadores en juego.

### Modified Capabilities

Ninguna. El selector nuevo es un control interactivo más y ya lo cubren "Anatomía de la Card" y
"Objetivos táctiles cómodos" de `ui-design`; el ancho de columna se mide con la métrica de la
fuente, como las que ya existen. No hace falta tocar ningún requisito de `ui-design` (y no conviene:
`visual-states-and-8pt-scale` sigue modificándolos en paralelo).

## Fuera de alcance

- **Otros países y selector genérico.** No hay `QComboBox` de países ni bandera por país: el
  selector tiene exactamente dos segmentos porque son los dos estados que existen. Añadir un país
  sería añadir un segmento, y solo cuando alguien lo pida.
- **Ordenar las partidas por puesto nacional.** El orden de la lista sigue siendo vigilados
  primero y luego mejor puesto **mundial**, en los dos modos. Cambiarlo mezclaría dos numeraciones
  en el mismo criterio de orden.
- **Ocultar la columna de país en modo España.** Se queda: si las 250 filas dicen "ES" la columna
  es redundante, pero quitarla y ponerla al cambiar de modo hace saltar el layout, y el ancho
  estable de las filas es justo lo que hace legible la lista a distancia.
- **Filtros por mapa, ELO, civ o rating**, y cualquier otro criterio de filtrado del top.
- **Tokens nuevos.** El selector sale de `CONTROL_LARGE` y del `Chip` que ya existe; no hace falta
  ni un token ni una regla QSS nueva.
