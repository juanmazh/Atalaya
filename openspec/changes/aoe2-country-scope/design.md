# Design

## Context

Verificado contra el código y contra la API real antes de escribir nada:

**1. La resuscripción ya existe y no hay que escribirla.** `Aoe2Widget._update_subscribed_profiles()`
ya compara el conjunto de ids con el que tiene suscrito y, si ha cambiado, hace
`store.clear()` + `socket.restart(url)`; si no, no toca nada. El conjunto es
`{ids del top} | watch_profile_ids` y la URL la construye `build_ongoing_socket_url()`. Basta con
que el top descargado sea el del ámbito nuevo para que la resuscripción salga sola.

**2. `rankCountry` ya viene en las dos fuentes y hoy se tira.** En el fixture de la clasificación
los 10 jugadores traen `rankCountry`, y en los eventos del WebSocket el primer jugador viene con
`rank: 122` y `rankCountry: 5` (puesto 122 mundial, 5 en su país). `LeaderboardPlayer` y
`LivePlayer` no declaran el campo, así que `extra="ignore"` lo descarta en silencio.

**2 bis. `rankCountry` es siempre el puesto dentro del país *del jugador*, no el del país vigilado.**
Es el mismo hecho del punto anterior, visto por el otro lado, y es la trampa del diseño: el evento
en vivo de una partida cuyo jugador es estadounidense trae `rankCountry: 5` aunque el widget esté
vigilando el ranking español. Tomar ese campo sin mirar el país del jugador pinta "ES #5" con un
número del ranking de Estados Unidos, que es lo que pasó en la primera implementación. Los datos
traen `country` en las dos fuentes, así que la comprobación es posible y barata.

**3. Comprobado contra la API real que `country` filtra y en qué formato.** Petición de
verificación a `?country=es&page=1&per_page=5`: los 5 jugadores salen con `country: "es"` (minúsculas,
código ISO de dos letras) y `rankCountry` 1 a 5. Con `per_page=100` y `page` 1, 2 y 3 salen 300
jugadores, todos `es`, con `rank` y `rankCountry` continuos del 1 al 300. El ranking español tiene
2078 jugadores, así que 250 caben de sobra. `per_page=100` sigue siendo el techo (por encima, la API
responde 422), así que el modo España cuesta las mismas tres peticiones que el Global.

**4. La cabecera de 64 px es el límite real del selector.** `CARD_HEADER_HEIGHT` son 64 px con
márgenes verticales de `SPACE_XS`, o sea 48 px útiles, y `test_theme.py` ya comprueba que un control
de `CONTROL_LARGE` (48) encaja justo y que todo control interactivo mide al menos `TOUCH_TARGET` (44).
No hay sitio para más alto, y 44 no es múltiplo de 8, que es lo que vigila
`test_theme.py:350-368`.

**5. Ya hay un `Chip` checkable con estado marcado y un patrón de grupo exclusivo.** `Chip` inherits
de `QPushButton`, es checkable, tiene cursor de mano y su `:checked` lo pinta la hoja global con
borde de acento. `NewsWidget` ya hace exactamente lo que hace falta con un `QButtonGroup` exclusivo
sobre varios `Chip` (`news_widget.py:144-173`).

**6. Las preferencias de AoE2 no se podían editar desde la UI.** `Aoe2Widget` recibía `prefs` pero
no `persist_prefs`, y copiaba `watch_profile_ids` en el constructor (`aoe2_widget.py:77`). Con
`country_filter` hay que inyectarle el callback, siguiendo el orden `(..., prefs, persist_prefs)`
de Música y Noticias. `Aoe2Prefs` es mutable a propósito, así que asignar y llamar al callback es
todo el patrón de escritura.

**7. `load_prefs` no perdona un valor inválido.** Si el JSON no valida, lo renombra a `.bak`, avisa
por log y devuelve los defaults: un `prefs.json` con un valor raro en una clave nova se pierde
entero. Esto condiciona el tipo del campo.

