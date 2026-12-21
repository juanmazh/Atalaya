# Spec Delta

## Purpose

El widget de Música del dashboard: qué se busca en YouTube, cómo se reproducen los vídeos y cuándo
la reproducción pasa de la cola que compone el usuario al Mix automático de YouTube.

## ADDED Requirements

### Requirement: Dos modos de reproducción excluyentes
El widget SHALL tener exactamente dos modos, "cola" y "radio", y SHALL estar en uno solo en cada
momento. En modo "cola" SHALL mandar la cola que compone el usuario desde la búsqueda, y en modo
"radio" SHALL mandar la lista de reproducción del reproductor, que es la que decide YouTube. El
vídeo actual, el vídeo siguiente y el vídeo anterior SHALL salir de la fuente de verdad del modo
activo, y el widget MUST NOT avanzar la cola ni saltarla mientras esté en modo radio, ni dejar que
el reproductor imponga el vídeo actual en modo cola.

#### Scenario: Arranque en modo cola
- **WHEN** la aplicación arranca y el usuario no ha pulsado nada
- **THEN** el modo es "cola" y la segunda pestaña se titula "Cola (0)"

#### Scenario: Los dos modos son excluyentes
- **WHEN** el widget está en modo radio y el usuario reproduce o encola un resultado de búsqueda
- **THEN** el modo vuelve a ser "cola", la pestaña vuelve a "Cola (n)" y la lista del mix desaparece

### Requirement: Botón de radio
El widget SHALL mostrar junto a los controles de reproducción un botón con el icono SVG de Tabler
`radio`, coloreado con el acento del widget de Música, que arranque el Mix automático del vídeo que
está sonando. El botón SHALL medir lo mismo que los otros tres controles de la fila (`CONTROL_LARGE`,
48 × 48 px) y SHALL usar un icono de `ICON_LARGE` (24 px), sin ningún tamaño propio. SHALL tener
cursor de mano, nombre accesible y descripción "Radio". El Mix automático SHALL ser la playlist que
YouTube construye a partir de un vídeo, identificada como `RD` seguida de su identificador,
empezando por el índice 1, que es el primer tema parecido y no el vídeo del que parte. El botón
SHALL estar deshabilitado mientras no haya ningún vídeo que sonorice, y SHALL quedar a la derecha
del botón de siguiente y a la izquierda del interruptor de radio automática.

#### Scenario: El botón no rompe la fila de controles
- **WHEN** se muestra el widget
- **THEN** anterior, reproducir, siguiente y radio miden 48 × 48 px con iconos de 24 px, y el
  recorrido con Tab los visita en ese orden

#### Scenario: Radio sin nada que sonorizar
- **WHEN** no hay ningún vídeo en la cola ni suena ninguno
- **THEN** el botón de radio está deshabilitado y al pulsarlo no ocurre nada

#### Scenario: Radio con un vídeo sonando
- **WHEN** el usuario pulsa el botón de radio con un vídeo sonando
- **THEN** el reproductor carga la playlist de Mix automático de ese vídeo y empieza a reproducir

### Requirement: Radio automática al acabar la cola
Cuando termine el último vídeo de la cola y la radio automática esté activa, el widget SHALL entrar
en modo radio con el Mix automático de ese último vídeo, sin que el usuario tenga que hacer nada.
Cuando la radio automática esté desactivada, el widget SHALL mostrar "Fin de la cola" y detenerse. El
widget SHALL exponer la radio automática con un interruptor etiquetado "Auto" en la misma fila de
controles, a la derecha del botón de radio, que aparezca marcado por defecto y que conserve los
cuatro estados de interacción de la hoja global. Ese interruptor SHALL estar gobernado por la
preferencia `music.autoplay_radio`, un valor booleano que vale verdadero por defecto, que se
guarda en el momento de cambiarlo y cuya ausencia en el archivo de preferencias SHALL tratarse como
activada.

#### Scenario: La cola se acaba con la radio automática activa
- **WHEN** termina el último vídeo de la cola con "Auto" marcado
- **THEN** el widget entra en modo radio con el Mix automático de ese vídeo y la pestaña se titula
  "Radio", sin avisar de "Fin de la cola"

#### Scenario: La cola se acaba con la radio automática desactivada
- **WHEN** termina el último vídeo de la cola con "Auto" desmarcado
- **THEN** el widget muestra "Fin de la cola" y no entra en modo radio

#### Scenario: Cambio del interruptor
- **WHEN** el usuario marca o desmarca "Auto"
- **THEN** el valor se guarda en el archivo de preferencias en el momento, sin esperar a cerrar la
  aplicación, y sigue guardado al volver a abrirla

#### Scenario: Preferencias anteriores a esta opción
- **WHEN** el archivo de preferencias no tiene la clave `music.autoplay_radio`
- **THEN** el widget arranca con "Auto" marcado y el resto de las preferencias se conserva

### Requirement: La pestaña Radio lista el mix
En modo radio, la segunda pestaña SHALL llamarse exactamente "Radio", sin contador, y SHALL listar
los vídeos del Mix automático en el orden en que el reproductor los devuelve, marcando el que está
sonando con el prefijo "▶ " y el color de acento. La lista SHALL ser de solo lectura: un clic en
una fila o su menú contextual MUST NOT cambiar la reproducción ni quitar nada, porque la lista la
compone el reproductor y no el usuario. Cada fila SHALL mostrar la miniatura, el título y el canal
del vídeo, o su identificador si aún no hay metadatos, y SHALL mantener el mismo alto con y sin
metadatos. La miniatura SHALL medir 48 px de ancho, los 27 px que salen de su relación 16:9, y ser
la que devuelve la API, sin ningún tamaño propio fuera de esas medidas. La lista SHALL actualizarse
en el sitio cuando lleguen los metadatos, sin cambiar de pestaña ni vaciarse antes.

