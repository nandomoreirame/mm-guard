"""Logs tab: live journal panel with filters and Copy."""

import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

from mm_window import i18n, logs

FILTERS = ("all", "commands", "errors")


class LogReader:
    """journalctl follower on a thread, one callback per line."""

    def __init__(self):
        self._proc = None
        self._thread = None
        self._stop = threading.Event()

    def start(self, callback):
        """Follow the user unit journal and call back for every line."""
        self._proc = subprocess.Popen(
            ["journalctl", "--user", "-u", "mm-guard.service",
             "-o", "short-iso", "-n", "300", "-f", "--no-pager"],
            stdout=subprocess.PIPE, text=True)
        self._thread = threading.Thread(
            target=self._run, args=(callback,), daemon=True)
        self._thread.start()

    def _run(self, callback):
        for line in self._proc.stdout:
            if self._stop.is_set():
                break
            GLib.idle_add(callback, line)
        self._proc.wait()

    def stop(self):
        """Terminate journalctl so no process is left behind."""
        self._stop.set()
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
        if self._thread is not None:
            self._thread.join(timeout=10)


class LogsTab(Gtk.Box):
    """Filterable live log panel reading newest-first from a reader."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("mmw-body")
        self._buffer = logs.LogBuffer()
        self._rows = []
        self._filter = "all"
        self._reader = None
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.filter_buttons = {}
        group = None
        for which in FILTERS:
            button = Gtk.ToggleButton(
                label=i18n.tr(f"filter_{which}").upper())
            button.add_css_class("mmw-chip")
            if group is None:
                group = button
            else:
                button.set_group(group)
            button.connect("toggled", self._on_filter, which)
            bar.append(button)
            self.filter_buttons[which] = button
        self.filter_buttons["all"].set_active(True)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        bar.append(spacer)
        self.copy_btn = Gtk.Button(label=i18n.tr("logs_copy").upper())
        self.copy_btn.add_css_class("mmw-copy")
        self.copy_btn.connect("clicked", self._on_copy)
        bar.append(self.copy_btn)
        self.append(bar)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.add_css_class("mmw-log-box")
        self._list = Gtk.ListBox()
        self._list.set_selection_mode(Gtk.SelectionMode.NONE)
        self._list.add_css_class("mmw-log")
        scrolled.set_child(self._list)
        self.append(scrolled)

    def start(self, reader):
        """Feed raw journal lines from reader into the panel."""
        self._reader = reader
        reader.start(self._on_line)

    def stop(self):
        """Stop the reader (also kills the journalctl process)."""
        if self._reader is not None:
            self._reader.stop()

    def set_filter(self, which):
        """Show one filter without restarting the reader."""
        self._filter = which
        button = self.filter_buttons[which]
        if not button.get_active():
            button.set_active(True)
        for entry, row in self._rows:
            row.set_visible(which == "all" or entry[2] == (
                "command" if which == "commands" else "error"))

    def visible_count(self):
        """Rows currently shown."""
        return sum(1 for _entry, row in self._rows if row.get_visible())

    def _on_filter(self, button, which):
        if button.get_active():
            self.set_filter(which)

    def _on_line(self, line):
        entry = logs.parse_line(line)
        self._buffer.add(entry)
        row = self._build_row(entry)
        self._list.prepend(row)
        self._rows.insert(0, (entry, row))
        if len(self._rows) > logs.MAX_LINES:
            _entry, old = self._rows.pop()
            self._list.remove(old)
        row.set_visible(self._filter == "all" or entry[2] == (
            "command" if self._filter == "commands" else "error"))

    def _build_row(self, entry):
        when, message, kind = entry
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.add_css_class("mmw-log-row")
        time_label = Gtk.Label(label=when, xalign=0)
        time_label.set_size_request(56, -1)
        time_label.set_valign(Gtk.Align.START)
        time_label.add_css_class("mmw-log-time")
        row.append(time_label)
        message_label = Gtk.Label(label=message, xalign=0)
        message_label.set_wrap(True)
        message_label.set_hexpand(True)
        if kind == "command":
            message_label.add_css_class("mmw-log-command")
        elif kind == "error":
            message_label.add_css_class("mmw-log-error")
        row.append(message_label)
        return row

    def _on_copy(self, _button):
        text = logs.copy_text(
            [entry for entry, row in self._rows if row.get_visible()])
        self.get_display().get_clipboard().set(text)
