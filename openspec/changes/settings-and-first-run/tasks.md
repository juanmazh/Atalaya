# Tasks

## 1. Base

- [x] 1.1 `keyring`, `core/secrets.py` (protocolo, llavero y memoria) y `resolve_youtube_key` con tests.
- [x] 1.2 `core/autostart.py` con un registro falso en los tests.
- [x] 1.3 `ModulesPrefs`, `UiPrefs.first_run_done` (ausente = hecho) y valores por defecto neutros, con tests.

## 2. Ventana de Ajustes

- [ ] 2.1 Páginas General, Pantalla, Música, Noticias y AoE2 con `load` y `apply`, y el diálogo con
  barra lateral, Guardar y Cancelar.
- [ ] 2.2 Identificador de pantallas de 3 s.
- [ ] 2.3 Comprobar la clave en un worker y guardarla en el llavero.

## 3. Ventana principal

- [ ] 3.1 Construcción por módulos con proporciones relativas y `rebuild()`.
- [ ] 3.2 Engranaje en cada tarjeta y `Ctrl+,`, y engranaje de Noticias configurable.
- [ ] 3.3 Aplicar ajustes: reconstruir, mover de pantalla y regenerar la hoja con la escala.
- [ ] 3.4 Música sin clave con el botón Configurar clave.

## 4. Primer arranque

- [ ] 4.1 Asistente con las páginas reutilizadas y lanzado desde `app.main`.

## 5. Documentación y verificación

- [ ] 5.1 README: clave de YouTube desde Ajustes, y `.env` solo en Desarrollo.
- [ ] 5.2 `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`.
- [ ] 5.3 Verificación manual a pantalla completa en la pantalla del portátil: asistente con tres
  monitores y sus números, cambio de pantalla en caliente, apagar y encender módulos, clave
  inválida y válida y búsqueda, arranque con Windows comprobando el registro, y recorrido con Tab
  del diálogo.
