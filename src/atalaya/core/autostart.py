"""Arranque de Atalaya al iniciar sesión en Windows.

Se usa la clave ``Run`` del usuario (``HKCU``), que no necesita permisos de
administrador y que el propio Windows muestra en Administrador de tareas > Inicio.
El acceso al registro está detrás de un protocolo para poder probarlo en Linux.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Atalaya"


class RunRegistry(Protocol):
    """Lectura y escritura de un valor de la clave ``Run``."""

    def read(self, name: str) -> str | None:
        """Devuelve el valor o ``None`` si no existe."""
        ...

    def write(self, name: str, value: str) -> None:
        """Escribe el valor."""
        ...

    def remove(self, name: str) -> None:
        """Borra el valor si existe."""
        ...


class WindowsRunRegistry:
    """La clave ``Run`` real de ``HKEY_CURRENT_USER``."""

    def read(self, name: str) -> str | None:
        """Lee el valor del registro."""
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                value, _kind = winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            return None
        return str(value)

    def write(self, name: str, value: str) -> None:
        """Escribe el valor como cadena."""
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def remove(self, name: str) -> None:
        """Borra el valor; si no existía no hace nada."""
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            return


def is_supported() -> bool:
    """Indica si el arranque con el sistema está implementado en esta plataforma."""
    return sys.platform == "win32"


def launch_command() -> str:
    """Devuelve la orden que arranca Atalaya sin consola.

    Empaquetada, es el propio ejecutable. Desde el código fuente se usa
    ``pythonw`` del mismo entorno con ``-m atalaya``.
    """
    executable = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{executable}"'
    pythonw = executable.with_name("pythonw.exe")
    interpreter = pythonw if pythonw.exists() else executable
    return f'"{interpreter}" -m atalaya'


def is_enabled(registry: RunRegistry) -> bool:
    """Indica si Atalaya está en la clave ``Run``."""
    return registry.read(VALUE_NAME) is not None


def set_enabled(registry: RunRegistry, enabled: bool, command: str | None = None) -> None:
    """Añade o quita Atalaya de la clave ``Run``."""
    if enabled:
        registry.write(VALUE_NAME, command if command is not None else launch_command())
    else:
        registry.remove(VALUE_NAME)
