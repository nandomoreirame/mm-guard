"""Window preferences, kept in a small JSON file under the user config directory."""

import json
import os

from mm_window import i18n

LANGUAGES = ("auto", "en", "pt_BR")      # auto follows the locale


def config_path(env=None):
    """File the preferences live in; MM_WINDOW_CONFIG overrides it (tests, smoke)."""
    env = os.environ if env is None else env
    if env.get("MM_WINDOW_CONFIG"):
        return env["MM_WINDOW_CONFIG"]
    base = env.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "mm-guard", "window.json")


def load(path):
    """Saved preferences as a dict; a missing or broken file means no preferences."""
    try:
        with open(path) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(path, data):
    """Write the preferences atomically; False when the file cannot be written."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(data, fh)
        os.replace(tmp, path)
    except OSError:
        return False
    return True


def language(path):
    """Saved language choice: auto, en or pt_BR."""
    value = load(path).get("language")
    return value if value in LANGUAGES else "auto"


def set_language(path, choice):
    """Save a language choice; an unknown value is refused."""
    if choice not in LANGUAGES:
        return False
    data = load(path)
    data["language"] = choice
    return save(path, data)


def resolve_language(env, path):
    """Language to show: MM_GUARD_LANG first, then the saved choice, then the locale."""
    if (env.get("MM_GUARD_LANG") or "").strip():
        return i18n.pick_language(env)
    choice = language(path)
    return i18n.pick_language(env) if choice == "auto" else choice
