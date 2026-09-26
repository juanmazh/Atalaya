# aoe2-live Specification

## Purpose
El widget de AoE2 en directo: qué clasificación vigila (la mundial de RM 1v1 o la de un país
concreto), cómo se elige ese ámbito, qué puesto se muestra en cada modo y cómo se cuenta a los
jugadores que están jugando ahora mismo.

## Requirements

### Requirement: Ámbito de vigilancia por país
El widget SHALL vigilar por defecto la clasificación mundial de RM 1v1, y SHALL vigilar la
clasificación de un país cuando el usuario elija ese ámbito. La descarga del top SHALL enviar el
parámetro `country` con el código ISO en minúsculas del país elegido (`es` para España) y SHALL
omitirlo por completo en el ámbito mundial, de modo que la petición mundial sea idéntica a la
actual. La respuesta en ámbito de país SHALL estar compuesta solo por jugadores de ese país. El
tamaño del top, el número de páginas y el orden por puesto SHALL ser los mismos en los dos
ámbitos, y el ranking descargado en ambos SHALL tener el tamaño configurado en las preferencias
(250 por defecto).

#### Scenario: Descargar el top español
- **WHEN** se descarga el top con ámbito España
- **THEN** la petición lleva `country=es` y los jugadores devueltos tienen todos `country` "es",
  con `rank` y `rankCountry` correlativos y sin huecos entre las páginas

#### Scenario: Descargar el top mundial
- **WHEN** se descarga el top con ámbito Global
- **THEN** la petición no lleva ningún parámetro `country`

#### Scenario: Los tres páginas del top
- **WHEN** se descarga un top de 250 jugadores con cualquier ámbito
- **THEN** se piden las páginas 1, 2 y 3 de 100 jugadores cada una, y el resultado se ordena por
  puesto y se recorta a 250

### Requirement: Puesto nacional disponible en los datos
Los datos de un jugador SHALL incluir su puesto nacional, tanto en la clasificación descargada
como en los eventos de partida en vivo, y ese valor SHALL ser opcional: un jugador sin puesto
nacional conocido no es un error. El puesto nacional MUST NOT sustituir al mundial en el ámbito
Global.

#### Scenario: El puesto nacional viene en la respuesta
- **WHEN** se convierte un jugador de la API con `rankCountry`
- **THEN** su puesto nacional queda disponible y su puesto mundial sigue siendo el que ya se
  mostraba

#### Scenario: Jugador sin puesto nacional
- **WHEN** la respuesta no trae `rankCountry`
- **THEN** el jugador se representa con puesto nacional desconocido y el resto de sus datos se
  convierte sin error

### Requirement: Selector segmentado de ámbito
La cabecera del widget de AoE2 SHALL mostrar un selector de dos segmentos con el texto "Global" y
"España", a la izquierda del indicador "● N en directo". Los segmentos SHALL medir `CONTROL_LARGE`
(48 px) de alto, cumplir el suelo táctil de 44 px y compartir el mismo ancho, que SHALL tomarse
del tamaño natural del segmento más ancho una vez aplicada la hoja de estilos y no de una
constante. El segmento del ámbito
activo SHALL ser el marcado, los dos SHALL ser excluyentes entre sí y el selector MUST NOT usar
emojis ni banderas, que Windows no pinta. La cabecera SHALL conservar su altura de 64 px con el
selector dentro, y el texto de cada segmento SHALL ser legible a la distancia a la que se mira la
pantalla.

#### Scenario: Selector en la cabecera
- **WHEN** se muestra el widget de AoE2
- **THEN** a la izquierda del indicador "● N en directo" hay dos segmentos de 48 px de alto con
  "Global" y "España", del mismo ancho, y la cabecera sigue midiendo 64 px

#### Scenario: Sin banderas
- **WHEN** se inspecciona el texto de los segmentos
- **THEN** son exactamente "Global" y "España", sin emojis ni banderas

#### Scenario: Solo un segmento activo
- **WHEN** el ámbito activo es España
- **THEN** el segmento "España" está marcado y el de "Global" no, y no hay forma de tener los dos
  marcados a la vez

### Requirement: Persistencia del ámbito elegido
El ámbito elegido SHALL guardarse en las preferencias del usuario bajo la clave
`aoe2.country_filter`, con `null` para el ámbito Global y `"es"` para España, y SHALL restaurarse
al arrancar. Cada cambio de ámbito SHALL guardarse en el archivo de preferencias en el momento,
sin esperar a cerrar la aplicación. Un valor guardado que no sea `"es"` SHALL tratarse como Global
en lugar de invalidar el resto de las preferencias.

