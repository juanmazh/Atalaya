# Design

## Context

Las restricciones que condicionan el diseño están en el comportamiento de Qt, no en PyDesktop.
Verificadas contra `style.qss.tmpl` y contra el código de los catorce módulos de `ui/`:

**1. La hoja local gana a la hoja global.** `QWidget::setStyleSheet` tiene prioridad sobre la
hoja de la aplicación para ese widget y sus hijos. Hay catorce llamadas, y varias sobre objetos
que la plantilla global también estiliza:

```
  hoja global (build_stylesheet)          hoja local (widget)
  ---------------------------------------  |  ----------------------------------
  QWidget#CardHeader { border-bottom }    |  card.py:91 con acento -> GANA
  QPushButton#Chip { ... }               |  chip.py:25            -> GANA
  QFrame#MatchCard { ... }                |  match_card.py:64      -> GANA
  QFrame#MatchCard:pressed { ... }        |  (no existe)           -> NUNCA
  QPushButton#Chip:hover                  |  featured_card.py:135  -> GANA
```

Consecuencia: una regla `:pressed` global para `MatchCard`, `NewsCard`, `FeaturedCard` o
`ResultItem` no se vería nunca. Cualquier estado nuevo en esos widgets tiene que entrar por su
hoja local, lo que ata cada estado a un archivo.

**2. QSS no interpola valores, solo alterna entre reglas.** Una dynamic property decide qué
regla se aplica, no qué color se pinta. Sirve para mapear un estado a un color de tema (`watched`,
`checked`), pero no para inyectar el color de un tema de noticias o el color de un jugador.
Esos necesitan una cadena construida en Python.

**3. `min-height` en QSS no incluye padding ni borde.** El modelo de caja de Qt es
`content + padding + border`. Un `QPushButton` con `padding: 8px` y `border: 1px` mide
`min-height + 18`. Para un total de 48 px el token vale 30, que no es múltiplo de 8 y va a
parecer un error a quien lea la plantilla.

**4. Los tamaños no escalan con `ui_scale`.** `build_stylesheet(ui_scale)` solo multiplica las
tipografías. Los controles, márgenes y paddings se quedan fijos, así que subir la escala no
rompe la alineación de la escala de 8 y no hace falta un segundo sitio donde colocar el token.

**5. No hay animaciones disponibles en QSS.** No existe `transition`, así que "más vivo" se
expresa con más estados y con las intensidades correctas, no con transiciones. Cualquier
fundido entre estados exigiría `QPropertyAnimation` en Python, que es lo que el requisito de
"Movimiento contenido" restringe a un solo caso hoy.

## Goals / Non-Goals

**Goals:**

- Que la escala de 8 pt sea una regla que un test pueda comprobar, no una convención.
- Que añadir un control nuevo no obligue a inventar sus estados: se escriben una vez en la
  plantilla y se heredan.
- Que `NewsCard`, `FeaturedCard`, `MatchCard` y `ResultItem` compartan una sola implementación
  de tarjeta pulsable, de modo que sus cuatro estados no puedan divergir.
- Que los objetivos táctiles se garanticen desde la hoja de estilos, que es donde nace el alto
  de los botones de texto, y no desde constantes que solo existen para algunos controles.

**Non-Goals:**

- Rediseñar el indicador de `QCheckBox` o la flecha del `QComboBox`. Se les da estados, no
  aspecto nuevo.
- Hacer que el espaciado escale con `ui_scale` (ver Context 4).
- Eliminar las hojas locales. Siguen siendo necesarias para los colores que vienen de datos
  externos; lo que cambia es que pasan a generarse desde un punto compartido.

## Decisions

### D1. Escala de 8 pt con medio peldaño explícito

`SPACE_2XS` 4, `SPACE_XS` 8, `SPACE_SM` 12, `SPACE_MD` 16, `SPACE_LG` 24, `SPACE_XL` 32.

El 4 es medio peldaño y está justificado: la barra de acento de `NewsCard` mide 4 px de ancho
y el margen vertical de las filas del top-250 también necesita un ajuste de media unidad. La regla del
test será "el valor está en la tupla de la escala", no "es múltiplo de 8", porque la versión
estricta no admite el 4 y la versión laxa ("múltiplo de 4") dejaría pasar un 20 que no existe
en la escala.

Alternativa descartada: mantener `SPACING` como único token y solo renombrarlo. No sirve, porque
el problema no es el nombre sino que no hay peldaños intermedios y cada módulo se inventa el
suyo.

### D2. `CONTROL_LARGE = 48`, no 44

44 no es múltiplo de 8. 48 es el mayor tamaño de la escala que cabe en la cabecera de 64 px con
`SPACE_XS` de margen vertical a cada lado (`8 + 48 + 8 = 64`), y sigue cumpliendo el suelo de
44 px del requisito de objetivos táctiles, así que el texto de la spec no necesita bajar a 44.

Alternativa descartada: 40 para los botones de cabecera, que ya está en la escala y hoy es lo
que usan. Viola el suelo de 44 que la propia especificación declara. Mantener 44 como excepción
documentada se descartó porque deja la escala con una excepción que alguien va a "arreglar" más
adelante.

Coste asumido: la fila de controles de Música pasa de 148 a 160 px de ancho mínimo, y el texto
de `ResultItem` pierde 4 px. Música recibe el 30 % del ancho (stretch 3:3:4), así que hay que
mirarlo a pantalla completa.

### D3. La altura mínima de los botones de texto vive en el QSS

`QPushButton { min-height: <valor de caja de contenido> }` en la plantilla, no un
`setFixedHeight` por widget.

