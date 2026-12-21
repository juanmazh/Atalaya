# Design

## Decisions

### D1. Copia de trabajo y reconstrucción completa al guardar
El diálogo edita `prefs.model_copy(deep=True)`. Al guardar, se copian sus secciones sobre el `Prefs`
vivo, que es el mismo objeto que tienen los widgets, se persiste y `MainWindow.rebuild()` cierra
(`close()`, que dispara el `closeEvent` de AoE2 y para su socket) y reconstruye las tarjetas.
Alternativa descartada: aplicar cada ajuste en caliente en su widget. Cada widget necesitaría una
API de reconfiguración (cambiar de cliente de YouTube, de temporizador o de suscripción) y el
número de combinaciones crecería con B y C. Reconstruir es una sola ruta y ya está probada por el
constructor.

### D2. La clave no vive en `Prefs`
`Settings.youtube_api_key` sigue leyendo el entorno. `resolve_youtube_key(env, store)` decide, y
`MainWindow` la recalcula en cada `rebuild()`. El `SecretStore` es un protocolo con
`KeyringSecretStore` y `MemorySecretStore`: los tests nunca tocan el llavero real.

### D3. El arranque con Windows se lee del registro
No hay campo en `Prefs`: la página lee `is_enabled(registry)` al abrirse y escribe al guardar.
Así no se desincroniza si el usuario lo desactiva en el Administrador de tareas.

### D4. `first_run_done` ausente = hecho
El valor por defecto del modelo es `True`, y `load_prefs` lo pone a `False` solo cuando crea el
archivo. Un `prefs.json` antiguo no trae la clave, así que no muestra el asistente a quien ya tenía
la app configurada.

### D5. Engranaje en cada tarjeta, no en una barra
La TopBar se quitó para ganar altura útil (fase 6) y no vuelve. El engranaje de cada cabecera abre
Ajustes en su sección. `NewsWidget` recibe `open_settings` opcional y, sin él, mantiene el
comportamiento de hoy (los tests existentes lo cubren).

### D6. Páginas reutilizables entre el diálogo y el asistente
Cada página es un `QWidget` con `load(prefs)` y `apply(prefs)`. El asistente envuelve tres de
ellas en `QWizardPage`, así que no hay dos formularios que mantener.