## Goals / Non-Goals

**Goals:**

- Que el cambio de ámbito sea una descarga más, no un segundo camino de código: la resuscripción,
  el estado de carga y el error los pone el flujo que ya existe.
- Que el selector no añada un componente, un token ni una regla QSS nueva.
- Que el formato del puesto tenga un único sitio donde se decide, porque aparece en dos widgets.
- Que la petición del ámbito Global no cambie ni un byte respecto a la actual.

**Non-Goals:**

- No se toca el orden de las partidas, el destino del click en la `MatchCard` ni la cuenta de
  partidas de la cabecera: los tres siguen hablando de puestos mundiales. Ver "Decisiones" 9.
- No se oculta la columna de país en modo España (ver propuesta, "Fuera de alcance").
- No se generaliza a más países ni se hace un selector de país configurable.

## Decisions

**1. `country` como parámetro opcional, ausente en Global.** `fetch_top_players` gana
`country: str | None = None` y `_fetch_page` solo lo mete en `params` si no es `None`.

*Por qué:* el test actual comprueba `page` y `per_page` de la URL mundial, y "no enviar el
parámetro" es la única forma de que ese test siga significando "la petición no ha cambiado".
*Alternativas:* enviar siempre `country` con valor vacío_sq → la API no lo documenta y devolvería 422
o ignoraría el filtro en silencio, que es el peor resultado posible (creer que filtas y no filtrar);
un segundo método `fetch_top_country_players` → duplica paginación, orden y recorte.

**2. `country_filter: str | None`, no `Literal["es"] | None`.** El campo acepta cualquier cadena y la
UI trata como Global todo lo que no sea `"es"`.

*Por qué:* un `Literal` convierte un `prefs.json` editado a mano con `"fr"` en un archivo que no
valida, y `load_prefs` lo renombra a `.bak` y borra de paso `ui_scale`, los temas de noticias y los
perfiles vigilados. El coste de un `str` es una comparación.
*Alternativas:* `Literal` con un validador que normalice a `None` → más maquinaria para un caso que
no va a ocurrir en la práctica; guardar un booleano `spain_only` → un booleano por cada país
posible, y el día que haya un segundo país hay que migrar el archivo.

**3. El selector son dos `Chip` en un `QButtonGroup` exclusivo.** Se construye en
`_build_header_actions` y se mete en `header_actions_layout()` antes del punto de estado. Sin
acento: `set_accent` añadiría el indicador "●  " al texto, que aquí sobra porque el `:checked` de la
hoja global ya marca el segmento activo con el borde de acento.

*Por qué:* es el patrón que `NewsWidget` ya usa para sus filtros, con el componente que ya existe y
sus cuatro estados. Un componente `SegmentedSelector` nuevo sería una abstracción con una única
implementación, que es justo lo que `AGENTS.md` prohíbe.
*Alternativas:* `QComboBox` (la del diálogo de temas tuvo que recibir reglas propias al migrarla, y
un desplegable de dos opciones en una cabecera es un control de formulario, no un selector de
ámbito); dos `QPushButton` pelados (sin el `:checked` de `Chip` habría que escribirlo en
`style.qss.tmpl`).

**4. 48 px, no 44.** Los segmentos miden `CONTROL_LARGE`.

*Por qué:* 44 no es múltiplo de 8 y `test_theme.py:350-368` falla con cualquier constante de tamaño
que no lo sea; 48 cumple el suelo de `TOUCH_TARGET` y es lo que cabe en la cabecera de 64 px. El
requisito de `ui-design` dice "al menos 44 × 44", y 48 lo cumple sin tocar ningún requisito ni
añadir token.

**5. Ancho de segmento medido con `sizeHint()`, no con la métrica de la fuente.** Se toma el
`sizeHint().width()` mayor de los dos segmentos y se fija como ancho de los dos.

