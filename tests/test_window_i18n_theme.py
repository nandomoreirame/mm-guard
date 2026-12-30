"""Checks for the window i18n and theme modules. Run: python3 tests/test_window_i18n_theme.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import fonts, i18n, strings_en, strings_pt_BR, theme


def test_pick_language():
    assert i18n.pick_language({"MM_GUARD_LANG": "pt_BR"}) == "pt_BR"
    assert i18n.pick_language({"LANG": "pt_BR.UTF-8"}) == "pt_BR"
    assert i18n.pick_language({"MM_GUARD_LANG": "", "LANG": "pt_BR.UTF-8"}) == "pt_BR"
    assert i18n.pick_language({"LANG": "de_DE.UTF-8"}) == "en"
    assert i18n.pick_language({"LC_ALL": "C"}) == "en"
    assert i18n.pick_language({"LC_ALL": "POSIX", "LANG": "pt_BR.UTF-8"}) == "en"
    assert i18n.pick_language({"MM_GUARD_LANG": "pt_BR", "LC_ALL": "C"}) == "pt_BR"
    assert i18n.pick_language({}) == "en"


def test_string_tables_match_and_are_full():
    assert set(strings_en.STRINGS) == set(strings_pt_BR.STRINGS)
    for table in (strings_en.STRINGS, strings_pt_BR.STRINGS):
        for key, value in table.items():
            assert isinstance(value, str) and value != "", key


def test_missing_key_falls_back_to_english():
    strings_en.STRINGS["__only_en__"] = "x"
    try:
        assert i18n.tr("__only_en__", lang="pt_BR") == "x"
    finally:
        del strings_en.STRINGS["__only_en__"]


def test_contrast_meets_design_minimums():
    bone, dust, amber = "#E9E4D8", "#9A968A", "#F2A33A"
    rust, bg, surface, field = "#E0674F", "#1C1C1B", "#262624", "#141413"
    for fg in (bone, dust, amber):
        for back in (bg, surface, field):
            assert theme.contrast(fg, back) > 4.5, (fg, back)
    for back in (bg, field):
        assert theme.contrast(rust, back) > 4.5, back
    assert theme.contrast(rust, surface) > 3.0
    assert theme.contrast(bg, amber) > 4.5


def test_css_carries_design_tokens():
    css = theme.build_css()
    for hx in ("#F2A33A", "#E9E4D8", "#E0674F", "#9A968A", "#1C1C1B",
               "#262624", "#3A3935", "#141413"):
        assert hx in css, hx
    assert "#C2452D" not in css
    assert "border-radius: 2px" in css
    assert "box-shadow" not in css.replace("box-shadow: none", "")


def test_register_fonts_counts_bundled_files():
    import tempfile
    repo_assets = os.path.join(HERE, "..", "assets")
    assert fonts.register_fonts(os.path.join(repo_assets, "fonts")) == 5
    with tempfile.TemporaryDirectory() as tmp:
        assert fonts.register_fonts(tmp) == 0


def test_find_texture_needs_png_and_full_license():
    import tempfile
    repo_assets = os.path.join(HERE, "..", "assets")
    assert theme.find_texture(repo_assets) is None
    with tempfile.TemporaryDirectory() as tmp:
        assert theme.find_texture(tmp) is None
        png = os.path.join(tmp, "texture.png")
        lic = os.path.join(tmp, "TEXTURE-LICENSE.md")
        open(png, "wb").write(b"\x89PNG\r\n\x1a\n")
        open(lic, "w").write("Source: https://example.com/t.png\nAuthor: A. Uthor\n")
        assert theme.find_texture(tmp) is None
        open(lic, "a").write("License: CC BY 4.0\n")
        assert theme.find_texture(tmp) is None
        open(lic, "w").write("Source: https://example.com/t.png\n"
                             "Author: A. Uthor\nLicense: CC0-1.0\n")
        assert theme.find_texture(tmp) == png
        open(lic, "w").write("Source: https://example.com/t.png\n"
                             "Author: A. Uthor\nLicense:   Public Domain  \n")
        assert theme.find_texture(tmp) == png


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("I18N_THEME_OK")
