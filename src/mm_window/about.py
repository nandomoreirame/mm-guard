"""About page data: app version from release-please and game build state."""

import json
import os

MANIFEST = ".release-please-manifest.json"
UNKNOWN = "unknown"
AUTHOR = "nandomoreirame"
SOURCE_URL = "https://github.com/nandomoreirame/mm-guard"


def link_text(url):
    """The address as shown on the page: no scheme."""
    return url.split("://", 1)[-1]


def read_version(root):
    """Version of the root package in the release-please manifest."""
    try:
        with open(os.path.join(root, MANIFEST)) as f:
            version = json.load(f).get(".")
    except (OSError, ValueError, AttributeError):
        return UNKNOWN
    return version if isinstance(version, str) and version else UNKNOWN


def support_key(build, supported):
    """String key describing the game build state."""
    if build is None:
        return "about_game_closed"
    return "about_build_supported" if supported else "about_build_unsupported"