*Por qué:* el `padding: 8px` y el borde de `Chip` vienen de la hoja global, así que el ancho útil es
el `sizeHint` y no `fontMetrics` + un `COLUMN_PADDING` que habría que duplicar aquí.
*Alternativas:* la receta de `MatchCard._sample_width` / `_column_width` (métrica + constante de
padding) → habría que mantener la constante al día con la hoja global.

**6. El socket no se para mientras se descarga el top nuevo.** Al pulsar un segmento se guarda la
preferencia y se llama a `refresh()`, que pone el widget en estado de carga. `store.clear()` y
`socket.restart(url)` ocurren en `_update_subscribed_profiles()` cuando llegan los ids nuevos, que es
donde ese código ya vive y donde ya se compara el conjunto de ids.

*Por qué:* parar el socket durante la descarga deja una ventana sin partidos y sin noticias de
ninguna parte, y obliga a una reconexión extra (cerrar y abrir) en lugar de una (reiniciar). Además,
si la descarga falla, la suscripción anterior sigue viva detrás del estado de error, que es lo que
dice el requisito.
*Alternativas:* `store.clear()` + parar en el clic y arrancar al llegar la respuesta → dos eventos de
socket en lugar de uno, y sin datos durante la descarga.

**7. Los segmentos se deshabilitan durante la descarga.** `_finish_loading()` los vuelve a
habilitar, igual que `NewsWidget` hace con sus botones de cabecera.

*Por qué:* el guardián `if self._loading: return` de `refresh()` descartaría el segundo clic sin
explicar nada, que es peor que un control visibly atenuado. Además evita elTemporal de tener dos
descargas y dos reinicios de socket compitiendo.
*Alternativas:* una bandera "cambio pendiente" que se aplique al terminar la descarga → más estado
y un cambio de ámbito con un clic de retraso.

**8. `SPAIN_COUNTRY = "es"` en el cliente, no en la UI.** La constante vive en
`services/aoe2/client.py`, que es quien la envía, y la UI la importa para las etiquetas de los
segmentos.

*Por qué:* evita el string mágico en dos módulos. `services/` sigue sin importar PySide6 y la
constante es un dato del dominio de la API, no de la presentación.
*Alternativas:* una tabla `{"es": "ES"}` de etiquetas → es un mapa de un elemento disfrazado de
generalidad, y el formato del prefijo se resuelve en la función de formateo.

**9. El orden y el destino del click siguen con el puesto mundial.** `_match_sort_key`,
`_player_rank` y `MatchCard._best_player` no cambian.

*Por qué:* el requisito del selector no habla de orden, y mezclar "ordenado por puesto nacional" con
"las partidas vigiladas primero" daría una lista cuyo criterio no se puede explicar en una línea. El
"mejor jugador" de la partida es además el que se abre en aoe2companion, y ese enlace es el mismo
en los dos ámbitos.

**10. Un módulo `ranks.py` con la resolución y el formato del puesto.**
`format_rank(rank, *, national)` devuelve `"#3"`, `"ES #3"` o `"—"`, `belongs_to_scope` decide si el
puesto nacional de un jugador es del país vigilado, y la resolución es: puesto nacional si el
jugador es del país, tomado del evento en vivo y si no del top descargado; si no, el puesto mundial
con la misma precedencia.

*Por qué:* el formato aparece en `MatchCard` y en `_PlayerRow`, y la precedencia (evento en vivo
primero, top descargado después) es la misma que ya usa `_rank_for` en Global. Con un módulo los dos
widgets comparten las dos cosas y hay un test unitario que no necesita construir una `MatchCard`.
La comprobación de país vive aquí y no en los widgets porque es la regla que evita el error del
punto 2 bis y tiene que ser la misma en los dos sitios.
*Alternativas:* repetir el `f"#{rank}"` y su `if` en los dos widgets → dos sitios que divergen;
un objeto `RankLookup` con métodos → un contenedor para dos diccionarios y una bandera, con una
única implementación.

