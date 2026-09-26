# Tasks

## 1. Tokens y conversión a la caja de Qt

- [x] 1.1 Añadir a `ui/theme/tokens.py` la escala `SPACE_2XS` 4, `SPACE_XS` 8, `SPACE_SM` 12, `SPACE_MD` 16, `SPACE_LG` 24, `SPACE_XL` 32; los tamaños `CONTROL_SMALL` 32, `CONTROL_MEDIUM` 40, `CONTROL_LARGE` 48; los iconos `ICON_SMALL` 16, `ICON_MEDIUM` 20, `ICON_LARGE` 24; los indicadores `DOT_SMALL` 8, `DOT_MEDIUM` 12, `DOT_LARGE` 16; y `BORDER_WIDTH` 1, `FOCUS_WIDTH` 2, `ACCENT_BAR_WIDTH` 4, `SPLITTER_THICKNESS` 8. Verificar con `uv run pytest -q tests/test_theme.py`.
- [x] 1.2 Añadir a `tokens.py` los alias de color `BORDER_SUBTLE` (border), `BORDER_STRONG` (text_muted), `BORDER_FOCUS` (accent), `SURFACE_PRESSED` (surface) y `CONTROL_TINT` (`with_alpha(accent, 0.12)`), sustituyendo la constante local `HEADER_ACCENT_ALPHA` de `card.py`. Verificar con un test que los tres bordes son valores distintos entre sí.
- [x] 1.3 Añadir a `ui/theme/qss.py` el helper `_min_height(control, padding, border)` que devuelve la caja de contenido, y verificar con un test unitario que `_min_height(48) == 30` y que el total reconstruido da 48.
- [x] 1.4 Pasar todos los tokens nuevos al `Template.substitute` de `qss.py`. Verificar con un test que `build_stylesheet(1.0)` no lanza y que ya no quedan plantillas sin sustituir.

## 2. Estados y altura mínima en la hoja global

- [x] 2.1 Añadir a `style.qss.tmpl` las reglas `:focus` (borde `FOCUS_WIDTH` en `BORDER_FOCUS`) y `:disabled` para las cinco variantes de `QPushButton`, con un comentario que recuerde que Qt deja de dibujar el indicador nativo. Verificar con un test que la hoja generada contiene `:focus` y `:disabled`.
- [x] 2.2 Añadir la regla global `QPushButton { min-height: ... }` calculada con el helper de 1.3, y aplicarla a `QPushButton#Chip` y a las variantes `ghost` e `icon`. Verificar con un test que un `QPushButton` con texto mide 48 px de alto con la hoja aplicada.
- [x] 2.3 Añadir los estados que faltan a `QLineEdit`, `QListWidget::item`, `QSlider`, `QTabBar::tab` y el handle del `QSplitter`, con grosor `SPLITTER_THICKNESS` y su hover en `BORDER_STRONG`. Verificar con un test que el handle del splitter tiene 8 px de alto.
- [x] 2.4 Dar `hover`, `focus` y `disabled` a `QCheckBox` y `QComboBox` sin tocar su indicador, y comprobar que el `QComboBox` de idioma del diálogo deja de verse con el estilo nativo claro. Verificar a ojo en el diálogo de temas. **Pendiente la comprobación visual**: el código y sus reglas están hechos y verificados por test, pero que el `QComboBox` y el `QCheckBox` ya no se vean claros sobre el tema oscuro solo se puede confirmar abriendo el diálogo. Nota: se acabó tocando el indicador a propósito, porque con el estilo nativo de Windows se dibuja claro y sin reglas propias el control es ilegible sobre el tema oscuro.
- [x] 2.5 Comprobar que el selector `QScrollArea > QWidget > QWidget { background: transparent }` no repinta por encima de las reglas nuevas. Verificar con un test que el orden de la plantilla mantiene las reglas de tarjeta después de la de scroll.

## 3. ClickableCard

- [x] 3.1 Crear `ui/components/clickable_card.py` con la clase base: fondo `surface`, borde `BORDER_WIDTH` `BORDER_SUBTLE`, radio `RADIUS`, `WA_StyledBackground`, cursor de mano, y los cuatro estados. Verificar con un test que los cuatro estados aparecen en la hoja que genera.
- [x] 3.2 Añadir a `ui/theme/` el constructor de hoja que recibe tokens y devuelve la cadena, para que ninguna subclase escriba QSS en un f-string. Verificar con un test que el constructor no contiene literales de color.
- [x] 3.3 Cubrir `ClickableCard` con un smoke test de pytest-qt: se construye, responde a datos de ejemplo y expone los cuatro estados. Verificar con `uv run pytest -q tests/test_theme.py`.

## 4. Migración de las cuatro tarjetas

