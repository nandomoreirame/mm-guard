"""About tab: app version, license and whether the game build is verified."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from mm_window import about, i18n, settings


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

    def __init__(self, version, language="auto", on_language=None):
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
        row, author_label = _row("about_author", "mmw-kv-val")
        author_label.set_label(about.AUTHOR)
        info.append(row)
        row, link_slot = _row("about_source", "mmw-kv-val")
        row.remove(link_slot)
        self.source_link = Gtk.LinkButton.new_with_label(about.SOURCE_URL, about.link_text(about.SOURCE_URL))
        self.source_link.add_css_class("mmw-link")
        self.source_link.set_tooltip_text(about.SOURCE_URL)
        row.append(self.source_link)
        info.append(row)
        self.append(info)

        lang = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lang.add_css_class("mmw-service-section")
        lang_title = Gtk.Label(label=i18n.tr("about_language").upper(), xalign=0)
        lang_title.set_hexpand(True)
        lang_title.add_css_class("mmw-kv-key")
        lang.append(lang_title)
        self._on_language = on_language
        self._syncing = True
        self.language_chips = {}
        group = None
        for code in settings.LANGUAGES:
            chip = Gtk.ToggleButton(label=i18n.tr(f"lang_{code}").upper())
            chip.add_css_class("mmw-chip")
            if group is None:
                group = chip
            else:
                chip.set_group(group)
            chip.connect("toggled", self._on_chip, code)
            lang.append(chip)
            self.language_chips[code] = chip
        self.language_chips[language].set_active(True)
        self._syncing = False
        self.append(lang)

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

    def _on_chip(self, chip, code):
        if chip.get_active() and not self._syncing and self._on_language:
            self._on_language(code)
