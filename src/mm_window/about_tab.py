"""About tab: app version, license and whether the game build is verified."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from mm_window import about, i18n


def _row(key_label, value_class):
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    key = Gtk.Label(label=i18n.tr(key_label).upper(), xalign=0)
    key.set_hexpand(True)
    key.add_css_class("mmw-kv-key")
    row.append(key)
    value = Gtk.Label(xalign=1)
    value.add_css_class(value_class)
    row.append(value)
    return row, value


class AboutTab(Gtk.Box):
    """Version, license, game build and a note for unverified builds."""

    def __init__(self, version):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.add_css_class("mmw-body")
        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        head.add_css_class("mmw-service-section")
        name = Gtk.Label(label="MM-GUARD", xalign=0)
        name.add_css_class("mmw-service-state")
        head.append(name)
        blurb = Gtk.Label(label=i18n.tr("about_blurb"), xalign=0)
        blurb.set_wrap(True)
        blurb.add_css_class("mmw-mode-desc")
        head.append(blurb)
        self.append(head)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info.add_css_class("mmw-service-section")
        row, self.version_label = _row("about_version", "mmw-kv-val-amber")
        self.version_label.set_label(version)
        info.append(row)
        row, license_label = _row("about_license", "mmw-kv-val")
        license_label.set_label("MIT")
        info.append(row)
        self.append(info)

        game = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        row, self.build_label = _row("about_game_build", "mmw-kv-val")
        game.append(row)
        row, self.support_label = _row("about_game_support", "mmw-kv-val-amber")
        game.append(row)
        self.note = Gtk.Label(label=i18n.tr("about_unsupported_note"), xalign=0)
        self.note.set_wrap(True)
        self.note.add_css_class("mmw-mode-desc")
        self.note.set_visible(False)
        game.append(self.note)
        self.append(game)
        self.refresh(None, None)

    def refresh(self, build, supported):
        """Show the game build id and its support state."""
        self.build_label.set_label(build or "-")
        self.support_label.set_label(
            i18n.tr(about.support_key(build, supported)))
        self.note.set_visible(build is not None and not supported)
