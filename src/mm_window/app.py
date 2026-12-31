"""GTK4 window shell: title band, tab buttons plus stack, footer."""

import os
import struct
import sys
import tempfile
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from mm_window import client as client_mod
from mm_window import about, cursor, fake, fonts, i18n, saves, settings, theme
from mm_window import views, webpanel
from mm_window.about_tab import AboutTab
from mm_window.logs_tab import LogsTab
from mm_window.map_tab import MapTab
from mm_window.modes_tab import ModesTab
from mm_window.resources_tab import ResourcesTab
from mm_window.service_tab import ServiceTab

APP_ID = "io.github.mmguard.Window"
TAB_PAGES = ("resources", "modes", "map", "logs", "about")
PAGES = ("resources", "modes", "map", "service", "logs", "about")
TAB_ICONS = {"logs": "mmw-list-symbolic", "about": "mmw-info-symbolic"}
DOTS = ("mmw-dot-active", "mmw-dot-idle", "mmw-dot-bad")


def assets_dir():
    """Repo assets in source runs, bundled assets in the frozen binary."""
    base = getattr(sys, "_MEIPASS", os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    return os.path.join(base, "assets")


class Window(Adw.ApplicationWindow):
    """580x530 shell with a custom title band, four tabs and a footer."""

    def __init__(self, app, service_client, control, worker, web_panel=None, qr=None):
        super().__init__(application=app)
        self._qr = qr or webpanel.qr_png
        self._qr_cache = (None, None)
        self.web_panel = web_panel or webpanel.WebPanel()
        self.web_panel._on_change = lambda: GLib.idle_add(self._refresh_web)
        self.client = service_client
        self.control = control
        self.worker = worker
        self.fake_transport = getattr(service_client, "transport", None)
        self.fake_runner = getattr(control, "runner", None)
        self.set_default_size(580, 530)
        self.set_size_request(400, 400)
        self.set_resizable(False)
        self.add_css_class("mmw-window")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        header.add_css_class("mmw-header")
        titlebar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        titlebar.add_css_class("mmw-titlebar")
        title = Gtk.Label(label="MM-GUARD", xalign=0)
        title.set_hexpand(True)
        title.add_css_class("mmw-title")
        titlebar.append(title)
        # the save the game is running: slot and the time it was saved, next to the icons
        self.save_label = Gtk.Label(label="", xalign=1)
        self.save_label.set_valign(Gtk.Align.CENTER)
        self.save_label.set_margin_end(6)
        self.save_label.add_css_class("mmw-mode-desc")
        self.save_label.set_visible(False)
        self._save_seen = None
        titlebar.append(self.save_label)
        icon_tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        icon_tabs.set_valign(Gtk.Align.CENTER)
        titlebar.append(icon_tabs)
        header.append(titlebar)

        tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=28)
        tabs.add_css_class("mmw-tabs")
        self.stack = Gtk.Stack()
        self.stack.set_vexpand(True)
        self.stack.set_hexpand(True)
        self.tab_buttons = []
        group = None
        for page in TAB_PAGES:
            button = Gtk.ToggleButton()
            button.mmw_page = page
            button.add_css_class("mmw-tab")
            if page in TAB_ICONS:
                icon = Gtk.Image.new_from_icon_name(TAB_ICONS[page])
                icon.set_pixel_size(18)
                button.set_child(icon)
                button.add_css_class("mmw-tab-icon")
                button.update_property(
                    [Gtk.AccessibleProperty.LABEL], [i18n.tr(f"tabs_{page}")])
                button.set_tooltip_text(i18n.tr(f"tabs_{page}"))
                icon_tabs.append(button)
            else:
                button.set_label(i18n.tr(f"tabs_{page}").upper())
                tabs.append(button)
            if group is None:
                group = button
            else:
                button.set_group(group)
            button.connect("toggled", self._on_tab, page)
            self.tab_buttons.append(button)
            if page == "resources":
                self.resources_tab = ResourcesTab(
                    on_command=self.send_command,
                    on_refresh=lambda: self._refresh(fresh=True))
                self.refresh_btn = self.resources_tab.refresh_btn
                self.stack.add_named(self.resources_tab, page)
            elif page == "modes":
                self.modes_tab = ModesTab(
                    on_mode=lambda mode, on:
                    self.send_command(views.mode_command(mode, on)),
                    on_auto=lambda name, on, current:
                    self.send_command(views.auto_command(current, name, on)),
                    on_up=lambda text:
                    self.send_command(views.up_command(text)))
                self.stack.add_named(self.modes_tab, page)
            elif page == "map":
                self.map_tab = MapTab(
                    on_hide=lambda key, on, current:
                    self.send_command(views.hide_command(current, key, on)),
                    on_hide_all=lambda on, keys:
                    self.send_command(views.hide_all_command(keys, on)))
                self.stack.add_named(self.map_tab, page)
            elif page == "logs":
                self.logs_tab = LogsTab()
                self.stack.add_named(self.logs_tab, page)
            elif page == "about":
                self.about_tab = AboutTab(
                    about.read_version(os.path.dirname(assets_dir())),
                    settings.language(settings.config_path()),
                    self._on_language)
                self.stack.add_named(self.about_tab, page)
        # the Service page has no tab: the footer button opens it, and this
        # hidden toggle keeps every visible tab off while it shows
        self._no_tab = Gtk.ToggleButton()
        self._no_tab.set_group(group)
        self.service_tab = ServiceTab(
            on_restart=self._on_restart,
            on_stop=self._on_stop,
            on_start=self._on_start,
            on_web=self._on_web)
        body = Gtk.ScrolledWindow()
        body.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        body.set_child(self.service_tab)
        self.stack.add_named(body, "service")
        self._tab_before_service = "resources"
        self.tab_buttons[0].set_active(True)
        header.append(tabs)
        outer.append(header)
        outer.append(self.stack)

        self.footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.footer.set_size_request(-1, 44)
        self.footer.add_css_class("mmw-footer")
        self.footer_label = Gtk.Label(xalign=0)
        self.footer_label.set_hexpand(True)
        self.footer_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.footer_label.set_label("")
        self.footer.append(self.footer_label)
        self.dot = Gtk.Box()
        self.dot.set_size_request(8, 8)
        self.dot.set_valign(Gtk.Align.CENTER)
        self.dot.set_margin_end(8)
        self.dot.add_css_class("mmw-dot-idle")
        self.status_label = Gtk.Label(
            label=i18n.tr("status_waiting").upper(), xalign=1)
        self.status_label.set_valign(Gtk.Align.CENTER)
        self.status_label.add_css_class("mmw-status")
        self.service_btn = Gtk.Button()
        self.service_btn.set_size_request(24, 24)
        self.service_btn.set_valign(Gtk.Align.CENTER)
        self.service_btn.set_margin_start(12)
        self.service_btn.add_css_class("mmw-refresh")
        service_icon = Gtk.Image.new_from_icon_name("mmw-server-symbolic")
        service_icon.set_pixel_size(14)
        self.service_btn.set_child(service_icon)
        self.service_btn.update_property(
            [Gtk.AccessibleProperty.LABEL], [i18n.tr("tabs_service")])
        self.service_btn.set_tooltip_text(i18n.tr("tabs_service"))
        self.service_btn.connect("clicked", self._on_service_btn)
        self.footer.append(self.dot)
        self.footer.append(self.status_label)
        self.footer.append(self.service_btn)
        outer.append(self.footer)
        self.connect("close-request", self._on_close)
        self._last_status = None
        self._cmd_in_flight = False
        self._footer_until = 0.0
        self._footer_token = 0
        self.resources_tab.refresh({})
        self.modes_tab.refresh({})
        self.map_tab.refresh({})
        self._update_actions()
        cursor.apply_pointer(self)
        self._open_page(os.environ.get("MM_WINDOW_PAGE"))

    def _open_page(self, page):
        """Start on a page (the dev preview sets MM_WINDOW_PAGE); unknown names are ignored."""
        if page == "service":
            self._on_service_btn(None)
        for button in self.tab_buttons:
            if button.mmw_page == page:
                button.set_active(True)

    def _on_tab(self, button, page):
        if button.get_active():
            self.stack.set_visible_child_name(page)
            if getattr(self, "service_btn", None) is not None:
                self.service_btn.remove_css_class("mmw-on")

    def _on_service_btn(self, _button):
        """Open the Service page; a second click returns to the tab before it."""
        if self.stack.get_visible_child_name() == "service":
            for button in self.tab_buttons:
                if button.mmw_page == self._tab_before_service:
                    button.set_active(True)
            return
        current = self.stack.get_visible_child_name()
        self._tab_before_service = current
        self._no_tab.set_active(True)
        self.stack.set_visible_child_name("service")
        self.service_btn.add_css_class("mmw-on")

    def _on_web(self):
        """Turn the phone panel on or off."""
        if self.web_panel.state in ("on", "starting"):
            self.worker_stop_web()
        else:
            self.web_panel.start()
            self._refresh_web()

    def worker_stop_web(self):
        """Stop the phone panel off the interface thread: it waits for the child."""
        self.service_tab.web_btn.set_sensitive(False)
        threading.Thread(target=self.web_panel.stop, daemon=True).start()

    def _refresh_web(self):
        panel = self.web_panel
        url, png = panel.url, None
        if url:
            if self._qr_cache[0] != url:
                self._qr_cache = (url, self._qr(url))
            png = self._qr_cache[1]
        self.service_tab.refresh_web(panel.state, url, panel.message, png)
        return False

    def _on_close(self, _win):
        self.web_panel.stop()
        if self.worker is not None:
            self.worker.stop()
        if getattr(self, "logs_tab", None) is not None:
            self.logs_tab.stop()
        return False

    def _update_save_label(self):
        """Show the slot and save time of the save the game runs (the newest file)."""
        info = saves.current_save(saves.save_dirs())
        key = None if info is None else (info["path"], info["mtime"])
        if key == self._save_seen:
            return
        self._save_seen = key
        if info is None:
            self.save_label.set_visible(False)
            return
        when = info["saved"].strftime(i18n.tr("save_when_format"))
        self.save_label.set_label(
            i18n.tr("save_info", slot=info["slot"], when=when).upper())
        self.save_label.set_visible(True)

    def apply_status(self, status, unit_active=True):
        """Header dot plus text and every tab from one status."""
        self._last_status = status
        self._update_save_label()
        if status.state == "active":
            key = ("status_active_game" if status.game_running
                   else "status_game_closed")
            dot = "mmw-dot-active" if status.game_running else "mmw-dot-idle"
        elif status.state == "outdated":
            key, dot = "status_outdated", "mmw-dot-bad"
        else:
            key, dot = "status_stopped", "mmw-dot-bad"
        self.status_label.set_label(i18n.tr(key).upper())
        for cls in DOTS:
            self.dot.remove_css_class(cls)
        self.dot.add_css_class(dot)
        self.service_tab.refresh(status, unit_active)
        self.resources_tab.refresh(status.values)
        self.modes_tab.refresh(status.modes)
        self.map_tab.refresh(status.modes)
        self.about_tab.refresh(status.build, status.supported)
        self._update_actions()

    def _on_language(self, code):
        """Save the language and start the window again, so every label changes."""
        if settings.set_language(settings.config_path(), code):
            GLib.idle_add(self._relaunch)

    _relaunch = staticmethod(lambda: relaunch())

    def send_command(self, text):
        """Disable actions, run the command, show its answer in the footer."""
        if text is None or self._cmd_in_flight:
            return
        self._cmd_in_flight = True
        self._update_actions()
        if self.worker is None:
            try:
                result = self.client.request(text, 15)
            except Exception as error:
                result = error
            self._on_cmd_done(text, result)
            return

        def done(result):
            GLib.idle_add(self._on_cmd_done, text, result)

        self.worker.submit(lambda: self.client.request(text, 15), done,
                           urgent=True, kind="cmd")

    def _on_cmd_done(self, text, result):
        first = result.split("\n")[0] if isinstance(result, str) \
            else f"error: {result}"
        self.footer_label.set_label(first.upper())
        self._footer_token += 1
        token = self._footer_token
        self._footer_until = time.monotonic() + 5
        self._cmd_in_flight = False
        self._update_actions()
        GLib.timeout_add_seconds(5, self._revert_footer, token)

    def _revert_footer(self, token):
        if token == self._footer_token:
            self.footer_label.set_label(
                self._resting_footer(self._last_status).upper())
        return False

    @staticmethod
    def _resting_footer(status):
        if status is None:
            return ""
        if status.state != "active" or not status.game_running:
            return ""          # the footer status on the right says why
        return (status.last_result or "").split("\n")[0]

    def _update_actions(self):
        st = self._last_status
        ok = st is not None and st.state == "active" and st.game_running \
            and not self._cmd_in_flight
        self.resources_tab.set_enabled(ok)
        self.modes_tab.set_enabled(ok)
        self.map_tab.set_enabled(ok)
        if time.monotonic() >= self._footer_until:
            self.footer_label.set_label(self._resting_footer(st).upper())

    def _refresh(self, fresh=False):
        """Ask for a status now (inline when there is no worker); fresh also scans."""
        def done(result):
            if isinstance(result, Exception):
                return
            st, active = result
            GLib.idle_add(self.apply_status, st, active)

        if self.worker is None:
            try:
                done((self.client.status(fresh), self.control.is_active()))
            except Exception:
                pass
            return
        self.worker.submit(
            lambda: (self.client.status(fresh), self.control.is_active()),
            done, kind="status")
        return True

    def _on_restart(self):
        self.control.restart(lambda _code: self._refresh())

    def _on_stop(self):
        self.control.stop(lambda _code: self._refresh())

    def _on_start(self):
        self.control.start(lambda _code: self._refresh())


