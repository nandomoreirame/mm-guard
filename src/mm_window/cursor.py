"""Pointer cursor on every clickable widget (buttons, tabs, cards, switches)."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def _walk(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from _walk(child)
        child = child.get_next_sibling()


def _sync(widget, _pspec=None):
    widget.set_cursor_from_name("pointer" if widget.get_sensitive() else None)


def apply_pointer(root):
    """Give buttons and switches under root the pointer cursor while enabled."""
    for widget in _walk(root):
        if isinstance(widget, (Gtk.Button, Gtk.Switch)):
            _sync(widget)
            widget.connect("notify::sensitive", _sync)
