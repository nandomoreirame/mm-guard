#!/usr/bin/env python3
"""Launch the mm-guard window; `--web` runs the phone panel server instead (the window starts it)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if "--web" in sys.argv[1:]:
    from mm_web.__main__ import main as web_main

    raise SystemExit(web_main([a for a in sys.argv[1:] if a != "--web"]))

from mm_window.app import main

main()
