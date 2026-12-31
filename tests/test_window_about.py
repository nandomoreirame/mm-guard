"""Checks for the About page data. Run: python3 tests/test_window_about.py"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import about


def write(root, data):
    with open(os.path.join(root, about.MANIFEST), "w") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def test_version_comes_from_the_release_please_manifest():
    with tempfile.TemporaryDirectory() as tmp:
        write(tmp, {".": "1.4.2"})
        assert about.read_version(tmp) == "1.4.2"


def test_missing_or_broken_manifest_gives_unknown():
    with tempfile.TemporaryDirectory() as tmp:
        assert about.read_version(tmp) == about.UNKNOWN
        write(tmp, "not json")
        assert about.read_version(tmp) == about.UNKNOWN
        write(tmp, {"other": "1.0.0"})
        assert about.read_version(tmp) == about.UNKNOWN
        write(tmp, {".": 5})
        assert about.read_version(tmp) == about.UNKNOWN


def test_repo_manifest_and_config_exist_and_agree():
    root = os.path.join(HERE, "..")
    assert about.read_version(root) != about.UNKNOWN
    cfg = json.load(open(os.path.join(root, "release-please-config.json")))
    assert "." in cfg["packages"]


def test_support_text_has_three_states():
    assert about.support_key(None, None) == "about_game_closed"
    assert about.support_key("1:2", True) == "about_build_supported"
    assert about.support_key("1:2", False) == "about_build_unsupported"


def test_author_is_the_github_user_and_the_link_points_to_the_source_code():
    assert about.AUTHOR == "nandomoreirame"
    assert about.SOURCE_URL == "https://github.com/nandomoreirame/mm-guard"
    assert about.SOURCE_URL.startswith("https://github.com/" + about.AUTHOR + "/")
    assert about.link_text(about.SOURCE_URL) == "github.com/nandomoreirame/mm-guard"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("ABOUT_OK")
