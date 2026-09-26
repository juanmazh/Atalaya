# Spec Delta

## MODIFIED Requirements

### Requirement: Tokens de diseño como única fuente de verdad
El sistema SHALL definir en `src/pydesktop/ui/theme/tokens.py` todos los colores, tamaños de
fuente, radio, la escala de espaciado, los tamaños de control, de icono y de indicador, y el
grosor de los separadores. El QSS global SHALL generarse a partir de esos tokens con
`build_stylesheet(ui_scale)`. Ningún archivo de `src/pydesktop/ui` salvo `tokens.py` MUST
contener literales de color hexadecimal, MUST NOT declarar una constante propia de espaciado,
de tamaño de control o de tamaño de icono, y MUST NOT contener un valor en píxeles que no
sea `0` y no se interpole desde un token. Los colores que vienen de datos externos (color del
jugador en AoE2, color de un tema de noticias guardado en `prefs.json`) son la única excepción.

La escala de espaciado SHALL ser `SPACE_2XS` 4, `SPACE_XS` 8, `SPACE_SM` 12, `SPACE_MD` 16,
`SPACE_LG` 24 y `SPACE_XL` 32, y todo margen, espaciado y `padding` de `src/pydesktop/ui` y de
la plantilla QSS SHALL tomar su valor de ella. El primer peldaño es la mitad del segundo a
propósito, para permitir ajustes de media unidad; cualquier otro valor MUST considerarse un
error. Los tamaños de control SHALL ser `CONTROL_SMALL` 32, `CONTROL_MEDIUM` 40 y
`CONTROL_LARGE` 48. Los tamaños de icono SHALL ser `ICON_SMALL` 16, `ICON_MEDIUM` 20 e
`ICON_LARGE` 24, y los de indicador `DOT_SMALL` 8, `DOT_MEDIUM` 12 y `DOT_LARGE` 16. Ambas
escalas son de 4 y no de 8 porque un icono de 24 px junto a un `padding` de 8 px queda
suelto, y los puntos redondos nunca se alinean con una retícula de 8.

#### Scenario: Cambiar un color del tema
- **WHEN** se modifica un valor de `COLORS` en `tokens.py`
- **THEN** el cambio se refleja en toda la aplicación sin tocar ningún otro archivo

#### Scenario: Color escrito a mano en un widget
- **WHEN** un archivo de `ui/` distinto de `tokens.py` contiene un literal `"#RRGGBB"`
- **THEN** el test de tema falla

#### Scenario: Constante de espaciado local
- **WHEN** un archivo de `ui/` declara una constante usada como margen, espaciado, `padding`,
  tamaño de control o tamaño de icono
- **THEN** el test de tema falla

#### Scenario: Número suelto en la plantilla QSS
- **WHEN** la plantilla QSS contiene un literal en píxeles distinto de `0` que no se interpole
  desde un token
- **THEN** el test de tema falla

### Requirement: Anatomía de la Card
Cada widget SHALL vivir dentro de una `Card` con radio `RADIUS` (14 px), borde de `BORDER_WIDTH`
(1 px) `BORDER_SUBTLE` y fondo `surface`. La cabecera MUST tener altura fija de 64 px, ocho
unidades de `SPACE_XS`, con márgenes de `SPACE_MD` horizontales y `SPACE_XS` verticales, y el
orden [icono `ICON_MEDIUM` 20 px] [título] [subtítulo] [espacio flexible] [acciones], con el
título alineado a la izquierda. El cuerpo MUST poder mostrar tres estados intercambiables:
contenido, carga y error con botón "Reintentar". Los tres widgets MUST aplicar el mismo margen
de `SPACE_MD` entre el borde de su tarjeta y su contenido, sin excepciones, y la cabecera MUST
admitir un control de `CONTROL_LARGE` con `SPACE_XS` de margen vertical a cada lado.

#### Scenario: Cabeceras alineadas
- **WHEN** se muestran las tres tarjetas, con acciones en la cabecera o sin ellas
- **THEN** las tres cabeceras tienen la misma altura y los títulos empiezan a la misma distancia del icono

#### Scenario: Fallo de red en un widget
- **WHEN** falla la descarga de datos de un widget
- **THEN** su tarjeta muestra el estado de error con "Reintentar" y los otros widgets siguen funcionando

#### Scenario: Márgenes de cuerpo iguales en las tres tarjetas
- **WHEN** Música, Noticias y AoE2 muestran su contenido normal
- **THEN** la distancia entre el borde de cada tarjeta y su contenido es la misma en las tres