- [x] 4.1 Migrar `NewsCard` a `ClickableCard`, con sus márgenes fuera de 12/10 y su espaciado de 4 sustituidos por `SPACE_SM` y `SPACE_XS`, y la barra de acento con `ACCENT_BAR_WIDTH`. Verificar con un test de `tests/test_news_widget.py` que el margen y el espaciado salen de la escala.
- [x] 4.2 Migrar `FeaturedCard` a `ClickableCard`, con `setMinimumHeight(180)` sustituido por un token de la escala y el `padding: 6px 10px` del chip eliminado para que lo herede de la hoja. Verificar con un test de `tests/test_news_widget.py`.
- [x] 4.3 Migrar `MatchCard` a `ClickableCard`, con el borde de watched y su hover pasando a ser argumentos del constructor en vez de un f-string, y `DOT_SIZE` sustituido por `DOT_SMALL`. Verificar con un test de `tests/test_aoe2_widget.py` que el estado watched y el hover difieren.
- [x] 4.4 Migrar `ResultItem` a `ClickableCard`, con `ADD_BUTTON_SIZE` pasado a `CONTROL_LARGE`, `BUTTON_ICON_SIZE` a `ICON_LARGE` y un alto mínimo que cubra el objetivo táctil. Verificar con un test de `tests/test_music_widget.py` que el botón de añadir mide 48 px y que la fila mide al menos 44 px de alto.

## 5. Barrido de aliases y tamaños

- [x] 5.1 Sustituir los alias de espaciado de los módulos que quedan: `WIDGET_SPACING`, `CONTENT_SPACING`, `CARD_SPACING`, `ITEM_SPACING`, `HEADER_SPACING`, `PLAYER_SPACING`, `ROW_HORIZONTAL_MARGIN`, `GRID_SPACING`, `WINDOW_MARGINS`, `HEADER_VERTICAL_MARGINS`, `HEADER_MARGINS` y `BODY_MARGINS`. Verificar con un test que recorre los `.py` de `ui/` y falla si declara una constante de espaciado.
- [x] 5.2 Sustituir los tamaños sueltos que quedan: `ROW_HEIGHT` 42 y sus márgenes en `top_players_list.py`, `RANK_WIDTH` y `RATING_WIDTH` derivadas de la métrica de la fuente como ya hace `MatchCard`, `STATUS_DOT_SIZE`, `ICON_SIZE` de `card.py`, `CONTENT_MARGINS` de `state_view.py` y los tamaños de `topics_dialog.py`. Verificar con el mismo test de 5.1.
- [x] 5.3 Dar a `Aoe2Widget` el mismo margen de `SPACE_MD` alrededor de su contenido que las otras dos tarjetas. Verificar con un test que las tres tarjetas dejan la misma distancia entre su borde y su contenido.
- [x] 5.4 Convertir los nueve números sueltos de `style.qss.tmpl` (ancho del scrollbar, su margen, su radio, su alto mínimo, el grosor y el margen del slider, y el borde de la pestaña) en tokens. Verificar con un test que la plantilla no contiene un literal en píxeles distinto de `0` que no venga de un token.

## 6. Foco, cursor y estados de color

- [x] 6.1 Fijar el recorrido con `setTabOrder` en `MainWindow` siguiendo el orden visual de izquierda a derecha. Verificar con un smoke test que `nextInFocusChain` avanza por los controles en ese orden.
- [x] 6.2 Poner cursor de mano a los controles de icono de Música, Noticias y `ResultItem`, y a las filas del top-250 de AoE2, que hoy no lo tienen. Verificar con un test que los controles interactivos exponen `PointingHandCursor`.
- [x] 6.3 Dar a las filas del top-250 de AoE2 un `hover` y un `focus` propios, y hacerlas pulsables con un solo click en vez de doble click. Verificar con un test de `tests/test_aoe2_widget.py`.

## 7. Verificación final

- [x] 7.1 Ejecutar `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` y dejar la salida real sin errores.
- [ ] 7.2 Verificar a pantalla completa en la pantalla del portátil: recorrer con el ratón las cuatro tarjetas y comprobar que el `hover` y el `pressed` se sienten iguales en las tres columnas; comprobar que `Reintentar`, `Guardar`, `Cancelar`, `Añadir` y `Eliminar` miden lo mismo que los botones de cabecera; recorrer con `Tab` y confirmar que el anillo de foco se ve y avanza en orden visual; confirmar que la fila de controles de Música y el slider de volumen no se aprietan; y confirmar que el separador de AoE2 se ve y responde al ratón.
- [x] 7.3 Verificar que `build_stylesheet` genera los mismos tamaños de control con `ui_scale` a 0.9, 1.0, 1.15 y 1.25, para que escalar los textos no descuadre la escala de 8 de los controles. La comprobación a ojo de los cuatro valores queda en la tarea 7.2.
