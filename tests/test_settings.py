"""Pruebas de la ventana de Ajustes, sus páginas y el asistente de primer arranque."""

import json

import httpx
import pytest
from PySide6.QtGui import QGuiApplication, QScreen
from pytestqt.qtbot import QtBot

from atalaya.config import Prefs, Settings
from atalaya.core.secrets import YOUTUBE_KEY_NAME, MemorySecretStore
from atalaya.ui.components.card import Card
from atalaya.ui.main_window import MainWindow
from atalaya.ui.settings.first_run import FirstRunWizard
from atalaya.ui.settings.pages import (
    KEY_INVALID,
    KEY_VALID,
    KEY_VALID_NO_QUOTA,
    Aoe2Page,
    GeneralPage,
    MusicPage,
    ScreenPage,
    check_youtube_key,
    parse_profile_ids,
)
from atalaya.ui.settings.screens import describe_screen
from atalaya.ui.settings.settings_dialog import SettingsDialog, copy_prefs_into
from atalaya.ui.widgets.music.music_widget import MusicWidget


def _ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"items": []}, request=request)


def _one_screen() -> list[QScreen]:
    return list(QGuiApplication.screens())[:1]


def _two_screens() -> list[QScreen]:
    screen = QGuiApplication.screens()[0]
    return [screen, screen]


@pytest.fixture
def http() -> httpx.Client:
    with httpx.Client(transport=httpx.MockTransport(_ok)) as client:
        yield client


def _dialog(qtbot: QtBot, prefs: Prefs, http: httpx.Client, **kwargs: object) -> SettingsDialog:
    options: dict[str, object] = {
        "http": http,
        "secret_store": MemorySecretStore(),
        "env_key": None,
        "screens": _one_screen,
    }
    options.update(kwargs)
    dialog = SettingsDialog(prefs, **options)  # type: ignore[arg-type]
    qtbot.addWidget(dialog)
    return dialog


def test_cancel_leaves_prefs_untouched(qtbot: QtBot, http: httpx.Client) -> None:
    """La ventana edita una copia: cancelar no cambia nada."""
    prefs = Prefs()
    dialog = _dialog(qtbot, prefs, http)
    general = dialog.page("general")
    assert isinstance(general, GeneralPage)

    general.module_check("aoe2").setChecked(False)
    dialog.reject()

    assert prefs.modules.aoe2 is True


def test_save_writes_the_edited_copy(qtbot: QtBot, http: httpx.Client) -> None:
    """Guardar deja los cambios en la copia de trabajo."""
    dialog = _dialog(qtbot, Prefs(), http)
    general = dialog.page("general")
    assert isinstance(general, GeneralPage)
    general.module_check("news").setChecked(False)

    dialog.save()

    assert dialog.result() == SettingsDialog.DialogCode.Accepted
    assert dialog.edited_prefs.modules.enabled() == ("music", "aoe2")


def test_last_module_cannot_be_switched_off(qtbot: QtBot, http: httpx.Client) -> None:
    """Con un solo módulo encendido su interruptor se bloquea."""
    dialog = _dialog(qtbot, Prefs(), http)
    general = dialog.page("general")
    assert isinstance(general, GeneralPage)
    general.module_check("news").setChecked(False)
    general.module_check("aoe2").setChecked(False)

    assert not general.module_check("music").isEnabled()
    assert general.module_check("news").isEnabled()


def test_section_argument_opens_that_page(qtbot: QtBot, http: httpx.Client) -> None:
    """Se puede abrir directamente en la sección de un módulo."""
    dialog = _dialog(qtbot, Prefs(), http, section="aoe2")

    assert dialog.current_section() == "aoe2"


def test_key_goes_to_the_store_and_never_to_prefs(qtbot: QtBot, http: httpx.Client) -> None:
    """La clave se guarda en el llavero y no aparece en el JSON."""
    store = MemorySecretStore()
    dialog = _dialog(qtbot, Prefs(), http, secret_store=store)
    music = dialog.page("music")
    assert isinstance(music, MusicPage)
    music.key_input.setText("  mi-clave  ")

    dialog.save()

    assert store.get(YOUTUBE_KEY_NAME) == "mi-clave"
    assert "mi-clave" not in dialog.edited_prefs.model_dump_json()


