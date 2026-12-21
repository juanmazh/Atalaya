from pathlib import Path

import pytest

from atalaya.core import paths


@pytest.fixture
def fake_config_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    def fake_user_config_dir(app_name: str, appauthor: bool = False) -> str:
        return str(tmp_path / app_name)

    monkeypatch.setattr(paths, "user_config_dir", fake_user_config_dir)
    return tmp_path


def test_migrate_copies_legacy_prefs(fake_config_root: Path) -> None:
    legacy = fake_config_root / "PyDesktop"
    legacy.mkdir()
    (legacy / "prefs.json").write_text('{"ui": {"screen_index": 1}}', encoding="utf-8")

    assert paths.migrate_legacy_prefs() is True

    migrated = fake_config_root / "Atalaya" / "prefs.json"
    assert migrated.read_text(encoding="utf-8") == '{"ui": {"screen_index": 1}}'
    assert (legacy / "prefs.json").exists()


def test_migrate_never_overwrites_new_prefs(fake_config_root: Path) -> None:
    for name, content in (("PyDesktop", "viejo"), ("Atalaya", "nuevo")):
        folder = fake_config_root / name
        folder.mkdir()
        (folder / "prefs.json").write_text(content, encoding="utf-8")

    assert paths.migrate_legacy_prefs() is False
    assert (fake_config_root / "Atalaya" / "prefs.json").read_text(encoding="utf-8") == "nuevo"


def test_migrate_without_legacy_does_nothing(fake_config_root: Path) -> None:
    assert paths.migrate_legacy_prefs() is False
    assert not (fake_config_root / "Atalaya").exists()
