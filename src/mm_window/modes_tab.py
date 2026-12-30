"""Modes tab: eight switches reflecting the service, plus the Rise row under the last one."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from mm_window import i18n, views

SWITCHES = (("god", "mode_god"), ("fury", "mode_fury"), ("heal", "mode_auto_heal"),
            ("ammo", "mode_auto_ammo"),
            ("car", "mode_auto_car"), ("fuel", "mode_auto_fuel"),
            ("nitro", "mode_auto_nitro"), ("harpoon", "mode_harpoon"),
            ("jump", "mode_jump"))
HINTS = {"fury": "fury_hint", "nitro": "auto_nitro_hint", "car": "auto_car_hint",
         "ammo": "auto_ammo_hint", "fuel": "auto_fuel_hint",
         "harpoon": "harpoon_hint", "heal": "auto_heal_hint"}
AUTO_KEYS = ("nitro", "car", "ammo", "fuel", "heal")
GOD_LOCKED = ("heal", "car")
PLAIN_KEYS = ("god", "jump", "fury", "harpoon")


class ModesTab(Gtk.Box):
    """Switches that show the service state and send commands on toggle."""

    def __init__(self, on_mode, on_auto, on_up):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("mmw-body")
        self._on_mode, self._on_auto, self._on_up = on_mode, on_auto, on_up
        self._syncing = False
        self._enabled, self._god = True, False
        self._auto = []
        self.switches = {}
        for index, (key, label) in enumerate(SWITCHES):
            if key in ("god", "jump"):
                section = Gtk.Box(
                    orientation=Gtk.Orientation.VERTICAL, spacing=8)
                section.set_vexpand(True)
                section.add_css_class("mmw-mode-section")
                if key == "jump":
                    section.add_css_class("mmw-mode-section-last")
                row = Gtk.Box(
                    orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                left = Gtk.Box(
                    orientation=Gtk.Orientation.VERTICAL, spacing=2)
                left.set_hexpand(True)
                text = Gtk.Label(label=i18n.tr(label).upper(), xalign=0)
                text.add_css_class("mmw-mode-title")
                left.append(text)
                desc_key = "god_hint" if key == "god" else "jump_hint"
                hint = Gtk.Label(label=i18n.tr(desc_key), xalign=0)
                hint.set_wrap(True)
                hint.add_css_class("mmw-mode-desc")
                left.append(hint)
                row.append(left)
                switch = Gtk.Switch()
                switch.set_valign(Gtk.Align.CENTER)
                switch.add_css_class("mmw-switch")
                switch.connect("notify::active", self._on_toggle, key)
                row.append(switch)
                self.switches[key] = switch
                section.append(row)
                if key == "jump":
                    self.revealer = Gtk.Revealer()
                    rise = Gtk.Box(
                        orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                    rise_lbl = Gtk.Label(
                        label=i18n.tr("rise_label").upper(), xalign=0)
                    rise_lbl.set_size_request(84, -1)
                    rise_lbl.add_css_class("mmw-label-sm")
                    rise.append(rise_lbl)
                    self.rise_spin = Gtk.SpinButton.new_with_range(1, 100, 1)
                    self.rise_spin.set_value(10)
                    self.rise_spin.set_width_chars(4)
                    self.rise_spin.set_alignment(1.0)
                    self.rise_spin.set_hexpand(True)
                    self.rise_spin.add_css_class("mmw-field")
                    rise.append(self.rise_spin)
                    self.rise_btn = Gtk.Button(
                        label=i18n.tr("rise_button").upper())
                    self.rise_btn.set_size_request(112, 40)
                    self.rise_btn.add_css_class("mmw-outline")
                    self.rise_btn.connect("clicked", self._on_rise)
                    rise.append(self.rise_btn)
                    self.revealer.set_child(rise)
                    section.append(self.revealer)
                self.append(section)
                continue
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_vexpand(True)
            row.add_css_class("mmw-mode-row")
            left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            left.set_hexpand(True)
            left.set_valign(Gtk.Align.CENTER)
            text = Gtk.Label(label=i18n.tr(label).upper(), xalign=0)
            text.add_css_class("mmw-mode-title-sm")
            left.append(text)
            hint = Gtk.Label(label=i18n.tr(HINTS[key]), xalign=0)
            hint.set_wrap(True)
            hint.add_css_class("mmw-mode-desc")
            left.append(hint)
            row.append(left)
            switch = Gtk.Switch()
            switch.set_valign(Gtk.Align.CENTER)
            switch.add_css_class("mmw-switch")
            switch.connect("notify::active", self._on_toggle, key)
            row.append(switch)
            self.switches[key] = switch
            self.append(row)

    def refresh(self, modes):
        """Show the service state without sending anything back."""
        self._syncing = True
        try:
            for key in PLAIN_KEYS:
                want = bool(modes.get(key, False))
                if self.switches[key].get_active() != want:
                    self.switches[key].set_active(want)
            auto = list(modes.get("auto", []))
            for key in AUTO_KEYS:
                want = views.auto_active(auto, key)
                if self.switches[key].get_active() != want:
                    self.switches[key].set_active(want)
            self._auto = auto
            self.revealer.set_reveal_child(bool(modes.get("jump", False)))
            self._god = bool(modes.get("god", False))
            self._update_locked()
        finally:
            self._syncing = False

    def _update_locked(self):
        """The automatic health and car repair modes are off, and cannot be turned on, while god
        mode is on."""
        for key in GOD_LOCKED:
            switch = self.switches[key]
            if self._god and switch.get_active():
                switch.set_active(False)
            switch.set_sensitive(self._enabled and not self._god)

    def set_enabled(self, enabled):
        """Enable or disable every switch and the Rise row."""
        self._enabled = enabled
        for switch in self.switches.values():
            switch.set_sensitive(enabled)
        self._update_locked()
        self.rise_spin.set_sensitive(enabled)
        self.rise_btn.set_sensitive(enabled)

    def _on_toggle(self, switch, _pspec, key):
        if self._syncing:
            return
        on = switch.get_active()
        if key == "god":
            self._god = on
            self._syncing = True               # the service turns those modes off by itself
            try:
                self._update_locked()
            finally:
                self._syncing = False
        if key in AUTO_KEYS:
            self._on_auto(key, on, self._auto)
        else:
            self._on_mode(key, on)

    def _on_rise(self, _button):
        self._on_up(str(self.rise_spin.get_value_as_int()))
