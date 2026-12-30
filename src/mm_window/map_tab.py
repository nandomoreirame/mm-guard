"""Map tab: one switch per marker type the service can hide on the map."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from mm_window import i18n, views


class MapTab(Gtk.Box):
    """Switches that show which marker types the service hides and send hide= on toggle."""

    def __init__(self, on_hide, on_hide_all):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("mmw-body")
        self._on_hide = on_hide
        self._on_hide_all = on_hide_all
        self._syncing = False
        self._hidden = []
        hint = Gtk.Label(label=i18n.tr("map_hint"), xalign=0)
        hint.set_wrap(True)
        hint.add_css_class("mmw-mode-desc")
        hint.set_margin_bottom(12)
        self.append(hint)
        self.switches = {}
        self.keys = list(views.HIDE_KEYS)
        keys = self.keys
        all_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        all_row.add_css_class("mmw-mode-row")
        all_text = Gtk.Label(label=i18n.tr("map_toggle_all").upper(), xalign=0)
        all_text.set_hexpand(True)
        all_text.add_css_class("mmw-mode-title")
        all_row.append(all_text)
        self.all_switch = Gtk.Switch()
        self.all_switch.set_valign(Gtk.Align.CENTER)
        self.all_switch.add_css_class("mmw-switch")
        self.all_switch.connect("notify::active", self._on_toggle_all)
        all_row.append(self.all_switch)
        self.append(all_row)
        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        for index, key in enumerate(keys):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.add_css_class(
                "mmw-mode-row-last" if index == len(keys) - 1
                else "mmw-mode-row")
            text = Gtk.Label(label=i18n.tr("map_hide_" + key).upper(), xalign=0)
            text.set_hexpand(True)
            text.add_css_class("mmw-mode-title-sm")
            row.append(text)
            switch = Gtk.Switch()
            switch.set_valign(Gtk.Align.CENTER)
            switch.add_css_class("mmw-switch")
            switch.connect("notify::active", self._on_toggle, key)
            row.append(switch)
            self.switches[key] = switch
            rows.append(row)
        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_child(rows)
        self.append(scroller)

    def refresh(self, modes):
        """Show the service state without sending anything back."""
        self._syncing = True
        try:
            hidden = list(modes.get("hidden", []))
            for key, switch in self.switches.items():
                want = views.hide_active(hidden, key)
                if switch.get_active() != want:
                    switch.set_active(want)
            every = all(views.hide_active(hidden, key) for key in self.keys)
            if self.all_switch.get_active() != every:
                self.all_switch.set_active(every)
            self._hidden = hidden
        finally:
            self._syncing = False

    def set_enabled(self, enabled):
        """Enable or disable every switch."""
        self.all_switch.set_sensitive(enabled)
        for switch in self.switches.values():
            switch.set_sensitive(enabled)

    def _on_toggle(self, switch, _pspec, key):
        if not self._syncing:
            self._on_hide(key, switch.get_active(), self._hidden)

    def _on_toggle_all(self, switch, _pspec):
        if not self._syncing:
            self._on_hide_all(switch.get_active(), self.keys)
