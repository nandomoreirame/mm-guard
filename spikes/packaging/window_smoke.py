"""Spike H3: does a minimal GTK4/libadwaita window package with PyInstaller?"""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib


def on_activate(app):
    win = Adw.ApplicationWindow(application=app)
    win.present()
    GLib.timeout_add(800, app.quit)


app = Adw.Application(application_id="dev.mmguard.WindowSmoke")
app.connect("activate", on_activate)
code = app.run(None)
print("WINDOW_OK")
sys.exit(code)