#### Scenario: Botón de acción que cabe en la cabecera
- **WHEN** la cabecera mide 64 px y sus márgenes verticales son 8 px
- **THEN** un botón de 48 px encaja con 0 px de holgura y sin desbordar la cabecera

### Requirement: Objetivos táctiles cómodos
Todo control interactivo SHALL tener un área de click de al menos 44 × 44 px, porque la app se usa
con touchpad en una pantalla pequeña, y los controles principales MUST medir `CONTROL_LARGE`
(48 × 48 px): 44 no es múltiplo de 8, y 48 es el mayor tamaño de la escala que cabe en una
cabecera de 64 px. Los botones de texto, incluidos "Reintentar" y los del diálogo de temas,
MUST alcanzar ese alto mediante una regla global de altura mínima en la hoja de estilos y no
con una constante por widget, porque su alto natural sale del `padding` y se queda en unos
38 px. Las filas clicables (resultados, noticias, partidas) MUST mostrar cursor de mano y
cambio de fondo a `surface_alt` al pasar el ratón, y los botones de icono MUST mostrar cursor
de mano también.

#### Scenario: Pulsar un control con el touchpad
- **WHEN** el usuario pulsa anterior, reproducir o siguiente
- **THEN** cada botón mide al menos 44 × 44 px

#### Scenario: Botones de texto con alto táctil
- **WHEN** se muestra "Reintentar" o el diálogo de temas
- **THEN** cada botón mide 48 px de alto

#### Scenario: Botones de cabecera homogeneos
- **WHEN** se comparan los botones de la cabecera de Noticias con los controles de Música
- **THEN** ambos miden 48 × 48 px

#### Scenario: Cursor sobre un control de icono
- **WHEN** el usuario pasa el ratón por el botón de añadir a la cola
- **THEN** el cursor es de mano

## ADDED Requirements

### Requirement: Estados de interacción sistemáticos
Todo control interactivo de `src/pydesktop/ui` SHALL definir los estados `:hover`, `:pressed`,
`:focus` y `:disabled`, con los colores tomados de los tokens `BORDER_SUBTLE`,
`BORDER_STRONG`, `BORDER_FOCUS`, `SURFACE_PRESSED` y `CONTROL_TINT`. El estado `:focus` SHALL
dibujarse como un borde de `FOCUS_WIDTH` (2 px) en `BORDER_FOCUS` y MUST NOT depender del
indicador nativo de Qt, que un `QPushButton` con hoja de estilos pierde. El recorrido con `Tab`
MUST estar fijado con `setTabOrder` siguiendo el orden visual de izquierda a derecha. Los
controles cubiertos son las cinco variantes de `QPushButton`, `QCheckBox`, `QComboBox`,
`QLineEdit`, `QListWidget::item`, `QSlider`, `QTabBar::tab` y el handle de `QSplitter`. Ningún
widget que se pinte a mano MAY quedarse sin sus cuatro estados: si necesita un color por
instancia, sus reglas MUST generarse desde un constructor compartido en `ui/theme/` y no desde
una cadena escrita en el propio widget.

#### Scenario: Anillo de foco con teclado
- **WHEN** el usuario pulsa `Tab` hasta un botón de la cabecera de Noticias
- **THEN** ese botón muestra un borde de 2 px en `accent` y el control que tenía el foco deja de mostrarlo

#### Scenario: Recorrido en orden visual
- **WHEN** el usuario recorre la aplicación con `Tab` desde la búsqueda de Música
- **THEN** encuentra los controles de reproducción, la búsqueda, los filtros de Noticias y sus
  acciones de cabecera en ese orden, sin tener que volver hacia atrás

#### Scenario: Botón deshabilitado durante la descarga
- **WHEN** Noticias está descargando
- **THEN** sus botones "Actualizar ahora" y "Editar temas" se ven atenuados y no aceptan clicks

#### Scenario: Pulsación visible en una tarjeta
- **WHEN** el usuario mantiene pulsado un `NewsCard`, un `MatchCard` o un `ResultItem`
- **THEN** su fondo pasa de `surface_alt` a `surface`, igual que en las otras tres tarjetas

#### Scenario: Separador de AoE2 visible
- **WHEN** el usuario pasa el ratón por el separador entre partidas y clasificación
- **THEN** se ve una banda de 8 px que cambia de color frente a su estado normal

#### Scenario: Estados escritos a mano en un widget
- **WHEN** un archivo de `ui/` escribe una regla QSS con `:hover` o `:pressed` dentro de una
  llamada a `setStyleSheet`
- **THEN** el test de tema falla