def test_clearing_the_key_deletes_it(qtbot: QtBot, http: httpx.Client) -> None:
    """Vaciar el campo borra la clave guardada."""
    store = MemorySecretStore({YOUTUBE_KEY_NAME: "vieja"})
    dialog = _dialog(qtbot, Prefs(), http, secret_store=store)
    music = dialog.page("music")
    assert isinstance(music, MusicPage)
    assert music.key_input.text() == "vieja"
    music.key_input.clear()

    dialog.save()

    assert store.get(YOUTUBE_KEY_NAME) is None


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, json={"items": []}), KEY_VALID),
        (httpx.Response(400, json={"error": {"code": 400}}), KEY_INVALID),
        (
            httpx.Response(
                403, json={"error": {"errors": [{"reason": "quotaExceeded"}], "code": 403}}
            ),
            KEY_VALID_NO_QUOTA,
        ),
    ],
)
def test_check_youtube_key(response: httpx.Response, expected: str) -> None:
    """La comprobación distingue clave válida, inválida y sin cuota."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return response

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert check_youtube_key(client, "abc") == expected
    assert len(requests) == 1
    assert requests[0].url.params["key"] == "abc"


def test_check_button_runs_off_the_ui_thread(qtbot: QtBot, http: httpx.Client) -> None:
    """El botón Comprobar acaba escribiendo el resultado en la línea de estado."""
    page = MusicPage(MemorySecretStore(), http, None)
    qtbot.addWidget(page)
    page.key_input.setText("abc")

    page.check_key()

    qtbot.waitUntil(lambda: page.key_status.text() == KEY_VALID)


def test_screen_page_lists_screens_and_applies_choice(qtbot: QtBot) -> None:
    """La fila 0 es la pantalla principal y las demás llevan su índice."""
    page = ScreenPage(_two_screens, identify_on_show=False)
    qtbot.addWidget(page)
    prefs = Prefs()
    page.load(prefs)

    assert page.screen_list.count() == 3
    assert page.screen_list.item(2).text() == describe_screen(1, _two_screens()[1])
    page.screen_list.setCurrentRow(2)
    page.scale_combo.setCurrentIndex(page.scale_combo.findData(1.25))
    page.apply(prefs)

    assert prefs.ui.screen_index == 1
    assert prefs.ui.ui_scale == 1.25


def test_aoe2_page_parses_profiles_and_rejects_text(qtbot: QtBot) -> None:
    """Los perfiles se leen como números separados por comas."""
    page = Aoe2Page()
    qtbot.addWidget(page)
    prefs = Prefs()
    page.load(prefs)
    page.profiles_input.setText("12, 7; 12")
    assert page.validation_error() is None
    page.apply(prefs)
    assert prefs.aoe2.watch_profile_ids == [12, 7]

    page.profiles_input.setText("12, pepe")
    assert page.validation_error() is not None
    assert parse_profile_ids("") == []


def test_copy_prefs_into_keeps_the_same_object() -> None:
    """La copia muta el objeto vivo en lugar de sustituirlo."""
    target = Prefs()
    source = Prefs()
    source.modules.aoe2 = False
    alias = target

    copy_prefs_into(target, source)

    assert alias.modules.aoe2 is False
    source.modules.aoe2 = True
    assert alias.modules.aoe2 is False


def _window(qtbot: QtBot, http: httpx.Client, prefs: Prefs, **kwargs: object) -> MainWindow:
    window = MainWindow(prefs, Settings(_env_file=None), http, lambda: None, **kwargs)  # type: ignore[arg-type]
    qtbot.addWidget(window)
    return window


def test_disabled_modules_are_not_built(qtbot: QtBot, http: httpx.Client) -> None:
    """Un módulo apagado no tiene tarjeta y las demás conservan su proporción."""
    prefs = Prefs()
    prefs.modules.aoe2 = False
    window = _window(qtbot, http, prefs)

    assert window.modules == ("music", "news")
    assert len(window.findChildren(Card)) == 2
    grid = window.centralWidget().layout().itemAt(0).layout()
    assert (grid.columnStretch(0), grid.columnStretch(1)) == (3, 3)


def test_apply_settings_rebuilds_and_persists(qtbot: QtBot, http: httpx.Client) -> None:
    """Guardar Ajustes persiste y rehace las tarjetas con los módulos nuevos."""
    persisted: list[str] = []
    prefs = Prefs()
    window = MainWindow(
        prefs, Settings(_env_file=None), http, lambda: persisted.append(prefs.model_dump_json())
    )
    qtbot.addWidget(window)
    edited = prefs.model_copy(deep=True)
    edited.modules.music = False

    window.apply_settings(edited)

    assert window.modules == ("news", "aoe2")
    assert json.loads(persisted[-1])["modules"]["music"] is False


def test_stored_key_reaches_music(qtbot: QtBot, http: httpx.Client) -> None:
    """La clave del llavero llega a la búsqueda sin variable de entorno."""
    window = _window(
        qtbot, http, Prefs(), secret_store=MemorySecretStore({YOUTUBE_KEY_NAME: "llavero"})
    )

    assert window.youtube_api_key == "llavero"


def test_gear_buttons_open_their_section(
    qtbot: QtBot, http: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cada engranaje abre Ajustes en la sección de su tarjeta."""
    opened: list[str] = []
    monkeypatch.setattr(
        MainWindow, "open_settings", lambda self, section="general", *_: opened.append(section)
    )
    window = _window(qtbot, http, Prefs())
    for module in ("music", "aoe2"):
        button = window.findChild(object, f"SettingsButton_{module}")
        button.click()

    assert opened == ["music", "aoe2"]


