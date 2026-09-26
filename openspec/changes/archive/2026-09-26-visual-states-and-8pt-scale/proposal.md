# Proposal

## Why

Los controles interactivos no dan ninguna señal de que estén vivos: no hay estados
`pressed` ni `focus` en casi ningún sitio, el foco de teclado es invisible y al menos ocho
controles incumplen el mínimo de 44 × 44 px que la propia especificación declara.
En paralelo, el espaciado no tiene una escala real: `SPACING = 8` y `RADIUS = 14` son los
únicos tokens de espacio y dieciséis constantes de módulos de `ui/` re-declaran el número
por su cuenta, así que "escala de 8 pt" es hoy una intención y no una regla comprobable.

## What Changes

- **Escala de espaciado de 8 pt con un solo origen.** Se añaden `SPACE_2XS` (4),
  `SPACE_XS` (8), `SPACE_SM` (12), `SPACE_MD` (16), `SPACE_LG` (24) y `SPACE_XL` (32) a
  `tokens.py`, y se borran los alias de módulo (`WIDGET_SPACING`,
  `CONTENT_SPACING`, `CARD_SPACING`, `ITEM_SPACING`, `HEADER_SPACING`, `PLAYER_SPACING`,
  `ROW_HORIZONTAL_MARGIN`, `GRID_SPACING`, `WINDOW_MARGINS`, `HEADER_VERTICAL_MARGINS` y
  las re-declaraciones de 16, 44, 22 y 40). Los valores que hoy no son múltiplos de 8, en
  dieciséis constantes de Python y en la plantilla QSS, pasan a leerse de la escala.
- **Tamaño de control único de 48 px.** Se introduce `CONTROL_LARGE = 48` y se sustituye
  el 44 de `CONTROL_SIZE` y `ADD_BUTTON_SIZE`, y el 40 de `BUTTON_SIZE`, que ya incumplía
  el requisito de objetivos táctiles. 44 no es múltiplo de 8; 48 sí, y cabe exacto en la
  cabecera de 64 px (`8 + 48 + 8 = 64`).
- **Objetivos táctiles en el QSS, no en Python.** Una regla global de altura mínima sobre
  `QPushButton` cubre `Reintentar`, `Guardar`, `Cancelar`, `Añadir` y `Eliminar`, que hoy
  miden unos 38 px porque su tamaño sale del `padding: 8px` de la plantilla y no de
  ninguna constante. Hace falta un helper en `qss.py` porque en Qt `min-height` no incluye
  padding ni borde.
- **Estados `hover`, `pressed`, `focus` y `disabled` sistemáticos** en todos los controles:
  las cinco variantes de `QPushButton`, `QCheckBox`, `QComboBox`, `QLineEdit`,
  `QListWidget::item`, `QSlider`, `QTabBar::tab` y el handle del `QSplitter`. El focus deja
  de ser invisible y se fija el recorrido con `setTabOrder`.
- **Promoción de los colores de borde a tokens.** Se añaden `BORDER_SUBTLE`,
  `BORDER_STRONG`, `BORDER_FOCUS`, `SURFACE_PRESSED` y `CONTROL_TINT`. No se añade ningún
  tono nuevo: los tres primeros son alias de `border`, `text_muted` y `accent`, que ya
  existen, y los dos últimos son `surface` y `with_alpha(accent, 0.12)`. La paleta del
  scrollbar, que es el único sitio donde los estados ya se hicieron bien, se convierte en
  la referencia.
- **`ClickableCard` como base común** de `NewsCard`, `FeaturedCard`, `MatchCard` y
  `ResultItem`. Las cuatro son hoy el mismo componente copiado cuatro veces: fondo
  `surface`, borde de 1 px, radio `RADIUS`, `hover` a `surface_alt`, sin `pressed` y con
  juegos de márgenes distintos. Unificarlas resuelve los estados y la escala a la vez.
- **Token `SPLITTER_THICKNESS = 8` con hover.** El handle del splitter de AoE2 es hoy
  `background: transparent`, invisible al tacto, y es el único elemento que separa las
  partidas en directo de la clasificación. De paso, `Aoe2Widget` deja de meter el splitter
  sin márgenes mientras las otras dos tarjetas heredan 16.

### Antes / Después

**Antes**

- Al mover el ratón por un `NewsCard`, un `MatchCard` o un `ResultItem` el fondo cambia,
  pero al pulsar no hay ninguna señal. Las cuatro tarjetas se comportan de forma
  distinta: `FeaturedCard` solo cambia el borde, `ResultItem` no tiene radio, y sus
  márgenes van de 0 a 16.
