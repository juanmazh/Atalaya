# Atalaya

[![CI](https://github.com/juanmazh/atalaya/actions/workflows/ci.yml/badge.svg)](https://github.com/juanmazh/atalaya/actions/workflows/ci.yml)

Dashboard de escritorio en Python para la pantalla que sobra cuando trabajas con dos monitores.
Pensado para leerse a un metro de distancia, así que usa tipografías grandes, mucho contraste y
poca densidad. Tres tarjetas en pantalla completa:

- **Música**: búsqueda en YouTube y reproductor embebido con cola.
- **Noticias**: agregador por temas (Google News RSS) con refresco automático y tarjeta destacada.
- **AoE2 en directo**: partidas en curso de los jugadores del top 250 de RM 1v1 (aoe2companion),
  con la clasificación vigilada y las cuentas que quieras seguir fijadas arriba.

<!-- Captura: aquí va la imagen de la ventana, 1920x1080, PNG -->

> _Captura pendiente._

## Requisitos

- Windows 10 u 11 (también funciona en Linux, pero no es el objetivo).
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/), que se encarga también de
  Python 3.12: no hace falta instalar Python a mano.

## Instalación

```bash
uv sync
```

Opcionalmente, copia `.env.example` a `.env` para la búsqueda en YouTube:

```bash
copy .env.example .env
```

## API key de YouTube

Solo la búsqueda de vídeos necesita credenciales; Noticias y AoE2 funcionan sin key.

1. Entra en [Google Cloud Console](https://console.cloud.google.com/) y crea un proyecto.
2. Habilita la API **YouTube Data API v3**.
3. Ve a **Credenciales → Crear credenciales → Clave de API**.
4. **Restringe la clave** a esa única API (y, si quieres, a tu IP).
5. Pégala en `.env`:

   ```dotenv
   ATALAYA_YOUTUBE_API_KEY=tu_clave_aquí
   ```

La cuota gratuita da unas 100 búsquedas al día; las consultas repetidas se sirven de caché.

## Arranque

```bash
uv run python -m atalaya            # a pantalla completa en la pantalla configurada
uv run python -m atalaya --windowed  # en una ventana, para desarrollar
```

`run.bat` hace lo mismo con `pythonw`, sin ventana de consola:

```bat
run.bat
run.bat --windowed
run.bat --screen 1
```

## Elegir pantalla

Primero mira los índices disponibles:

```bash
uv run python -m atalaya --list-screens
```

```
0: \\.\DISPLAY1 (1920×1080)
1: \\.\DISPLAY2 (2560×1440)
```

Los índices empiezan en 0 y no tienen por qué coincidir con los números de monitor de Windows.
Para fijar una pantalla de forma permanente, ponla en `prefs.json`:

```json
{ "ui": { "screen_index": 1, "ui_scale": 1.0 } }
```

La prioridad es: `--screen N`, luego `ui.screen_index` y, si no, la pantalla principal.
`ui_scale` multiplica todos los tamaños de letra del tema (por ejemplo `1.25` para verlo todo más grande).

## prefs.json

Las preferencias viven en la carpeta de configuración del usuario y se crean solas con los valores
por defecto la primera vez que arranca la app:

```
%LOCALAPPDATA%\Atalaya\prefs.json
```

Ahí se guardan la pantalla y la escala de la interfaz, el volumen, la radio automática del widget de
Música (`music.autoplay_radio`, marcada por defecto: al acabar la cola sigue con canciones parecidas),
los temas de noticias con su color y sus intervalos de refresco, y los `watch_profile_ids` de AoE2
(las cuentas que salen fijadas arriba). El archivo se escribe de forma atómica, así que se puede
editar a mano con la app cerrada.

Si vienes de cuando el proyecto se llamaba PyDesktop, la primera vez que arranca copia tu
`%LOCALAPPDATA%\PyDesktop\prefs.json` a la carpeta nueva, y en `.env` la variable pasa a llamarse
`ATALAYA_YOUTUBE_API_KEY`.

El registro está en `%LOCALAPPDATA%\Atalaya\Logs\atalaya.log` (1 MB × 3 rotaciones).

## Arrancar con Windows

1. Pulsa `Win + R`, escribe `shell:startup` y dale a Enter.
2. Crea un acceso directo a `run.bat` dentro de esa carpeta.

Como `run.bat` usa `pythonw`, la app arranca sin consola. Si algo falla, mira el log.

## Atajos

| Atajo | Acción |
|---|---|
| `F11` | Alterna pantalla completa y ventana normal |
| `Ctrl+Q` | Cierra la aplicación |

## Desarrollo

```bash
uv run pytest -q                  # tests
uv run ruff check .               # lint
uv run ruff format --check .      # formato
```

## Créditos y limitaciones

- **aoe2companion**: clasificación de RM 1v1 y WebSocket de partidas en curso.
- **Google News RSS**: agregación de noticias. No trae imágenes y sus enlaces son redirecciones de Google,
  así que la noticia se abre en el navegador al hacer clic.
- **YouTube**: YouTube Data API v3 para buscar y la IFrame Player API para reproducir. Algunos vídeos
  no permiten incrustación (errores 101 y 150) y se saltan solos.
- **Iconos**: [Tabler Icons](https://tabler.io/icons), licencia MIT
  (`src/atalaya/ui/theme/icons/LICENSE-tabler.txt`, © 2020-2026 Paweł Kuna).

## Licencia

[MIT](LICENSE).