**10 bis. A los dos hijos les llega el país vigilado, no un booleano.** `MatchCard` y
`TopPlayersList` reciben `scope_country: str | None` en vez de `national_scope: bool`.

*Por qué:* el booleano bastaba para elegir el formato, pero no alcanza para saber si el puesto
nacional de un jugador es el del país vigilado, que es justo la comprobación del punto 2 bis. El
widget normaliza una sola vez con `active_scope()` y reparte el valor; el booleano se deriva donde
hace falta con `bool(scope_country)`.

**11. El ancho de la columna del puesto se mide con el texto del formato activo.** `MatchCard` y
`_PlayerRow` miden la columna con `"#250"` o con `"ES #250"` según el ámbito.

*Por qué:* si se midiera siempre con la muestra larga, la columna gastaría 20 px de más en Global;
si se midiera siempre con la corta, "ES #250" se recortaría con "…" en modo España. Y como el
ancho se mide en el constructor de cada fila, cambiar de ámbito ya redibuja las filas con el ancho
nuevo.

**12. `Aoe2Widget(client, prefs, persist_prefs, socket=None)`.** El callback va en tercera posición
como en Música y Noticias, y `socket` se queda al final para que los tests lo sigan pasando de
forma explícita.

## Risks / Trade-offs

- **El filtro `country` no está documentado por el proveedor.** Si mañana lo quitan, el widget
  descarga el top mundial mientras la cabecera dice "España" y todos los puestos salen "ES #N" sin
  que sea verdad. → La comprobación contra la API real es la primera tarea y bloquea la
  implementación; el resultado queda escrito en `docs/DECISIONS.md`. El único síntoma sería ver un
  "ES #1" en un puesto que el usuario no reconoce, y se ve a los diez segundos mirando la lista.
- **Que `rankCountry` desaparezca de la respuesta.** `extra="ignore"` hace que el campo se caiga en
  silencio y todos los puestos vuelvan a "#N". → Aceptado: es el mismo comportamiento que hoy con
  cualquier campo opcional del modelo, y el prefijo solo se aplica cuando el dato está.
- **Que un jugador venga sin `country` en un evento en vivo.** Se le cae al puesto mundial aunque
  sea español, porque no hay forma de saberlo. → Aceptado: el fixture real trae `country` en todos
  los jugadores y el top descargado en ámbito España viene filtrado, así que el caso es raro, y
  un "#N" correcto es mejor que un "ES #N" que puede no ser verdad.
- **España con menos de 250 jugadores.** El contador diría "de N" con N menor que 250, porque el
  denominador es `len(self._players)`. Hoy no hay 2078 jugadores, y el comportamiento es el
  correcto.
- **Dos reinicios de socket si se pulsa dos veces seguidas.** El selector deshabilitado durante la
  descarga lo evita, pero un reinicio sigue siendo un parón de unos segundos: es el precio de
  cambiar a otro top de 250 jugadores, y no hay forma de evitarlo sin mantener dos suscripciones.
- **`MatchCard` crece a siete parámetros.** Se acepta porque los dos diccionarios de puesto van
  juntos y su orden es simétrico; si mañana hicieran falta más datos por jugador, la decisión 10
  (objeto de consulta) es el sitio donde se remedía.

## Migration Plan

- `prefs.json`: clave nueva y opcional. Un archivo que no la tiene valida igual y arranca en Global;
  no hace falta migración ni versión de esquema.
- Rollback: quitar el selector y el parámetro `country` deja el widget como está. La clave
  `aoe2.country_filter` se puede quedar en el archivo sin efecto, porque `Aoe2Prefs` la seguiría
  declarando con su valor por defecto.
- Sin cambios en `services/` que rompan a otros consumidores: `fetch_top_players` solo añade un
  parámetro con valor por defecto y el modelo solo añade un campo opcional.

## Open Questions

Ninguna. Lo único que no está verificado por una fuente del proveedor es si `country=es` es un
parámetro soportado a largo plazo, y eso se responde con una petición real, que es la primera tarea
de `tasks.md`.