def list_font_families(widget):
    """Family names Pango sees for widget (bundled fonts register first)."""
    return {fam.get_name() for fam in widget.create_pango_context().list_families()}


def _descendants(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from _descendants(child)
        child = child.get_next_sibling()


def _smoke_checks(win):
    assert win.get_default_size() == (580, 530), win.get_default_size()
    assert win.get_size_request() == (400, 400)
    assert [b.mmw_page for b in win.tab_buttons] == [
        "resources", "modes", "map", "logs", "about"]
    assert [b.get_label().lower() for b in win.tab_buttons[:3]] == [
        "resources", "modes", "map"]              # Modes and Map stay text tabs
    assert all(b.get_label() is None and b.get_tooltip_text()
               for b in win.tab_buttons[3:])      # Logs and About: icons with a name
    assert win.tab_buttons[3].get_ancestor(Gtk.Box) is win.tab_buttons[4].get_ancestor(Gtk.Box)
    assert win.tab_buttons[3].get_parent().get_parent().has_css_class("mmw-titlebar")
    assert win.status_label.get_label().lower() == "waiting"
    assert win.status_label.get_ancestor(Gtk.Box) is win.footer
    assert win.refresh_btn.get_ancestor(ResourcesTab) is win.resources_tab
    for button in win.tab_buttons:
        button.set_active(True)
        assert win.stack.get_visible_child_name() == button.mmw_page
        assert button.get_active()
    win.tab_buttons[0].set_active(True)
    win.service_btn.emit("clicked")                # the footer opens Service
    assert win.stack.get_visible_child_name() == "service"
    assert not any(b.get_active() for b in win.tab_buttons)
    win.service_btn.emit("clicked")                # and the same button leaves it
    assert win.stack.get_visible_child_name() == "resources"
    assert win.tab_buttons[0].get_active()
    print("SMOKE_OK shell", flush=True)
    names = list_font_families(win)
    assert {"Oswald", "Barlow Condensed", "JetBrains Mono"} <= names, sorted(names)
    print("SMOKE_OK fonts", flush=True)


def _smoke_service_tab(win):
    assert isinstance(win.fake_transport, fake.FakeTransport)
    assert isinstance(win.fake_runner, fake.FakeRunner)
    for state in ("active", "closed", "stopped", "outdated"):
        win.fake_transport.state = state
        win.fake_runner.codes["is-active"] = 0 if state != "stopped" else 1
        st = win.client.status()
        if state == "stopped":
            st = win.client.status()  # the second miss stops
        win.apply_status(st, win.control.is_active())
        header = win.status_label.get_label().lower()
        if state == "active":
            assert header == i18n.tr("status_active_game").lower(), header
            assert win.dot.has_css_class("mmw-dot-active")
            game = win.service_tab.game_label.get_label()
            assert game == "MadMax.exe (1234)", game
            assert "car" in win.service_tab.values_label.get_label()
        elif state == "closed":
            assert header == i18n.tr("status_game_closed").lower(), header
            assert win.dot.has_css_class("mmw-dot-idle")
            game = win.service_tab.game_label.get_label()
            assert i18n.tr("service_game_closed") in game, game
            values = win.service_tab.values_label.get_label()
            assert i18n.tr("no_reading") in values, values
        elif state == "stopped":
            assert header == i18n.tr("status_stopped").lower(), header
            assert win.dot.has_css_class("mmw-dot-bad")
            assert not win.service_tab.restart_btn.get_sensitive()
            action = win.service_tab.action_btn
            assert action.get_sensitive(), "Start must work when stopped"
            assert action.get_label().lower() == i18n.tr("service_start").lower()
            seen_calls = len(win.fake_runner.calls)
            action.emit("clicked")
            assert ["systemctl", "--user", "start", "mm-guard.service"] in \
                win.fake_runner.calls[seen_calls:]
        else:
            assert header == i18n.tr("status_outdated").lower(), header
            assert win.dot.has_css_class("mmw-dot-bad")
    win.fake_transport.state = "active"
    win.fake_runner.codes["is-active"] = 0
    seen = len(win.fake_runner.calls)
    win.service_tab.restart_btn.emit("clicked")
    assert ["systemctl", "--user", "restart", "mm-guard.service"] in \
        win.fake_runner.calls[seen:]
    print("SMOKE_OK service-tab", flush=True)


def _smoke_web_panel(win):
    tab, panel = win.service_tab, win.web_panel
    assert panel.state == "off" and not tab.web_qr.get_visible()
    assert tab.web_btn.get_label().lower() == i18n.tr("web_on").lower()
    tab.web_btn.emit("clicked")
    panel.join(3)
    win._refresh_web()
    assert panel.state == "on", panel.state
    assert tab.web_url.get_label() == fake.FakeWebProc.URL, tab.web_url.get_label()
    assert tab.web_qr.get_visible() and tab.web_qr.get_paintable() is not None
    assert tab.web_btn.get_label().lower() == i18n.tr("web_off").lower()
    win._qr_cache = (None, None)
    win._qr = lambda _url: None            # no qrencode: the address stays, the note explains
    win._refresh_web()
    assert not tab.web_qr.get_visible()
    assert tab.web_note.get_label() == i18n.tr("web_no_qr")
    tab.web_btn.emit("clicked")            # off: the child is stopped on a thread
    for _ in range(100):
        if panel.state == "off":
            break
        time.sleep(0.02)
    win._refresh_web()
    assert panel.state == "off" and not tab.web_url.get_visible()
    print("SMOKE_OK web-panel", flush=True)


def _smoke_save(folder):
    """A synthetic save header (slot 3, 2026-12-30 01:24) for the smoke run."""
    os.makedirs(folder)
    plain = bytearray(0x100)
    struct.pack_into("<I", plain, 0x04, saves.MAGIC)
    plain[0x48] = 3
    struct.pack_into("<HBBBB", plain, 0x4C, 2026, 12, 30, 1, 24)
    data = bytes(b ^ saves.KEY[i % len(saves.KEY)] for i, b in enumerate(plain))
    with open(os.path.join(folder, "GameSave03.sav"), "wb") as fh:
        fh.write(data)


def relaunch():
    """Start this program again in the same process, so a new language shows everywhere."""
    argv = list(sys.argv[1:]) if getattr(sys, "frozen", False) else list(sys.argv)
    os.execv(sys.executable, [sys.executable] + argv)


def main(argv=None):
    """Run the window; --smoke checks the shell and exits."""
    args = sys.argv[1:] if argv is None else argv
    smoke = "--smoke" in args
    use_fake = smoke or os.environ.get("MM_WINDOW_FAKE") == "1"
    if smoke:
        sandbox = tempfile.mkdtemp(prefix="mmw-smoke-")
        os.environ["MM_WINDOW_CONFIG"] = os.path.join(sandbox, "window.json")
        os.environ["MM_WINDOW_SAVES"] = os.path.join(sandbox, "saves")
        _smoke_save(os.environ["MM_WINDOW_SAVES"])
    i18n.set_language("en" if smoke else settings.resolve_language(
        os.environ, settings.config_path()))
    fonts.register_fonts(os.path.join(assets_dir(), "fonts"))
    if use_fake:
        transport = fake.FakeTransport(
            os.environ.get("MM_WINDOW_FAKE_STATE", "active"))
        runner = fake.FakeRunner()
        service_client = client_mod.Client(transport)
        worker = None
    else:
        service_client = client_mod.Client()
        runner = client_mod.Runner()
        worker = client_mod.Worker()
    control = client_mod.ServiceControl(runner, worker)
    # a dev preview must not join an installed window of the same application id
    dev = os.environ.get("MM_WINDOW_DEV") == "1"
    flags = (Gio.ApplicationFlags.NON_UNIQUE if smoke or dev
             else Gio.ApplicationFlags.DEFAULT_FLAGS)
    app = Adw.Application(application_id=APP_ID, flags=flags)

    def on_activate(app):
        settings = Gtk.Settings.get_default()
        if settings is not None:
            # Hinting snaps the cap height of small condensed type and
            # flattens glyph tops; the bundled fonts look right unhinted.
            settings.set_property("gtk-xft-hinting", 0)
            settings.set_property("gtk-xft-hintstyle", "hintnone")
            settings.set_property("gtk-hint-font-metrics", False)
        display = Gdk.Display.get_default()
        Gtk.IconTheme.get_for_display(display).add_search_path(
            os.path.join(assets_dir(), "icons"))
        Gtk.Window.set_default_icon_name("mm-guard")
        provider = Gtk.CssProvider()
        provider.load_from_string(theme.build_css())
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if use_fake:
            win = Window(app, service_client, control, worker,
                         web_panel=webpanel.WebPanel(popen=fake.fake_web_popen),
                         qr=lambda _url: fake.PIXEL_PNG)
        else:
            win = Window(app, service_client, control, worker)
        win.present()
        if smoke:
            win.logs_tab.start(fake.FakeLogReader([
                "2026-12-29T14:39:16-03:00 host python3[1]: "
                "14:39:16 mm-fill: water: already full (1000)",
                "2026-12-29T14:39:17-03:00 host python3[1]: "
                "14:39:17 mm-fill: nitro: 3 -> 4",
                "2026-12-29T14:39:18-03:00 host python3[1]: "
                "14:39:18 Traceback (most recent call last)",
                "2026-12-29T14:39:19-03:00 host python3[1]: "
                "14:39:19 nitro: 1.042 -> 4.0",
            ]))
            GLib.idle_add(_finish_smoke, app, win)
        else:
            from mm_window.logs_tab import LogReader
            win.logs_tab.start(LogReader())
            win._refresh()
            GLib.timeout_add(1000, win._refresh)

    def _smoke_logs_tab(win):
        assert win.logs_tab.visible_count() == 4
        win.logs_tab.set_filter("commands")
        assert win.logs_tab.visible_count() == 2
        win.logs_tab.set_filter("errors")
        assert win.logs_tab.visible_count() == 1
        win.logs_tab.set_filter("all")
        print("SMOKE_OK logs-tab", flush=True)

    def _smoke_resources_tab(win):
        win.apply_status(win.client.status(), True)
        tab = win.resources_tab
        tab.fill_btn.emit("clicked")
        for key in ("health", "nitro", "car", "water", "fuel", "ammo"):
            tab.tiles[key].fill_btn.emit("clicked")
        tab.scrap.step_buttons[2].emit("clicked")
        seen = [s for s in win.fake_transport.seen if not s.startswith("status")]
        assert seen == ["all", "health", "nitro", "car",
                        "water", "fuel", "shotgun rifle thunder", "scrap=5000"], seen
        for key in ("water", "fuel"):
            label = tab.tiles[key].value_label.get_label()
            assert label == i18n.tr("no_reading"), (key, label)
        rows = [(a.get_label(), b.get_label())
                for a, b in tab.tiles["ammo"]._ammo_labels]
        assert rows == [("SHOTGUN", "4"), ("RIFLE", "7"),
                        ("THUNDERPOON", "0")], rows
        assert tab.tiles["health"].value_label.get_label() == "80%"
        nitro = tab.tiles["nitro"]
        assert nitro.segments.get_visible() and not nitro.bar.get_visible()
        assert len(nitro.segment_bars) >= 1
        assert not tab.tiles["health"].segments.get_visible()
        assert all(isinstance(t, Gtk.Button) for t in tab.tiles.values())
        clickable = [w for w in _descendants(win)
                     if isinstance(w, (Gtk.Button, Gtk.Switch))]
        assert len(clickable) >= 25, len(clickable)
        wrong = [type(w).__name__ for w in clickable if w.get_sensitive()
                 and (w.get_cursor() is None
                      or w.get_cursor().get_name() != "pointer")]
        assert not wrong, wrong
        reads = [s for s in win.fake_transport.seen]
        before = len(reads)
        win.refresh_btn.emit("clicked")
        after = [s for s in win.fake_transport.seen][before:]
        assert after == ["status=fresh"], after   # a read only: no fill command
        assert win.refresh_btn.get_sensitive()
        tab = win.resources_tab                            # a new game: no vehicle yet
        tab.refresh({"scrap": {"value": 3.0, "max": 999999.0}})
        for key in ("car", "fuel", "nitro"):
            assert not tab.tiles[key].fill_btn.get_sensitive(), key
            assert tab.tiles[key].value_label.get_label() == i18n.tr("tile_locked")
        assert tab.tiles["health"].fill_btn.get_sensitive()
        win.apply_status(win.client.status(), True)         # a car reads again: unlocked
        assert all(tab.tiles[k].fill_btn.get_sensitive() for k in ("car", "fuel", "nitro"))
        print("SMOKE_OK resources-tab", flush=True)

    def _smoke_map_tab(win):
        tab = win.map_tab
        win.apply_status(win.client.status(), True)
        seen = [s for s in win.fake_transport.seen if not s.startswith("status")]
        tab.switches["scarecrow"].set_active(True)
        win.apply_status(win.client.status(), True)
        tab.switches["deathrun"].set_active(True)
        win.apply_status(win.client.status(), True)
        tab.switches["scarecrow"].set_active(False)
        cmds = [s for s in win.fake_transport.seen
                if not s.startswith("status")][len(seen):]
        assert cmds == ["hide=scarecrow", "hide=deathrun,scarecrow",
                        "hide=deathrun"], cmds
        win.fake_transport.modes["hidden"] = []
        before = len(win.fake_transport.seen)
        win.apply_status(win.client.status(), True)
        assert not any(sw.get_active() for sw in tab.switches.values())
        assert not tab.all_switch.get_active()
        tab.all_switch.set_active(True)
        win.apply_status(win.client.status(), True)
        assert all(sw.get_active() for sw in tab.switches.values())
        assert tab.all_switch.get_active()
        tab.all_switch.set_active(False)
        win.apply_status(win.client.status(), True)
        assert not any(sw.get_active() for sw in tab.switches.values())
        before = len(win.fake_transport.seen)
        assert not [s for s in win.fake_transport.seen[before:]
                    if not s.startswith("status")]       # a status never sends a command
        print("SMOKE_OK map-tab", flush=True)

    def _smoke_about_tab(win):
        tab = win.about_tab
        win.apply_status(win.client.status(), True)
        assert win.save_label.get_visible()
        assert win.save_label.get_label() == "SLOT 3 · SAVED 2026-12-30 01:24", win.save_label.get_label()
        want = about.read_version(os.path.dirname(assets_dir()))
        assert tab.version_label.get_label() == want != about.UNKNOWN, want
        assert tab.build_label.get_label() == "76814792:5628a448"
        assert tab.support_label.get_label() == i18n.tr("about_build_supported")
        assert not tab.note.get_visible()
        assert tab.source_link.get_uri() == about.SOURCE_URL
        assert tab.source_link.get_label() == "github.com/nandomoreirame/mm-guard"
        tab.refresh("1:00000001", False)
        assert tab.note.get_visible()
        tab.refresh(None, None)
        assert tab.support_label.get_label() == i18n.tr("about_game_closed")
        assert tab.language_chips["auto"].get_active()      # nothing saved yet
        started = []
        win._relaunch = lambda: started.append(1)
        tab.language_chips["pt_BR"].set_active(True)
        ctx = GLib.MainContext.default()
        while ctx.iteration(False):
            pass
        assert settings.language(settings.config_path()) == "pt_BR"
        assert started == [1], started                      # the window starts again
        tab.language_chips["auto"].set_active(True)
        while ctx.iteration(False):
            pass
        assert settings.language(settings.config_path()) == "auto"
        print("SMOKE_OK about-tab", flush=True)

    def _smoke_modes_tab(win):
        tab = win.modes_tab
        win.apply_status(win.client.status(), True)
        seen = [s for s in win.fake_transport.seen if not s.startswith("status")]
        for key in ("god", "jump", "fury", "harpoon"):
            tab.switches[key].set_active(True)
        win.fake_transport.modes["god"] = False             # god mode would lock the car and health switches
        win.apply_status(win.client.status(), True)
        tab.switches["nitro"].set_active(True)
        win.apply_status(win.client.status(), True)
        tab.switches["car"].set_active(True)
        win.apply_status(win.client.status(), True)
        tab.switches["ammo"].set_active(True)
        win.apply_status(win.client.status(), True)
        tab.switches["fuel"].set_active(True)
        cmds = [s for s in win.fake_transport.seen
                if not s.startswith("status")][len(seen):]
        assert cmds == ["god=on", "jump=on", "fury=on", "harpoon=on", "auto=nitro",
                        "auto=car,nitro",
                        "auto=car,nitro,rifle,shotgun,thunder",
                        "auto=car,fuel,nitro,rifle,shotgun,thunder"], cmds
        assert tab.revealer.get_reveal_child()
        tab.rise_btn.emit("clicked")
        assert "up=10" in [s for s in win.fake_transport.seen
                           if not s.startswith("status")][len(seen):]
        def commands():
            return [s for s in win.fake_transport.seen if not s.startswith("status")]
        before = len(commands())
        win.fake_transport.modes["god"] = False
        win.apply_status(win.client.status(), True)
        assert tab.switches["god"].get_active() is False
        assert len(commands()) == before
        for key in ("heal", "car"):                          # free without god mode
            assert tab.switches[key].get_sensitive(), key
        tab.switches["heal"].set_active(True)
        assert commands()[-1].startswith("auto=") and "heal" in commands()[-1], commands()[-1]
        tab.switches["god"].set_active(True)                 # god mode takes both over
        for key in ("heal", "car"):
            assert not tab.switches[key].get_active() and not tab.switches[key].get_sensitive(), key
        win.fake_transport.modes["god"] = False
        win.apply_status(win.client.status(), True)
        for key in ("heal", "car"):
            assert tab.switches[key].get_sensitive(), key
        print("SMOKE_OK modes-tab", flush=True)

    def _finish_smoke(app, win):
        try:
            _smoke_checks(win)
            _smoke_service_tab(win)
            _smoke_web_panel(win)
            _smoke_logs_tab(win)
            _smoke_resources_tab(win)
            _smoke_modes_tab(win)
            _smoke_map_tab(win)
            _smoke_about_tab(win)
        finally:
            print("WINDOW_OK", flush=True)
            app.quit()
        return False

    app.connect("activate", on_activate)
    return app.run(None)
