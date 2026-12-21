"""Pruebas del almacén de secretos y de la clave de YouTube."""

from atalaya.core.secrets import YOUTUBE_KEY_NAME, MemorySecretStore, resolve_youtube_key


def test_env_key_wins_over_the_stored_one() -> None:
    """La variable de entorno manda para poder desarrollar con otra clave."""
    store = MemorySecretStore({YOUTUBE_KEY_NAME: "guardada"})

    assert resolve_youtube_key("entorno", store) == "entorno"


def test_stored_key_is_used_without_env() -> None:
    """Sin variable de entorno se usa la clave del llavero."""
    store = MemorySecretStore({YOUTUBE_KEY_NAME: "  guardada  "})

    assert resolve_youtube_key(None, store) == "guardada"


def test_blank_values_count_as_missing() -> None:
    """Una cadena vacía no es una clave."""
    store = MemorySecretStore({YOUTUBE_KEY_NAME: "   "})

    assert resolve_youtube_key("", store) is None
    assert resolve_youtube_key(None, None) is None


def test_memory_store_set_and_delete() -> None:
    """El almacén en memoria guarda y borra."""
    store = MemorySecretStore()
    store.set(YOUTUBE_KEY_NAME, "abc")
    assert store.get(YOUTUBE_KEY_NAME) == "abc"
    store.delete(YOUTUBE_KEY_NAME)
    store.delete(YOUTUBE_KEY_NAME)
    assert store.get(YOUTUBE_KEY_NAME) is None