#### Scenario: Contenido de la lista
- **WHEN** el reproductor devuelve un Mix automático de doce vídeos y está sonando el cuarto
- **THEN** la pestaña "Radio" muestra doce filas con miniatura, título y canal, y la cuarta es la
  única con el prefijo "▶ " y el color de acento

#### Scenario: La lista antes de tener metadatos
- **WHEN** el reproductor ha devuelto los identificadores pero los títulos todavía no han llegado
- **THEN** cada fila muestra su identificador y, al llegar los metadatos, esa misma fila pasa a
  mostrar la miniatura, el título y el canal sin cambiar de alto

#### Scenario: La lista es de solo lectura
- **WHEN** el usuario hace clic en una fila o pide el menú contextual con el botón derecho en modo
  radio
- **THEN** no se reproduce ese vídeo, no se quita de la lista y no aparece ninguna acción de
  quitar

#### Scenario: El Mix todavía no ha llegado
- **WHEN** se entra en modo radio y el reproductor aún no ha devuelto la lista
- **THEN** la pestaña se titula "Radio" y la lista está vacía, sin textos de error

### Requirement: Metadatos del mix
Los identificadores del Mix automático SHALL resolverse con la YouTube Data API `videos.list` con
`part=snippet`, en lotes de hasta 50 identificadores por petición y con un coste de una unidad de
cuota por petición, ejecutados fuera del hilo de la interfaz. La resolución SHALL devolver el
título, el canal y la miniatura de cada identificador, y un identificador que YouTube no devuelva
SHALL quedarse sin metadatos sin que eso sea un error. Si la resolución falla, el widget SHALL
avisar en su línea de estado, SHALL dejar los identificadores visibles en la lista y MUST NOT
detener ni pausar la reproducción.

#### Scenario: Un lote corto
- **WHEN** hay 37 identificadores que resolver
- **THEN** se hace una sola petición con los 37 identificadores

#### Scenario: Varios lotes
- **WHEN** hay 120 identificadores que resolver
- **THEN** se hacen tres peticiones, de 50, 50 y 20 identificadores, en ese orden, y la lista
  muestra los metadatos de los que YouTube devolvió

#### Scenario: YouTube devuelve menos vídeos de los pedidos
- **WHEN** la API responde con menos elementos de los que se pidieron
- **THEN** los vídeos devueltos aparecen con sus metadatos y el resto conserva su identificador,
  sin error

#### Scenario: Falla la resolución de los títulos
- **WHEN** la petición de metadatos del Mix falla
- **THEN** la línea de estado avisa del fallo, la lista sigue mostrando los identificadores y el
  Mix sigue sonando

### Requirement: Los controles de reproducción siguen al modo
En modo radio, los botones de anterior y de siguiente SHALL pedir al reproductor el vídeo
anterior y el vídeo siguiente de su propia lista, sin tocar la cola del usuario. El fin de un vídeo
y los errores de incrustación 101 y 150 SHALL NOT cambiar de vídeo por su cuenta mientras el widget
esté en modo radio, y en modo cola SHALL seguir el comportamiento actual: saltar al siguiente de la
cola al terminar un vídeo, y avisar y saltar al siguiente cuando el vídeo no se puede incrustar. El
botón de reproducir SHALL detener y reanudar la reproducción en los dos modos.

#### Scenario: Siguiente en modo radio
- **WHEN** el widget está en modo radio y el usuario pulsa siguiente
- **THEN** el reproductor avanza a la siguiente canción de su lista y la cola del usuario no cambia

#### Scenario: Anterior en modo radio
- **WHEN** el widget está en modo radio y el usuario pulsa anterior
- **THEN** el reproductor vuelve a la canción anterior de su lista y la cola del usuario no cambia

#### Scenario: Vídeo que no se puede incrustar en modo radio
- **WHEN** en modo radio el reproductor avisa de un error 101 o 150
- **THEN** el widget avisa del error y no salta a ningún vídeo de la cola, porque la lista la
  lleva el reproductor

#### Scenario: Siguiente en modo cola
- **WHEN** el widget está en modo cola y el usuario pulsa siguiente
- **THEN** se reproduce el siguiente vídeo de la cola, igual que antes de que existiera el modo
  radio

### Requirement: Aviso de la lista del reproductor
El reproductor SHALL permitir pedir el Mix automático de un vídeo, avanzar y retroceder, y SHALL
avisar a la interfaz de cada cambio de índice de su lista de reproducción con la lista completa de
identificadores y el índice del que suena. El aviso SHALL viajar como texto JSON y SHALL validarse
antes de usarse: un aviso mal formado MUST NOT lanzar una excepción ni dejar la lista a medias, y
se SHALL registrar en el log. Mientras el reproductor no esté listo, las llamadas pendientes
SHALL encolarse y ejecutarse al estarlo, como las de reproducción, volumen y carga de vídeo.

#### Scenario: Cambio de índice en la lista
- **WHEN** el reproductor pasa del índice 0 al 1 de su lista
- **THEN** la interfaz recibe la lista completa de once identificadores y el índice 1, y lo usa
  para marcar la fila que suena

#### Scenario: Aviso mal formado
- **WHEN** el reproductor envía un aviso que no es una lista de texto con un entero
- **THEN** el aviso se descarta con un aviso en el log, el widget sigue en su estado anterior y no
  lanza

#### Scenario: Llamadas antes de que el reproductor esté listo
- **WHEN** se pide el Mix automático de un vídeo antes de que el reproductor avise de que está
  listo
- **THEN** la llamada queda encolada y se ejecuta al estar listo, sin perderse
