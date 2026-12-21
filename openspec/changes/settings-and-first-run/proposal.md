# Proposal

## Why

Atalaya pasa de herramienta personal a programa que cualquiera puede descargar y configurar sin
tocar archivos. Hoy no se puede: la pantalla se elige editando `prefs.json` con la app cerrada,
después de adivinar con `--list-screens` qué índice es cada monitor, y la clave de YouTube va en un
`.env` junto al código fuente, que en un `.exe` instalado no existe. Los valores por defecto son
personales ("Real Jaén" y dos perfiles de AoE2 concretos), y las tres tarjetas aparecen siempre,
le interesen o no a quien la abre.

Lo que ve un usuario nuevo es una ventana a pantalla completa en el monitor principal, que puede no
ser el que quería. La tarjeta de Música le pide "Añade ATALAYA_YOUTUBE_API_KEY a tu .env" y el
único engranaje de la ventana (el de Noticias) solo edita temas.

Este cambio es el **armazón** del plan en tres partes (A Ajustes, B Noticias, C AoE2). B y C añaden
controles a las secciones que este crea.

## What Changes

- **Ventana de Ajustes** (`ui/settings/`) con una barra lateral de secciones (*General*, *Pantalla*,
  *Música*, *Noticias* y *AoE2*) y una página por sección. Trabaja sobre una copia de las
  preferencias: *Cancelar* no cambia nada y *Guardar* aplica y persiste.
- **Un engranaje por tarjeta.** Cada cabecera lleva el botón `settings.svg` con el acento de su
  módulo, que abre Ajustes en la sección de ese módulo. El de Noticias, que hoy abre el diálogo de
  temas, pasa a abrir Ajustes > Noticias, y el editor de temas se abre desde ahí. Además,
  `Ctrl+,` abre Ajustes desde cualquier sitio.
- **Módulos activables** en *General*: Música, Noticias y AoE2. Un módulo apagado no se construye,
  así que no crea clientes, temporizadores ni WebSocket. Las columnas que quedan conservan su
  proporción (3:3:4). Al menos uno tiene que quedar encendido.
- **Pantalla.** Lista de monitores con nombre y resolución, y botón *Identificar*, que también se
  pulsa solo al entrar en la sección. Cada monitor muestra su número en grande durante 3 s, el
  mismo número que la lista. Escala de interfaz de 0,75 a 2,00 en pasos de 0,25.
- **Clave de YouTube del propio usuario**, en *Música*: campo de contraseña, botón *Comprobar*
  (una llamada `videos.list` de 1 unidad de cuota en un worker) y enlace a la guía. La clave se
  guarda en el llavero del sistema (el Administrador de credenciales en Windows) con `keyring` y
  **nunca** en `prefs.json`. Orden de resolución: entorno o `.env` (desarrollo) y después el
  llavero. También pasan a la interfaz "solo música" y el número de resultados.
- **Música sin clave**: la página de resultados muestra "Añade tu clave de YouTube para buscar" con
  un botón *Configurar clave* que abre Ajustes > Música. El reproductor y la radio siguen
  funcionando.
- **Noticias y AoE2 en Ajustes**: lo que ya existe hoy. En Noticias, activar o desactivar temas,
  el editor de temas, el refresco y la antigüedad. En AoE2, el ámbito Global o España, el top N y
  los perfiles seguidos (ids separados por comas, hasta que C traiga el buscador).
- **Aplicar sin reiniciar.** Al guardar se reconstruyen las tarjetas con las preferencias nuevas,
  la ventana cambia de monitor si hace falta y la hoja de estilo se regenera con la escala. Se
  avisa de que Música vuelve a empezar desde cero.
- **Asistente de primer arranque** (`QWizard`, tres pasos): módulos, pantalla (solo si hay más de
  una) y clave de YouTube (se puede saltar, y solo aparece con Música activa). Sale cuando
  `prefs.json` no existía. Un archivo anterior a este cambio no lo muestra
  (`ui.first_run_done`, ausente = hecho).
- **Arrancar con Windows** en *General*, desactivado por defecto, solo en Windows: valor `Atalaya`
  en `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Se lee del registro y no se guarda en
  `prefs.json`, para que no se desincronice si el usuario lo quita desde el Administrador de tareas.
- **Valores por defecto neutros** para instalaciones nuevas (Actualidad, Tecnología, Ciencia y
  Videojuegos, sin perfiles de AoE2). Los `prefs.json` existentes no cambian.
- **Dependencia nueva**: `keyring` (MIT).

### Antes / Después

**Antes**

- Elegir pantalla exige terminal y JSON, y la clave de YouTube exige un `.env`.
- Se ven siempre las tres tarjetas.
- El engranaje de Noticias solo edita temas. Música y AoE2 no tienen ningún ajuste en pantalla.

**Después**

- Al abrir Atalaya por primera vez, un asistente pregunta qué tarjetas ver, enseña el número de
  cada monitor para elegir uno y ofrece pegar y comprobar la clave de YouTube.
- Cada tarjeta tiene su engranaje, que abre sus ajustes. Si apagas AoE2, Música y Noticias se
  reparten el ancho.
- Sin clave, Música dice qué falta y lleva a donde ponerla.

## Capabilities

### New Capabilities

- `settings`: ventana de Ajustes, módulos, pantalla, clave de YouTube, primer arranque y arranque
  con Windows.

### Modified Capabilities

- `ui-design`: ninguna regla cambia. Los controles nuevos usan tokens que ya existen (`CONTROL_LARGE`
  en los engranajes, `SPACE_*`, `FONT_SIZES["display"]` en el número de pantalla) y los cuatro
  estados de la hoja global.

## Fuera de alcance

- El buscador de jugadores, otras clasificaciones y países, y el modo "solo seguidos" de AoE2 (C).
- Los temas sugeridos, la edición por país, las fuentes bloqueadas y los RSS propios (B).
- El instalador, la firma y el aviso de versiones (`windows-installer`).
- Un proxy con una clave compartida (descartado: 10.000 unidades al día para todos).
- Reordenar columnas o cambiar sus proporciones.
- El arranque con el sistema en Linux y macOS.

## Impact

**Código.** `core/secrets.py`, `core/autostart.py`, `ui/settings/` (diálogo, páginas, asistente e
identificador de pantallas), `config.py` (`ModulesPrefs`, `UiPrefs.first_run_done` y valores por
defecto), `app.py` (atajo, asistente y escala), `ui/main_window.py` (construcción por módulos,
engranajes, aplicar ajustes y mover de pantalla), `ui/widgets/music/music_widget.py` (sin clave con
botón) y `ui/widgets/news/news_widget.py` (engranaje configurable).

**Riesgos.**
- `keyring` empaquetado con PyInstaller necesita el backend de Windows como import oculto. Se anota
  para `windows-installer`.
- Mover una ventana a pantalla completa entre monitores con distinto DPI: se sale de pantalla
  completa, se mueve y se vuelve a entrar. Lo cubre la verificación manual.
- Reconstruir las tarjetas corta la música y reabre el WebSocket de AoE2: es aceptable porque solo
  pasa al guardar Ajustes, y se avisa.
