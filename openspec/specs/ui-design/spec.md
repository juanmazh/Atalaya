# ui-design Specification

## Purpose

Sistema visual de PyDesktop: un dashboard a pantalla completa para la pantalla del portátil, que se mira
a un metro de distancia y se toca de vez en cuando con el touchpad. Esta especificación describe el
diseño **tal como está implementado** (septiembre de 2026, tema "Medianoche"). Cualquier cambio
estético se propone como delta sobre ella con `/opsx:propose`.

Principios que guían todas las decisiones:

1. **Legible a distancia**: tamaños generosos, contraste alto y poca densidad.
2. **Identidad por widget**: cada widget se reconoce por su color y su icono, no por leer su título.
3. **Calma**: nada se mueve ni cambia de tamaño sin una razón; las actualizaciones no provocan saltos de layout.
4. **Una sola fuente de verdad**: ningún valor visual se escribe a mano fuera de los tokens.

Deuda visual conocida (candidatos a los primeros cambios):

- `NewsCard` usa márgenes 12/10 y espaciado 4, fuera de la escala de 8 pt.
- Los tamaños de control (44 px), iconos (20 y 22 px) y alturas (64 px) son constantes por módulo, no tokens.
- No hay estados hover/pressed/focus definidos de forma sistemática para todos los elementos interactivos.
- La carga se comunica con texto ("Cargando…") en lugar de esqueletos.

## Requirements

### Requirement: Tokens de diseño como única fuente de verdad
El sistema SHALL definir todos los colores, tamaños de fuente, radio y espaciado base en
`src/pydesktop/ui/theme/tokens.py`, y el QSS global SHALL generarse a partir de esos tokens con
`build_stylesheet(ui_scale)`. Ningún archivo de `src/pydesktop/ui` salvo `tokens.py` MUST contener
literales de color hexadecimal. Los colores que vienen de datos externos (color del jugador en AoE2,
color de un tema de noticias guardado en `prefs.json`) son la única excepción.

#### Scenario: Cambiar un color del tema
- **WHEN** se modifica un valor de `COLORS` en `tokens.py`
- **THEN** el cambio se refleja en toda la aplicación sin tocar ningún otro archivo

#### Scenario: Color escrito a mano en un widget
- **WHEN** un archivo de `ui/` distinto de `tokens.py` contiene un literal `"#RRGGBB"`
- **THEN** el test de tema falla

### Requirement: Paleta "Medianoche"
El sistema SHALL usar un tema oscuro azul pizarra con estos tokens: `bg #141826`, `surface #1C2233`,
`surface_alt #262E44`, `border #343E5A`, `text #E8ECF6`, `text_muted #A3ACC6`, `accent #8FA8FF`,
`success #7FD8A6`, `warning #F5C26B`, `danger #FF8A8A`. Las superficies MUST escalonarse por luminosidad
(`bg` < `surface` < `surface_alt`) para expresar profundidad sin sombras.

#### Scenario: Jerarquía de superficies
- **WHEN** una tarjeta contiene un elemento destacado (noticia destacada, partida, campo de búsqueda)
- **THEN** la tarjeta usa `surface` y el elemento interior usa `surface_alt`

### Requirement: Identidad de color por widget
Cada widget SHALL tener un color de identidad en `WIDGET_ACCENTS` (`music #F28FB0`, `news #8FA8FF`,
`aoe2 #F5C26B`). Ese color MUST aplicarse al título y al icono de su cabecera, a una franja de fondo
de la cabecera con opacidad 0.12 (`with_alpha`) y a los iconos de sus controles. Los colores semánticos
(`success`, `warning`, `danger`) MUST reservarse para estados (conectado, reconectando, error) y no
usarse como decoración.

#### Scenario: Reconocer un widget de un vistazo
- **WHEN** el usuario mira el dashboard sin leer los títulos
- **THEN** distingue Música (rosa), Noticias (azul) y AoE2 (ámbar) por el color de sus cabeceras

