"""Service tab: unit state, game, live values and the install block."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from mm_window import i18n

DOTS = ("mmw-dot-active", "mmw-dot-idle", "mmw-dot-bad")


class ServiceTab(Gtk.Box):
    """State, game and values from status plus Restart/Stop and install."""

    def __init__(self, on_restart, on_stop, on_start, on_web=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.add_css_class("mmw-body")
        self._on_restart, self._on_stop, self._on_start = (
            on_restart, on_stop, on_start)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        top.add_css_class("mmw-service-section")
        top_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        top_left.set_hexpand(True)
        svc_title = Gtk.Label(
            label=f"{i18n.tr('service_state').upper()} MM-GUARD", xalign=0)
        svc_title.add_css_class("mmw-label-sm")
        top_left.append(svc_title)
        state_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.dot = Gtk.Box()
        self.dot.set_size_request(10, 10)
        self.dot.set_valign(Gtk.Align.CENTER)
        self.dot.add_css_class("mmw-dot-idle")
        state_row.append(self.dot)
        self.state_label = Gtk.Label(xalign=0)
        self.state_label.add_css_class("mmw-service-state")
        state_row.append(self.state_label)
        top_left.append(state_row)
        top.append(top_left)
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_valign(Gtk.Align.CENTER)
        self.restart_btn = Gtk.Button(
            label=i18n.tr("service_restart").upper())
        self.restart_btn.set_size_request(96, 40)
        self.restart_btn.add_css_class("mmw-outline")
        self.restart_btn.connect("clicked", lambda _b: self._on_restart())
        self.action_btn = Gtk.Button(label=i18n.tr("service_stop").upper())
        self.action_btn.set_size_request(80, 40)
        self.action_btn.add_css_class("mmw-neutral")
        self.action_btn.connect("clicked", self._on_action)
        buttons.append(self.restart_btn)
        buttons.append(self.action_btn)
        top.append(buttons)
        self.append(top)

        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        mid.set_vexpand(True)
        mid.add_css_class("mmw-service-section")
        game_hdr = Gtk.Label(label=i18n.tr("service_game").upper(), xalign=0)
        game_hdr.add_css_class("mmw-label-sm")
        mid.append(game_hdr)
        proc_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        proc_k = Gtk.Label(label=i18n.tr("service_process").upper(), xalign=0)
        proc_k.set_hexpand(True)
        proc_k.add_css_class("mmw-kv-key")
        proc_row.append(proc_k)
        self.game_label = Gtk.Label(xalign=1)
        self.game_label.add_css_class("mmw-kv-val-amber")
        proc_row.append(self.game_label)
        mid.append(proc_row)
        val_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        val_k = Gtk.Label(label=i18n.tr("service_values").upper(), xalign=0)
        val_k.set_hexpand(True)
        val_k.add_css_class("mmw-kv-key")
        val_row.append(val_k)
        self.values_label = Gtk.Label(xalign=1)
        self.values_label.add_css_class("mmw-kv-val")
        val_row.append(self.values_label)
        mid.append(val_row)
        self.append(mid)
        self._on_web = on_web or (lambda: None)
        self.append(self._build_web())

        bot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        bot_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        bot_left.set_hexpand(True)
        install = Gtk.Label(
            label=i18n.tr("service_install").upper(), xalign=0)
        install.add_css_class("mmw-kv-key")
        bot_left.append(install)
        warning = Gtk.Label(
            label=i18n.tr("service_install_warning"), xalign=0)
        warning.set_wrap(True)
        warning.add_css_class("mmw-mode-desc")
        bot_left.append(warning)
        bot.append(bot_left)
        self.reinstall_btn = Gtk.Button(
            label=i18n.tr("service_reinstall").upper())
        self.reinstall_btn.set_size_request(112, 40)
        self.reinstall_btn.set_valign(Gtk.Align.CENTER)
        self.reinstall_btn.add_css_class("mmw-neutral")
        self.reinstall_btn.set_sensitive(False)
        self.reinstall_btn.set_tooltip_text(i18n.tr("service_reinstall_note"))
        bot.append(self.reinstall_btn)
        self.append(bot)
        self._want_start = False

    def _build_web(self):
        """The phone panel block: state, button, address and QR code."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.add_css_class("mmw-service-section")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        left.set_hexpand(True)
        title = Gtk.Label(label=i18n.tr("web_title").upper(), xalign=0)
        title.add_css_class("mmw-label-sm")
        left.append(title)
        self.web_state = Gtk.Label(xalign=0)
        self.web_state.add_css_class("mmw-service-state")
        left.append(self.web_state)
        row.append(left)
        self.web_btn = Gtk.Button(label=i18n.tr("web_on").upper())
        self.web_btn.set_size_request(96, 40)
        self.web_btn.set_valign(Gtk.Align.CENTER)
        self.web_btn.add_css_class("mmw-outline")
        self.web_btn.connect("clicked", lambda _b: self._on_web())
        row.append(self.web_btn)
        box.append(row)
        self.web_url = Gtk.Label(xalign=0, selectable=True)
        self.web_url.set_wrap(True)
        self.web_url.add_css_class("mmw-kv-val")
        box.append(self.web_url)
        self.web_qr = Gtk.Picture()
        self.web_qr.set_size_request(180, 180)
        self.web_qr.set_halign(Gtk.Align.START)
        self.web_qr.set_can_shrink(False)
        box.append(self.web_qr)
        self.web_note = Gtk.Label(xalign=0)
        self.web_note.set_wrap(True)
        self.web_note.add_css_class("mmw-mode-desc")
        box.append(self.web_note)
        self.refresh_web("off", None, "", None)
        return box

    def refresh_web(self, state, url, message, png):
        """Show the phone panel state; `png` is the QR code of `url`, or None."""
        text = i18n.tr("web_state_" + state)
        self.web_state.set_label(f"{text}: {message}" if state == "error" and message else text)
        self.web_btn.set_label(i18n.tr("web_off" if state in ("on", "starting") else "web_on").upper())
        self.web_btn.set_sensitive(True)
        self.web_url.set_label(url or "")
        self.web_url.set_visible(bool(url))
        texture = None
        if url and png:
            try:
                texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(png))
            except GLib.Error:
                texture = None
        self.web_qr.set_paintable(texture)
        self.web_qr.set_visible(texture is not None)
        if state == "on":
            self.web_note.set_label(i18n.tr("web_note") if texture is not None else i18n.tr("web_no_qr"))
        else:
            self.web_note.set_label("")
        self.web_note.set_visible(bool(self.web_note.get_label()))

    def _on_action(self, _button):
        if self._want_start:
            self._on_start()
        else:
            self._on_stop()

    def refresh(self, status, unit_active):
        """Show status and unit state; Start replaces Stop when stopped."""
        if status.state == "active":
            key = ("status_active_game" if status.game_running
                   else "status_game_closed")
            dot = "mmw-dot-active" if status.game_running else "mmw-dot-idle"
        elif status.state == "outdated":
            key, dot = "status_outdated", "mmw-dot-bad"
        else:
            key, dot = "status_stopped", "mmw-dot-bad"
        for cls in DOTS:
            self.dot.remove_css_class(cls)
        self.dot.add_css_class(dot)
        self.state_label.set_label(i18n.tr(key))
        self.restart_btn.set_sensitive(status.state != "stopped")
        self._want_start = not unit_active
        self.action_btn.set_label(i18n.tr(
            "service_start" if self._want_start else "service_stop").upper())
        self.action_btn.set_sensitive(True)   # Start must work exactly when stopped
        if status.game_running:
            self.game_label.set_label(f"MadMax.exe ({status.pid})")
        else:
            self.game_label.set_label(i18n.tr("service_game_closed"))
        names = ", ".join(sorted(status.values)) if status.values else ""
        self.values_label.set_label(names or i18n.tr("no_reading"))