Los cinco controles que incumplen el suelo (Reintentar, Guardar, Cancelar, Añadir, Eliminar) no
tienen constante: su alto sale de `padding: 8px` más el texto de 15 px, unos 38 px. Un test que
recorra los `QPushButton` no los encuentra porque no hay nada que assertionar. La regla global
los cubre a los cinco y a los que se añadan después, y el valor se calcula con un helper para
que el `18` del `padding` y el `1` del `border` no tengan que aparecer sueltos:

```python
def _min_height(control: int, *, padding: int = SPACE_XS, border: int = BORDER_WIDTH) -> int:
    """Convierte un alto de token a la caja de contenido que exige el QSS de Qt."""
    return control - 2 * padding - 2 * border
```

El helper es necesario, no cosmético: sin él el `30` parece un error y alguien lo sube a 48,
con lo que todos los botones pasan a medir 66 px. El comentario tiene que decir por qué.

### D4. `ClickableCard` como base, con color por instancia resuelto en Python

`NewsCard`, `FeaturedCard`, `MatchCard` y `ResultItem` se reducen a una clase base que resuelve
el fondo, el borde, el radio y los cuatro estados. Las subclases siguen siendo dueñas de su
contenido y de su acción.

El color por instancia se resuelve con un constructor compartido en `ui/theme/` en vez de con
dynamic properties, porque Qt no interpola una property dentro de un color (Context 2). El
constructor recibe tokens y devuelve una cadena; ninguna subclase escribe un f-string de QSS.

El borde de watched de `MatchCard` es el caso que obliga: hoy se decide en Python
(`border_width = 2 if watched else 1`) porque 1 px y 2 px no pueden venir de la misma regla.
Con el constructor pasa a ser un argumento, y el estado hover también.

### D5. El focus se dibuja como borde, y el recorrido se fija

`FOCUS_WIDTH` 2 px en `BORDER_FOCUS`. Un `QPushButton` con hoja de estilos pierde el indicador
nativo, así que sin una regla `:focus` explícita el foco de teclado es literalmente invisible.
Además no hay ningún `setTabOrder` en el proyecto, así que el recorrido por defecto de Qt no
coincide con el orden visual de un dashboard de tres columnas.

### D6. `SPLITTER_THICKNESS = 8` con hover

El handle del splitter de AoE2 es el único control dividible de la aplicación y hoy es
`background: transparent`. Con grosor y hover pasa a ser un control, y de paso se arregla que
`Aoe2Widget` meta su contenido sin márgenes mientras las otras dos tarjetas heredan `SPACE_MD`.

### D7. `RADIUS = 14` se queda fuera de la escala

El radio es una escala propia y 14 no es múltiplo de 8. Forzarlo a 16 cambia la silueta de
todas las tarjetas a cambio de nada. Se documenta la excepción en lugar de forzar la escala.

## Risks / Trade-offs

- **Una regla global puede pintar de más.** El selector existente
  `QScrollArea > QWidget > QWidget { background: transparent }` es amplio y puede repintar las
  tarjetas nuevas. Mitigación: al añadir las reglas de `ClickableCard`, comprobar el orden de
  los selectores en la plantilla y añadir el `objectName` al selector que haga falta.
- **Migrar a `ClickableCard` toca cuatro widgets a la vez.** Un error en la base se ve en tres
  columnas simultáneamente. Mitigación: la base se escribe y se testea sola antes de migrar
  ninguna subclase, y las cuatro migraciones son tareas independientes en `tasks.md`.
- **`48` en la cabecera deja 0 px de holgura.** Si un control futuro necesita más, el
  `setFixedHeight(64)` de la cabecera no cede. Mitigación: un test que fije
  `CONTROL_LARGE <= HEADER_HEIGHT - 2 * SPACE_XS` para que el conflicto salte al añadir el
  botón y no al verlo en pantalla.
- **+12 px en la fila de controles de Música.** Con un ancho de pantalla pequeño los tres
  botones y el slider de volumen pueden apretarse. Mitigación: la verificación manual a
  pantalla completa lo comprueba en la pantalla real del portátil, que es el caso de uso.
- **Más reglas en la plantilla.** Una hoja más larga es más difícil de leer. Mitigación: los
  estados se agrupan por control y en el mismo orden, y cada token tiene una línea de
  comentario con su regla de conversión.
- **Los tokens de color no añaden tonos, solo los nombran.** `BORDER_STRONG` es
  `COLORS["text_muted"]`, igual que el hover que ya usa el scrollbar. El riesgo es que dos
  nombres distintos apunten al mismo color y alguien cambie uno creyendo que cambia el
  otro. Mitigación: el test de tema comprueba que `BORDER_SUBTLE`, `BORDER_STRONG` y
  `BORDER_FOCUS` son valores distintos entre sí.

## Migration Plan

Todo el cambio es de tema y de layout: no toca modelos, ni red, ni preferencias, ni la
persistencia. No hay migración de datos.

El orden importa porque el paso 2 depende del 1 y el 4 depende del 3:

1. Tokens y helper de `qss.py`. No cambia nada visualmente, solo introduce las constantes.
2. Reglas de estado y altura mínima en la plantilla. Arregla Reintentar, Guardar, Cancelar,
   Añadir, Eliminar y los chips, y hace visible el foco. Es el paso con más apalancamiento por
   beneficio y el que se puede verificar sin tocar widgets.
3. `ClickableCard` escrito y testado, sin que lo adopte nadie.
4. Migración de `NewsCard`, `FeaturedCard`, `MatchCard` y `ResultItem`, una por tarea.
5. Barrido de los alias de espaciado y tamaños en el resto de módulos.
6. `setTabOrder` y cursor de mano en los controles que no lo tienen.

Rollback: revertir el commit. No hay estado persistido que recuperar.

## Open Questions

Ninguna que afecte a las specs, al enfoque o al desglose de tareas.
