"""Almacenamiento de secretos del usuario, como la clave de YouTube.

Los secretos nunca van a ``prefs.json``: se guardan en el llavero del sistema (el
Administrador de credenciales en Windows) a través de ``keyring``. La interfaz es
un protocolo pequeño para poder sustituirla por una en memoria en los tests.
"""

from __future__ import annotations

import logging
from typing import Protocol

LOGGER = logging.getLogger(__name__)

SERVICE_NAME = "Atalaya"
YOUTUBE_KEY_NAME = "youtube_api_key"


class SecretStore(Protocol):
    """Lee, guarda y borra secretos por nombre."""

    def get(self, name: str) -> str | None:
        """Devuelve el secreto o ``None`` si no existe o no se puede leer."""
        ...

    def set(self, name: str, value: str) -> None:
        """Guarda el secreto, sustituyendo el anterior."""
        ...

    def delete(self, name: str) -> None:
        """Borra el secreto si existe."""
        ...


class KeyringSecretStore:
    """Secretos en el llavero del sistema operativo."""

    def __init__(self, service: str = SERVICE_NAME) -> None:
        self._service = service

    def get(self, name: str) -> str | None:
        """Lee el secreto; un llavero ausente o roto equivale a no tenerlo."""
        import keyring
        from keyring.errors import KeyringError

        try:
            return keyring.get_password(self._service, name)
        except KeyringError:
            LOGGER.warning("No se pudo leer %s del llavero del sistema", name, exc_info=True)
            return None

    def set(self, name: str, value: str) -> None:
        """Guarda el secreto. Los fallos se propagan para avisar en la interfaz."""
        import keyring

        keyring.set_password(self._service, name, value)

    def delete(self, name: str) -> None:
        """Borra el secreto; si no existía no hace nada."""
        import keyring
        from keyring.errors import PasswordDeleteError

        try:
            keyring.delete_password(self._service, name)
        except PasswordDeleteError:
            return


class MemorySecretStore:
    """Secretos en memoria, para tests y para sesiones sin llavero."""

    def __init__(self, initial: dict[str, str] | None = None) -> None:
        self._values = dict(initial or {})

    def get(self, name: str) -> str | None:
        """Devuelve el secreto guardado en memoria."""
        return self._values.get(name)

    def set(self, name: str, value: str) -> None:
        """Guarda el secreto en memoria."""
        self._values[name] = value

    def delete(self, name: str) -> None:
        """Borra el secreto de memoria."""
        self._values.pop(name, None)


def resolve_youtube_key(env_value: str | None, store: SecretStore | None) -> str | None:
    """Devuelve la clave de YouTube que manda.

    La variable de entorno o el ``.env`` ganan porque son la vía de desarrollo y
    permiten probar otra clave sin tocar la guardada. Si no hay ninguna, se usa la
    del llavero. Las cadenas vacías o de solo espacios cuentan como ausentes.
    """
    for candidate in (env_value, store.get(YOUTUBE_KEY_NAME) if store is not None else None):
        if candidate is not None and candidate.strip():
            return candidate.strip()
    return None