### Requirement: Tipografía por roles
Los textos SHALL usar la familia `Segoe UI Variable Display` (con alternativas `Segoe UI` e `Inter`)
y un rol asignado con `setProperty("role", ...)`: `caption` 13 px, `body` 15 px, `title` 18 px,
`heading` 22 px y `display` 34 px, todos multiplicados por `ui_scale`. El QSS MUST expresar esos
tamaños en puntos (px × 72 / 96) para que Qt tenga siempre un `pointSize` válido. Ningún widget MUST
fijar tamaños de fuente con `setStyleSheet` propio.

#### Scenario: Ajustar el tamaño global
- **WHEN** el usuario cambia `ui.ui_scale` en `prefs.json` a 1.15
- **THEN** todos los textos crecen en la misma proporción y ninguno queda con su tamaño anterior

### Requirement: Anatomía de la Card
Cada widget SHALL vivir dentro de una `Card` con radio `RADIUS` (14 px), borde de 1 px `border` y
fondo `surface`. La cabecera MUST tener altura fija de 64 px y el orden
[icono 20 px] [título] [subtítulo] [espacio flexible] [acciones], con el título alineado a la izquierda.
El cuerpo MUST poder mostrar tres estados intercambiables: contenido, carga y error con botón
"Reintentar".

#### Scenario: Cabeceras alineadas
- **WHEN** se muestran las tres tarjetas, con acciones en la cabecera o sin ellas
- **THEN** las tres cabeceras tienen la misma altura y los títulos empiezan a la misma distancia del icono

#### Scenario: Fallo de red en un widget
- **WHEN** falla la descarga de datos de un widget
- **THEN** su tarjeta muestra el estado de error con "Reintentar" y los otros widgets siguen funcionando

### Requirement: Layout del dashboard
La ventana principal SHALL mostrar las tres tarjetas en una fila, sin barra superior, con stretch
3:3:4 (Música, Noticias, AoE2) y 8 px de separación. La aplicación SHALL arrancar a pantalla completa
en la pantalla configurada.

#### Scenario: Arranque en la pantalla del portátil
- **WHEN** `ui.screen_index` apunta a la pantalla del portátil
- **THEN** la app ocupa esa pantalla completa y las tarjetas llenan toda la altura

### Requirement: Iconografía SVG
Los iconos SHALL ser SVG de Tabler Icons (estilo outline, licencia MIT) guardados en
`ui/theme/icons/`, coloreados en tiempo de carga con `load_icon`/`icon_for` y renderizados teniendo en
cuenta `devicePixelRatio`. Los caracteres Unicode y los emojis MUST NOT usarse como iconos.

#### Scenario: Icono nítido en pantalla HiDPI
- **WHEN** Windows usa un escalado del 125 % o superior
- **THEN** los iconos se ven nítidos, sin pixelado

### Requirement: Objetivos táctiles cómodos
Todo control interactivo SHALL tener un área de click de al menos 44 × 44 px, porque la app se usa
con touchpad en una pantalla pequeña. Las filas clicables (resultados, noticias, partidas) MUST mostrar
cursor de mano y cambio de fondo a `surface_alt` al pasar el ratón.

#### Scenario: Pulsar un control con el touchpad
- **WHEN** el usuario pulsa anterior, reproducir o siguiente
- **THEN** cada botón mide al menos 44 × 44 px

### Requirement: Textos recortados sin saltos de layout
Los textos que puedan desbordar SHALL usar `ElidedLabel`, que recorta al pintar y tiene una altura fija
de `max_lines` líneas. El código MUST NOT llamar a `setText`, `setStyleSheet` ni cambiar tamaños dentro
de `resizeEvent`.

#### Scenario: Titular largo en la noticia destacada
- **WHEN** la noticia destacada rota a un titular de 300 caracteres
- **THEN** la tarjeta mantiene su altura, el título se corta con "…" en la tercera línea y la lista de debajo no se mueve

### Requirement: Movimiento contenido
Las animaciones SHALL limitarse a transiciones cortas con significado. Hoy solo existe una: el fundido
de 250 ms de la noticia destacada, que rota cada 12 s y se pausa con el ratón encima. Las
actualizaciones de datos MUST NOT provocar saltos de layout visibles.

#### Scenario: Llegan nuevas partidas de AoE2
- **WHEN** el WebSocket entrega varias actualizaciones seguidas
- **THEN** la lista se redibuja una sola vez tras un debounce de 300 ms
