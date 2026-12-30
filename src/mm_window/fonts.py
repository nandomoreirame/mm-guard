"""Register bundled open fonts with fontconfig before any widget exists."""

import ctypes
import glob
import os


def register_fonts(fonts_dir):
    """Add every .ttf under fonts_dir to fontconfig; return files added."""
    try:
        fc = ctypes.CDLL("libfontconfig.so.1")
    except OSError:
        return 0
    fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    fc.FcConfigAppFontAddFile.restype = ctypes.c_int
    added = 0
    for path in sorted(glob.glob(os.path.join(fonts_dir, "*", "*.ttf"))):
        if fc.FcConfigAppFontAddFile(None, os.fsencode(path)):
            added += 1
    return added
