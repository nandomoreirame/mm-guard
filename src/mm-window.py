#!/usr/bin/env python3
"""Launch the mm-guard window."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mm_window.app import main

main()
