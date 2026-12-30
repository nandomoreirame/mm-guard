"""Two-language strings without gettext: en plus pt_BR, English fallback."""

from mm_window import strings_en, strings_pt_BR

LANGS = ("en", "pt_BR")
_TABLES = {"en": strings_en.STRINGS, "pt_BR": strings_pt_BR.STRINGS}
_ORDER = ("MM_GUARD_LANG", "LC_ALL", "LC_MESSAGES", "LANG")

_current = "en"


def pick_language(env):
    """Return pt_BR for a pt locale, en for anything else.

    First non-empty value among MM_GUARD_LANG, LC_ALL, LC_MESSAGES, LANG
    wins; C and POSIX mean en.
    """
    for key in _ORDER:
        value = (env.get(key) or "").strip()
        if not value:
            continue
        if value in ("C", "POSIX"):
            return "en"
        base = value.split(".")[0].replace("-", "_")
        if base == "pt" or base.startswith("pt_"):
            return "pt_BR"
        return "en"
    return "en"


def set_language(code):
    """Switch the current language used by tr()."""
    global _current
    _current = code if code in LANGS else "en"


def tr(key, lang=None, **fmt):
    """Translate key, falling back to English and formatting with fmt."""
    table = _TABLES.get(lang or _current, {})
    text = table.get(key, _TABLES["en"].get(key, key))
    return text.format(**fmt) if fmt else text
