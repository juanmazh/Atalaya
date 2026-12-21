"""Prueba manual del reproductor de YouTube dentro de QtWebEngine."""

import argparse
import json
import sys

from PySide6 import QtWebEngineWidgets
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineSettings,
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

BASE_URL = "https://pydesktop.local/"
DEFAULT_VIDEO_ID = "jfKfPfyJRdk"
MIX_INDEX = 1
VIEW_WIDTH = 960
VIEW_HEIGHT = 540
REFERER_DOMAINS = ("youtube.com", "youtube-nocookie.com", "googlevideo.com")
HTML_TEMPLATE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>PyDesktop YouTube spike</title>
<script src="https://www.youtube.com/iframe_api"></script>
</head>
<body>
<div id="player"></div>
<script>
var mixPlaylist = __MIX_JSON__;

function reportPlaylist(event) {
  console.log('getPlaylistIndex', event.target.getPlaylistIndex());
  console.log('getPlaylist', JSON.stringify(event.target.getPlaylist()));
}

function onYouTubeIframeAPIReady() {
  var options = {
    host: 'https://www.youtube-nocookie.com',
    width: 853,
    height: 480,
    playerVars: {
      autoplay: 1,
      controls: 1,
      rel: 0,
      playsinline: 1,
      origin: 'https://pydesktop.local'
    },
    events: {
      onReady: function (event) {
        console.log('onReady', event.target.getPlayerState());
        if (mixPlaylist === null) {
          event.target.playVideo();
        } else {
          event.target.loadPlaylist(mixPlaylist);
        }
      },
      onStateChange: function (event) {
        console.log('onStateChange', event.data);
        if (mixPlaylist !== null && (event.data === 1 || event.data === 3)) {
          reportPlaylist(event);
        }
      },
      onError: function (event) {
        console.log('onError', event.data);
      }
    }
  };
  if (mixPlaylist === null) {
    options.videoId = __VIDEO_ID_JSON__;
  }
  new YT.Player('player', options);
}
</script>
</body>
</html>
"""


class _LoggingPage(QWebEnginePage):
    """Muestra en consola los mensajes JavaScript de la página."""

    def javaScriptConsoleMessage(
        self,
        level: QWebEnginePage.JavaScriptConsoleMessageLevel,
        message: str,
        line_number: int,
        source_id: str,
    ) -> None:
        _on_console_message(level, message, line_number, source_id)


class _RefererInterceptor(QWebEngineUrlRequestInterceptor):
    """Añade el Referer pactado a las peticiones de YouTube."""

    def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:
        host = info.requestUrl().host()
        if any(host == domain or host.endswith(f".{domain}") for domain in REFERER_DOMAINS):
            info.setHttpHeader(b"Referer", BASE_URL.encode("ascii"))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Analiza la variante, el vídeo y el modo del spike."""
    parser = argparse.ArgumentParser(description="Spike del reproductor de YouTube")
    parser.add_argument("--variant", choices=("a", "b"), default="a")
    parser.add_argument("--video", default=DEFAULT_VIDEO_ID)
    parser.add_argument(
        "--mix",
        action="store_true",
        help="Carga el Mix automático del vídeo en lugar del vídeo suelto",
    )
    return parser.parse_args(argv)


def _build_html(video_id: str, mix: bool = False) -> str:
    playlist = (
        {"list": f"RD{video_id}", "listType": "playlist", "index": MIX_INDEX} if mix else None
    )
    return HTML_TEMPLATE.replace(
        "__VIDEO_ID_JSON__", json.dumps(None if mix else video_id)
    ).replace("__MIX_JSON__", json.dumps(playlist))


def _on_console_message(
    level: QWebEnginePage.JavaScriptConsoleMessageLevel,
    message: str,
    line_number: int,
    source_id: str,
) -> None:
    level_name = getattr(level, "name", str(level))
    print(f"[YouTube/{level_name}] {message} ({source_id}:{line_number})")


def main(argv: list[str] | None = None) -> int:
    """Abre el spike de YouTube y espera a que el usuario lo cierre."""
    arguments = parse_args(argv)
    QApplication.setAttribute(
        Qt.ApplicationAttribute.AA_ShareOpenGLContexts,
        hasattr(QtWebEngineWidgets, "QWebEngineView"),
    )
    application = QApplication([sys.argv[0]])
    view = QWebEngineView()
    page = _LoggingPage()
    view.setPage(page)
    view.resize(VIEW_WIDTH, VIEW_HEIGHT)
    mode = "MIX" if arguments.mix else arguments.variant.upper()
    view.setWindowTitle(f"PyDesktop YouTube spike {mode}")
    view.settings().setAttribute(
        QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,
        False,
    )

    interceptor = None
    if arguments.variant == "b":
        interceptor = _RefererInterceptor()
        page.profile().setUrlRequestInterceptor(interceptor)

    if arguments.mix:
        print(f"Mix automático de {arguments.video} desde el índice {MIX_INDEX}")
    view.setHtml(_build_html(arguments.video, arguments.mix), QUrl(BASE_URL))
    view.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
