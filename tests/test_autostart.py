"""Pruebas del arranque con Windows sobre un registro falso."""

from atalaya.core import autostart


class FakeRegistry:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def read(self, name: str) -> str | None:
        return self.values.get(name)

    def write(self, name: str, value: str) -> None:
        self.values[name] = value

    def remove(self, name: str) -> None:
        self.values.pop(name, None)


def test_enable_writes_the_run_value() -> None:
    """Activarlo escribe la orden con el nombre de la app."""
    registry = FakeRegistry()

    autostart.set_enabled(registry, True, command='"C:\\\\Atalaya\\\\atalaya.exe"')

    assert registry.values == {"Atalaya": '"C:\\\\Atalaya\\\\atalaya.exe"'}
    assert autostart.is_enabled(registry)


def test_disable_removes_it_and_is_idempotent() -> None:
    """Desactivarlo borra el valor aunque no existiera."""
    registry = FakeRegistry()
    autostart.set_enabled(registry, True, command="x")

    autostart.set_enabled(registry, False)
    autostart.set_enabled(registry, False)

    assert not autostart.is_enabled(registry)


def test_launch_command_from_source_runs_the_module() -> None:
    """Desde el código fuente la orden lanza el módulo."""
    assert autostart.launch_command().endswith("-m atalaya")