def test_music_without_key_offers_the_settings(
    qtbot: QtBot, http: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sin clave, Música muestra un botón que abre Ajustes en su sección."""
    opened: list[str] = []
    monkeypatch.setattr(
        MainWindow, "open_settings", lambda self, section="general", *_: opened.append(section)
    )
    window = _window(qtbot, http, Prefs(), secret_store=MemorySecretStore())
    music = window.findChild(MusicWidget)
    assert music is not None
    with qtbot.waitSignal(music.settings_requested, timeout=1000):
        music._missing_key_view._retry_button.click()
    assert opened == ["music"]


def test_wizard_skips_screen_with_one_monitor_and_key_without_music(
    qtbot: QtBot, http: httpx.Client
) -> None:
    """Con una pantalla no pregunta cuál, y sin Música no pide la clave."""
    wizard = FirstRunWizard(
        Prefs(), http=http, secret_store=MemorySecretStore(), env_key=None, screens=_one_screen
    )
    qtbot.addWidget(wizard)
    assert len(wizard.pageIds()) == 2

    wizard._general.module_check("music").setChecked(False)
    wizard.restart()
    assert wizard.nextId() == -1

    prefs = wizard.result_prefs()
    assert prefs.ui.first_run_done is True
    assert prefs.modules.music is False


def test_wizard_asks_for_the_screen_with_several_monitors(qtbot: QtBot, http: httpx.Client) -> None:
    """Con varias pantallas añade el paso de pantalla."""
    wizard = FirstRunWizard(
        Prefs(), http=http, secret_store=MemorySecretStore(), env_key=None, screens=_two_screens
    )
    qtbot.addWidget(wizard)

    assert len(wizard.pageIds()) == 3


def test_first_run_flag_is_parsed() -> None:
    """``--first-run`` permite repetir el asistente."""
    from atalaya.app import parse_args

    assert parse_args(["--first-run"]).first_run is True
    assert parse_args([]).first_run is False