- `Reintentar` mide unos 38 px y los botones de la cabecera de Noticias 40 px, por
  debajo de los 44 px que la propia especificación exige.
- Con el teclado, `Tab` no dibuja ningún anillo: `QLineEdit:focus` es la única regla de
  foco del proyecto y `QPushButton` con hoja de estilos pierde el rectángulo nativo.
- Los botones de Música miden 44 px y los de Noticias 40 px en tarjetas contiguas.
- El separador entre partidas y clasificación en AoE2 es un `QSplitter::handle` con
  `background: transparent`: no se ve ni se intuye.
- `NewsCard` usa márgenes 12/10 y espaciado 4, así que su texto no alinea con el de
  `MatchCard`, que usa 12, ni con el de la destacada, que usa 16.

**Después**

- Las cuatro tarjetas pasan por `surface` → `surface_alt` al pasar el ratón y a `surface`
  al pulsar, con la misma intensidad en las cuatro. `Reintentar`, `Guardar`, `Añadir` y los
  botones de cabecera miden 48 px en lugar de 38 y 40. El anillo de foco sigue al `Tab` y se
  ve. El separador de AoE2 es una banda de 8 px que se ilumina al pasar por encima. Márgenes,
  paddings y alturas caen todos en 4, 8, 12, 16, 24 o 32, así que los bordes de las tres
  columnas quedan alineados.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `ui-design`: se modifican los requisitos de "Tokens de diseño como única fuente de verdad"
  (el alcance de los tokens pasa de colores y tipografía a también espaciado y tamaños),
  "Anatomía de la Card" (alturas y márgenes salen de la escala) y "Objetivos táctiles
  cómodos" (48 px como tamaño real, `pressed` y `focus` añadidos al contrato, y `hover`
  en los controles que hoy no lo tienen). Se añade un requisito nuevo de estados
  sistemáticos.

## Fuera de alcance

- **Esqueletos de carga.** La deuda conocida los menciona, pero sustituyen el texto
  "Cargando…" por un cambio perceptible de la arquitectura de `StateView` y no tiene nada
  que ver con la escala ni con los estados de los controles.
- **Animación de los estados.** Qt QSS no soporta `transition`, así que cualquier
  transición entre colores exige `QPropertyAnimation` en Python. El requisito de "Movimiento
  contenido" limita hoy las animaciones a la que ya existe y no se amplía.
- **Escalar espaciado con `ui_scale`.** `ui_scale` sigue multiplicando solo las tipografías.
  Hacerlo también con el espaciado daría más de un sitio donde colocar el token.
- **`QCheckBox` y `QComboBox` en la hoja global.** Se les da `hover`, `focus` y `disabled`,
  pero no se rediseña su indicador; el `QComboBox` de idioma del diálogo es un control
  secundario y merece su propio cambio.
- **Radios en la escala de 8.** `RADIUS = 14` no es múltiplo de 8 y se queda como está: el
  radio es una escala propia y forzarlo a 16 cambia la silueta de todas las tarjetas.

## Impact

**Código.** `ui/theme/tokens.py` y `ui/theme/qss.py` crecen; `ui/theme/style.qss.tmpl`
recibe las reglas de estado y deja de tener nueve números sueltos sin token. Se toca el
`__init__` de los módulos de `ui/` que declaran tamaños o espaciados, más
`ui/components/state_view.py` y `ui/components/chip.py`. `ui/main_window.py` fija el
`setTabOrder`. Aparece `ui/components/clickable_card.py` y las cuatro tarjetas existentes
lo adoptan.

**Tests.** `tests/test_theme.py` conserva el test de colores hexadecimales y gana tres:
ningún valor de espaciado fuera de la escala, todo control interactivo con el alto
mínimo declarado, y el `ClickableCard` con los cuatro estados presentes.

**Riesgos.** `QWidget::setStyleSheet` tiene prioridad sobre la hoja de la aplicación para
ese widget y sus hijos, así que las reglas globales de `pressed` no alcanzarán a los
widgets que hoy se pintan a mano: hay que migrarlos a `ClickableCard` o a una regla global
con dynamic properties. `QScrollArea > QWidget > QWidget { background: transparent }`
puede pintar sobre las tarjetas nuevas si no se revisa el orden de los selectores.