#### Scenario: Elegir España y reabrir la aplicación
- **WHEN** se elige el ámbito España, se cierra la aplicación y se vuelve a abrir
- **THEN** `aoe2.country_filter` vale `"es"` en el archivo de preferencias y el widget arranca con
  el segmento "España" marcado y vigilando la clasificación española

#### Scenario: Volver a Global
- **WHEN** se elige el ámbito Global
- **THEN** `aoe2.country_filter` vuelve a `null` en el archivo de preferencias

#### Scenario: Valor desconocido en el archivo
- **WHEN** el archivo de preferencias contiene un valor distinto de `"es"`
- **THEN** el widget arranca en Global y el resto de las preferencias se conserva

### Requirement: Resuscripción al cambiar de ámbito
Al cambiar de ámbito, el widget SHALL volver a descargar el top del ámbito nuevo, SHALL mostrar el
estado de carga mientras la descarga está en curso y MUST NOT aceptar un cambio de ámbito
entretanto. Cuando la descarga termine con éxito, el widget SHALL vaciar las partidas que tenía
guardadas y reabrir la escucha de partidas en directo con los ids del top nuevo más los perfiles
vigilados. Si la descarga falla, el widget SHALL mostrar el error con su botón "Reintentar" y SHALL
mantener la escucha anterior en su sitio.

#### Scenario: Cambiar a España con partida en pantalla
- **WHEN** hay partidas en directo y el usuario elige el ámbito España
- **THEN** el widget muestra el estado de carga, y al llegar la respuesta las partidas anteriores
  han desaparecido y la escucha se ha reabierto con los ids del top español más los perfiles
  vigilados

#### Scenario: El botón no acepta clicks durante la carga
- **WHEN** el widget está descargando el top
- **THEN** los dos segmentos se ven atenuados y no cambian de ámbito

#### Scenario: Fallo al cambiar de ámbito
- **WHEN** la descarga del top del ámbito nuevo falla
- **THEN** el widget muestra el error con "Reintentar" y el selector conserva el ámbito nuevo
  elegido

### Requirement: Puesto mostrado según el ámbito
En el ámbito Global, el puesto que se muestra en las partidas en directo y en la lista del top SHALL
ser el mundial, con el formato "#N". En el ámbito de un país, SHALL ser el nacional, con el
prefijo del código del país en mayúsculas y un espacio, con el formato "ES #N". El puesto nacional
de un jugador de una partida SHALL buscarse primero en el evento en vivo y, si no lo trae, en el
top descargado. El widget MUST NOT presentar como nacional el puesto de un jugador que no es del
país vigilado, porque el evento en vivo trae el puesto de cada jugador dentro de su propio país y
ese número no pertenece a la clasificación que se está vigilando. Si el puesto nacional no procede
o se desconoce, el widget SHALL mostrar el puesto mundial con su formato de siempre. La columna del
puesto SHALL medir su ancho con la métrica de la fuente usando como muestra el texto del formato
activo, para que el cambio de ámbito no recorte el texto ni desplace el resto de la fila.

#### Scenario: Puesto nacional en una partida
- **WHEN** el widget está en ámbito España y una partida trae un jugador español con puesto nacional 3
- **THEN** su fila muestra "ES #3"

#### Scenario: Puesto mundial en una partida
- **WHEN** el widget está en ámbito Global y una partida trae un jugador con puesto 3
- **THEN** su fila muestra "#3"

#### Scenario: Rival de otro país
- **WHEN** el widget está en ámbito España y una partida trae un jugador de otro país con puesto
  12 en su país y puesto 640 en el mundo
- **THEN** su fila muestra "#640", sin prefijo, porque ese 12 no es un puesto de la clasificación
  española

#### Scenario: Puesto nacional desconocido
- **WHEN** el widget está en ámbito España y de un jugador español solo se conoce el puesto mundial
- **THEN** su fila muestra "#3", sin prefijo, igual que en Global

#### Scenario: Sin ningún puesto
- **WHEN** no se conoce ni el puesto nacional ni el mundial de un jugador
- **THEN** su fila muestra un guion, en los dos ámbitos

### Requirement: Contador de jugadores en juego
El contador inferior de la lista del top SHALL mostrar cuántos de los jugadores del top están
jugando y cuál es el tamaño del top, con el formato "N jugando de M", en los dos ámbitos. El
tamaño SHALL ser el número real de jugadores descargados, no una constante. El número de
partidas en directo de la cabecera SHALL contar partidas, no jugadores, en los dos ámbitos.

#### Scenario: Contador en cada ámbito
- **WHEN** el widget muestra el top de 250 jugadores del ámbito que sea y uno de ellos está
  jugando
- **THEN** el contador dice "1 jugando de 250"

#### Scenario: Contador de partidas
- **WHEN** hay tres partidas en directo
- **THEN** el indicador de la cabecera dice "3 en directo", con independencia del ámbito
