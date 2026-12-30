"""Window preferences: the saved language and which one wins."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mm_window import settings


def test_language_defaults_to_auto_and_round_trips():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "sub", "window.json")
        assert settings.language(path) == "auto"
        assert settings.set_language(path, "pt_BR") and settings.language(path) == "pt_BR"
        assert not settings.set_language(path, "fr") and settings.language(path) == "pt_BR"


def test_a_broken_file_means_auto_and_other_keys_survive():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "window.json")
        open(path, "w").write("{not json")
        assert settings.language(path) == "auto"
        open(path, "w").write('{"language": "klingon", "x": 1}')
        assert settings.language(path) == "auto"
        settings.set_language(path, "en")
        assert settings.load(path) == {"language": "en", "x": 1}


def test_resolve_language_order():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "window.json")
        pt = {"LANG": "pt_BR.UTF-8"}
        assert settings.resolve_language(pt, path) == "pt_BR"          # auto follows the locale
        settings.set_language(path, "en")
        assert settings.resolve_language(pt, path) == "en"             # the choice beats the locale
        assert settings.resolve_language({**pt, "MM_GUARD_LANG": "pt_BR"}, path) == "pt_BR"
        settings.set_language(path, "pt_BR")
        assert settings.resolve_language({"LANG": "en_US.UTF-8"}, path) == "pt_BR"


def test_config_path_override_and_xdg():
    assert settings.config_path({"MM_WINDOW_CONFIG": "/x/w.json"}) == "/x/w.json"
    assert settings.config_path({"XDG_CONFIG_HOME": "/c"}) == "/c/mm-guard/window.json"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("SETTINGS_OK")
