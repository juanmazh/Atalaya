"""Descarga y caché de imágenes para la interfaz."""

import logging
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QPixmap

from .workers import run_in_thread

LOGGER = logging.getLogger(__name__)
CACHE_SIZE = 200


@dataclass(frozen=True, slots=True)
class _ImagePayload:
    url: str
    data: bytes
    callback: Callable[[QPixmap], None]


class ImageLoader(QObject):
    """Descarga imágenes en segundo plano y mantiene una caché LRU."""

    def __init__(self, http: httpx.Client) -> None:
        super().__init__()
        self._http = http
        self._cache: OrderedDict[str, QPixmap] = OrderedDict()

    def load(self, url: str, callback: Callable[[QPixmap], None]) -> None:
        """Entrega una imagen desde la caché o la descarga en segundo plano."""
        cached = self._cache.get(url)
        if cached is not None:
            self._cache.move_to_end(url)
            callback(cached)
            return

        run_in_thread(
            self._download,
            url,
            callback,
            on_success=self._on_download_success,
            on_error=self._on_download_error,
        )

    def _download(
        self,
        url: str,
        callback: Callable[[QPixmap], None],
    ) -> _ImagePayload:
        response = self._http.get(url)
        response.raise_for_status()
        return _ImagePayload(url=url, data=response.content, callback=callback)

    @Slot(object)
    def _on_download_success(self, payload: object) -> None:
        if not isinstance(payload, _ImagePayload):
            LOGGER.error("La descarga de imagen devolvió un resultado inesperado")
            return

        pixmap = QPixmap()
        if not pixmap.loadFromData(payload.data):
            LOGGER.warning("No se pudo decodificar la imagen: %s", payload.url)
            return

        self._remember(payload.url, pixmap)
        payload.callback(pixmap)

    @Slot(str)
    def _on_download_error(self, message: str) -> None:
        LOGGER.error("No se pudo descargar una imagen: %s", message)

    def _remember(self, url: str, pixmap: QPixmap) -> None:
        if url not in self._cache and len(self._cache) >= CACHE_SIZE:
            self._cache.popitem(last=False)
        self._cache[url] = pixmap
        self._cache.move_to_end(url)
