# Atalaya

[![CI](https://github.com/juanmazh/atalaya/actions/workflows/ci.yml/badge.svg)](https://github.com/juanmazh/atalaya/actions/workflows/ci.yml)

Dashboard de escritorio en Python para la pantalla que sobra cuando trabajas con dos monitores.
Pensado para leerse a un metro de distancia, así que usa tipografías grandes, mucho contraste y
poca densidad. Tres tarjetas en pantalla completa:

- **Música**: búsqueda en YouTube y reproductor embebido con cola.
- **Noticias**: agregador por temas (Google News RSS) con refresco automático y tarjeta destacada.
- **AoE2 en directo**: partidas en curso de los jugadores del top 250 de RM 1v1 (aoe2companion),
  con la clasificación vigilada y las cuentas que quieras seguir fijadas arriba.

![Atalaya en una pantalla de 1920×1080](docs/img/atalaya.png)

_Captura con datos de ejemplo ficticios._

## Descargar

**[Descargar Atalaya para Windows](https://github.com/juanmazh/atalaya/releases/latest/download/Atalaya-Setup.exe)** ([todas las versiones](https://github.com/juanmazh/atalaya/releases)) (Windows 10
u 11, 64 bits). Descarga `Atalaya-Setup-x.y.z.exe` y sigue el asistente; no pide permisos de
administrador. El instalador aún no está firmado, así que SmartScreen puede avisar: pulsa *Más
información → Ejecutar de todas formas*. Junto a cada versión hay un `.sha256` para comprobar el
archivo.

Más información en [juanmazh.dev/atalaya](https://juanmazh.dev/atalaya).

## Desde el código

Si prefieres ejecutarlo desde el código fuente (o en Linux):

### Requisitos

- Windows 10 u 11 (también funciona en Linux, pero no es el objetivo).
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/), que se encarga también de
  Python 3.12: no hace falta instalar Python a mano.

### Instalación

```bash
uv sync
```

La primera vez que arranca, un asistente te pregunta qué tarjetas quieres ver, en qué pantalla se
abre y, si quieres buscar música, tu clave de YouTube. Todo se puede cambiar después en **Ajustes**.

## Clave de YouTube

Solo la búsqueda de canciones necesita una clave. El reproductor, la radio, Noticias y AoE2 funcionan
sin ella. Cada persona usa la suya, que es gratuita:

1. Entra en [Google Cloud Console](https://console.cloud.google.com/) y crea un proyecto.
2. Habilita la API **YouTube Data API v3**.
3. Ve a **Credenciales → Crear credenciales → Clave de API**.
4. **Restringe la clave** a esa única API.
5. En Atalaya, abre **Ajustes → Música** (el engranaje de la tarjeta o `Ctrl+,`), pégala, pulsa
   **Comprobar** y después **Guardar**.

La clave se guarda en el **Administrador de credenciales de Windows**, nunca en un archivo. La cuota
gratuita da para unas 100 búsquedas al día, y las consultas repetidas se sirven de caché.

Para desarrollar también puedes ponerla en un `.env` (copia `.env.example`). Si existe, manda sobre la
guardada en Ajustes:

```dotenv
ATALAYA_YOUTUBE_API_KEY=tu_clave_aquí
```

## Ajustes

Cada tarjeta tiene un engranaje que abre sus ajustes, y `Ctrl+,` abre la ventana desde cualquier
sitio. Al guardar, las tarjetas se recargan sin reiniciar la app.

- **General**: qué tarjetas ver (Música, Noticias y AoE2) y arrancar con Windows.
- **Pantalla**: en qué monitor se abre (con **Identificar**, cada pantalla muestra su número) y el
  tamaño de la interfaz.
- **Música**: la clave de YouTube, buscar solo música y cuántos resultados traer.
- **Noticias**: los temas que se ven, el editor de temas y cada cuánto se actualiza.
- **AoE2**: clasificación mundial o de España, cuántos jugadores del top y los perfiles que sigues.

## Arranque

```bash
uv run python -m atalaya            # a pantalla completa en la pantalla configurada
uv run python -m atalaya --windowed  # en una ventana, para desarrollar
uv run python -m atalaya --first-run # repite el asistente de primer arranque
```

`run.bat` hace lo mismo con `pythonw`, sin ventana de consola:

```bat
run.bat
run.bat --windowed
run.bat --screen 1
```

## Elegir pantalla desde la terminal

La pantalla se elige en **Ajustes → Pantalla**. Para desarrollar también puedes listar los índices y
forzar uno al arrancar:

```bash
uv run python -m atalaya --list-screens
uv run python -m atalaya --screen 1
```

La prioridad es `--screen N`, después la de Ajustes y, si no hay ninguna, la pantalla principal.

## prefs.json

Las preferencias viven en la carpeta de configuración del usuario y se crean solas con los valores
por defecto la primera vez que arranca la app:

```
%LOCALAPPDATA%\Atalaya\prefs.json
```

Todo lo que cambias en Ajustes acaba ahí, salvo la clave de YouTube y el arranque con Windows. Se
guardan los módulos visibles (`modules`), la pantalla y la escala de la interfaz, el volumen, la radio automática del widget de
Música (`music.autoplay_radio`, marcada por defecto: al acabar la cola sigue con canciones parecidas),
los temas de noticias con su color y sus intervalos de refresco, y los `watch_profile_ids` de AoE2
(las cuentas que salen fijadas arriba). El archivo se escribe de forma atómica, así que se puede
editar a mano con la app cerrada.

Si vienes de cuando el proyecto se llamaba PyDesktop, la primera vez que arranca copia tu
`%LOCALAPPDATA%\PyDesktop\prefs.json` a la carpeta nueva, y en `.env` la variable pasa a llamarse
`ATALAYA_YOUTUBE_API_KEY`.

El registro está en `%LOCALAPPDATA%\Atalaya\Logs\atalaya.log` (1 MB × 3 rotaciones).

## Arrancar con Windows

Actívalo en **Ajustes → General → Arrancar con Windows**. Atalaya se añade a los programas de inicio
de tu usuario y aparece en **Administrador de tareas → Inicio**, desde donde también puedes quitarlo.

## Atajos

| Atajo | Acción |
|---|---|
| `Ctrl+,` | Abre los Ajustes |
| `F11` | Alterna pantalla completa y ventana normal |
| `Ctrl+Q` | Cierra la aplicación |

## Desarrollo

```bash
uv run pytest -q                  # tests
uv run ruff check .               # lint
uv run ruff format --check .      # formato
```

### Generar el instalador

El instalador se construye solo en GitHub Actions al subir una etiqueta `v*`
(`.github/workflows/release.yml`), con una prueba de arranque del `.exe` y otra de instalación
silenciosa antes de publicarlo en Releases. En local, en Windows:

```powershell
uv sync --group build
uv run pyinstaller packaging/atalaya.spec --noconfirm   # dist\Atalaya\Atalaya.exe
iscc /DAppVersion=0.1.0 packaging\atalaya.iss           # dist\Atalaya-Setup-0.1.0.exe (Inno Setup 6)
```

Para publicar una versión: sube `version` en `pyproject.toml`, haz merge y etiqueta
(`git tag v0.2.0 && git push origin v0.2.0`), o lanza el workflow *Release* a mano en Actions con «Publicar» marcado. El icono sale de `src/atalaya/assets/atalaya.svg`;
si lo cambias, regenera el `.ico` y las imágenes del instalador con
`uv run python scripts/build_icon.py`.

## Créditos y limitaciones

- **aoe2companion**: clasificación de RM 1v1 y WebSocket de partidas en curso.
- **Google News RSS**: agregación de noticias. No trae imágenes y sus enlaces son redirecciones de Google,
  así que la noticia se abre en el navegador al hacer clic.
- **YouTube**: YouTube Data API v3 para buscar y la IFrame Player API para reproducir. Algunos vídeos
  no permiten incrustación (errores 101 y 150) y se saltan solos.
- **Iconos**: [Tabler Icons](https://tabler.io/icons), licencia MIT
  (`src/atalaya/ui/theme/icons/LICENSE-tabler.txt`, © 2020-2026 Paweł Kuna).

## Licencia

[MIT](LICENSE). El instalador incluye Qt y PySide6 (LGPL v3) enlazados dinámicamente y sin
modificar; los avisos de todas las dependencias están en
[`packaging/THIRD-PARTY-NOTICES.txt`](packaging/THIRD-PARTY-NOTICES.txt).
