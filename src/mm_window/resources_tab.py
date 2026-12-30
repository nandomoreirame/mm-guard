"""Resources tab: Fill all, six reload tiles and the scrap row."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango

from mm_window import i18n, views


ICONS = {"health": "mmw-heart-symbolic", "nitro": "mmw-bolt-symbolic",
         "car": "mmw-wrench-symbolic", "water": "mmw-drop-symbolic",
         "fuel": "mmw-fuel-symbolic", "ammo": "mmw-target-symbolic"}


class Tile(Gtk.Button):
    """One resource card: the whole card fills the item when clicked."""

    def __init__(self, key, on_reload):
        super().__init__()
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.set_child(inner)
        self.fill_btn = self   # the card itself is the click target
        self.key = key
        self._enabled, self._locked = True, False
        self.set_vexpand(True)
        self.add_css_class("mmw-tile")
        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        icon = Gtk.Image.new_from_icon_name(ICONS[key])
        icon.set_pixel_size(16)
        icon.add_css_class("mmw-tile-icon")
        head.append(icon)
        name = Gtk.Label(label=i18n.tr(f"tile_{key}").upper(), xalign=0)
        name.set_hexpand(True)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        name.add_css_class("mmw-tile-name")
        head.append(name)
        action = Gtk.Box()
        action.set_halign(Gtk.Align.END)
        action.set_valign(Gtk.Align.START)
        action.add_css_class("mmw-tile-action")
        fill_icon = Gtk.Image.new_from_icon_name("mmw-plus-symbolic")
        fill_icon.set_pixel_size(12)
        action.append(fill_icon)
        head.append(action)
        self.update_property(
            [Gtk.AccessibleProperty.LABEL],
            [i18n.tr("fill_item", name=i18n.tr(f"tile_{key}"))])
        self.connect("clicked", lambda _b: on_reload(key))
        inner.append(head)
        val_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        val_row.set_vexpand(True)
        val_row.set_valign(Gtk.Align.END)
        self.value_label = Gtk.Label(label="", xalign=0)
        self.value_label.set_hexpand(True)
        self.value_label.add_css_class("mmw-value")
        val_row.append(self.value_label)
        inner.append(val_row)
        self.ammo_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                 spacing=2)
        self.ammo_rows.set_vexpand(True)
        self.ammo_rows.set_valign(Gtk.Align.END)
        self.ammo_rows.set_visible(False)
        self._ammo_labels = []
        self._ammo_boxes = []
        for _ in views.AMMO_ORDER:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            name_label = Gtk.Label(label="", xalign=0)
            name_label.set_hexpand(True)
            name_label.set_ellipsize(Pango.EllipsizeMode.END)
            name_label.add_css_class("mmw-ammo-name")
            count_label = Gtk.Label(label="", xalign=1)
            count_label.add_css_class("mmw-ammo-count")
            row.append(name_label)
            row.append(count_label)
            self.ammo_rows.append(row)
            self._ammo_labels.append((name_label, count_label))
            self._ammo_boxes.append(row)
        inner.append(self.ammo_rows)
        self.bar = Gtk.ProgressBar()
        self.bar.set_show_text(False)
        self.bar.add_css_class("mmw-bar")
        inner.append(self.bar)
        # nitro only: one small bar per charge instead of the single bar
        self.segments = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                spacing=4)
        self.segments.set_homogeneous(True)
        self.segments.set_visible(False)
        self.segment_bars = []
        inner.append(self.segments)

    def refresh_from(self, tile):
        """Update percent (or the ammo rows) and the bar without rebuilding."""
        self._locked = bool(tile.get("locked"))
        self._update_sensitive()
        if self._locked:
            self.ammo_rows.set_visible(False)
            self.value_label.get_parent().set_visible(True)
            self.value_label.set_label(i18n.tr("tile_locked"))
            self.value_label.remove_css_class("mmw-value")
            self.value_label.remove_css_class("mmw-value-low")
            self.value_label.add_css_class("mmw-no-reading")
            self.bar.set_visible(False)
            self._set_segments(None, False)
            self._set_bar(0, False)
            return
        if tile.get("plain", False):
            self._refresh_ammo(tile)
            return
        self.ammo_rows.set_visible(False)
        self.value_label.get_parent().set_visible(True)
        if not tile["reading"]:
            self.value_label.set_label(i18n.tr("no_reading"))
            self.value_label.remove_css_class("mmw-value")
            self.value_label.remove_css_class("mmw-value-low")
            self.value_label.add_css_class("mmw-no-reading")
            self.bar.set_visible(False)
            self._set_segments(None, False)
            self._set_bar(0, False)
            return
        self.value_label.remove_css_class("mmw-no-reading")
        self.value_label.add_css_class("mmw-value")
        self.value_label.set_label(tile["text"])
        segments = tile.get("segments")
        self.bar.set_visible(segments is None)
        self._set_segments(segments, tile["low"])
        if tile["low"]:
            self.value_label.add_css_class("mmw-value-low")
        else:
            self.value_label.remove_css_class("mmw-value-low")
        if segments is None:
            self._set_bar(tile["bar"] / 100, tile["low"])

    def _set_segments(self, fractions, low):
        """Show one bar per charge (rebuilt only when the count changes)."""
        self.segments.set_visible(bool(fractions))
        if not fractions:
            return
        while len(self.segment_bars) > len(fractions):
            self.segments.remove(self.segment_bars.pop())
        while len(self.segment_bars) < len(fractions):
            bar = Gtk.ProgressBar()
            bar.set_show_text(False)
            bar.add_css_class("mmw-bar")
            bar.set_hexpand(True)
            self.segments.append(bar)
            self.segment_bars.append(bar)
        for bar, fraction in zip(self.segment_bars, fractions):
            bar.set_fraction(fraction)
            if low:
                bar.add_css_class("mmw-bar-low")
            else:
                bar.remove_css_class("mmw-bar-low")

    def _refresh_ammo(self, tile):
        """One row per weapon: name left, the count right; no bar."""
        self.bar.set_visible(False)
        if not tile["reading"]:
            self.ammo_rows.set_visible(False)
            parent = self.value_label.get_parent()
            parent.set_visible(True)
            self.value_label.set_label(i18n.tr("no_reading"))
            self.value_label.remove_css_class("mmw-value")
            self.value_label.add_css_class("mmw-no-reading")
            return
        self.value_label.get_parent().set_visible(False)
        self.ammo_rows.set_visible(True)
        for index, box in enumerate(self._ammo_boxes):
            box.set_visible(index < len(tile["rows"]))
        for (name_label, count_label), (name, count) in zip(
                self._ammo_labels, tile["rows"]):
            name_label.set_label(name.upper())
            count_label.set_label(count)

    def _set_bar(self, fraction, low):
        if low:
            self.bar.add_css_class("mmw-bar-low")
        else:
            self.bar.remove_css_class("mmw-bar-low")
        settings = Gtk.Settings.get_default()
        if settings is None or not settings.get_property("gtk-enable-animations"):
            self.bar.set_fraction(fraction)
            return
        start, step = self.bar.get_fraction(), [0]

        def tick():
            step[0] += 1
            self.bar.set_fraction(start + (fraction - start) * step[0] / 5)
            return step[0] < 5

        GLib.timeout_add(40, tick)

    def set_enabled(self, enabled):
        """Enable or disable the reload button."""
        self._enabled = enabled
        self._update_sensitive()

    def _update_sensitive(self):
        """A locked card (no vehicle yet) never fills, whatever the service state."""
        self.fill_btn.set_sensitive(self._enabled and not self._locked)


class ScrapRow(Gtk.Box):
    """Scrap total with fixed-amount Add buttons."""

    def __init__(self, on_add):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        left.set_size_request(84, -1)
        title = Gtk.Label(label=i18n.tr("scrap_title").upper(), xalign=0)
        title.add_css_class("mmw-label-sm")
        left.append(title)
        self.total_label = Gtk.Label(label="", xalign=0)
        self.total_label.add_css_class("mmw-scrap-total")
        left.append(self.total_label)
        self.append(left)
        steps = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        steps.set_hexpand(True)
        steps.set_homogeneous(True)
        steps.set_valign(Gtk.Align.CENTER)
        self.step_buttons = []
        for amount in views.SCRAP_STEPS:
            button = Gtk.Button()
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                              spacing=5)
            content.set_halign(Gtk.Align.CENTER)
            content.append(Gtk.Label(label=views.scrap_step_label(amount)))
            gear = Gtk.Image.new_from_icon_name("mmw-gear-symbolic")
            gear.set_pixel_size(14)
            content.append(gear)
            button.set_child(content)
            button.add_css_class("mmw-outline")
            button.add_css_class("mmw-step")
            button.update_property(
                [Gtk.AccessibleProperty.LABEL],
                [i18n.tr("scrap_add_label", amount=f"{amount:,}")])
            button.connect("clicked", lambda _b, a=amount: on_add(str(a)))
            steps.append(button)
            self.step_buttons.append(button)
        self.append(steps)

    def refresh(self, values):
        """Show the scrap total or No reading."""
        found = values.get("scrap")
        total = f"{found['value']:.0f}" if found else i18n.tr("no_reading")
        self.total_label.set_label(total)

    def set_enabled(self, enabled):
        """Enable or disable the Add buttons."""
        for button in self.step_buttons:
            button.set_sensitive(enabled)


class ResourcesTab(Gtk.Box):
    """Fill all, a 2x3 tile grid and the scrap row."""

    def __init__(self, on_command, on_refresh=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add_css_class("mmw-body")
        self._on_command = on_command
        self._ammo = {}                      # the weapons the service reports as owned
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.fill_btn = Gtk.Button(label=i18n.tr("fill_all").upper())
        self.fill_btn.add_css_class("mmw-primary")
        self.fill_btn.set_hexpand(True)
        self.fill_btn.connect("clicked", lambda _b: on_command("all"))
        top.append(self.fill_btn)
        # reads the game again; never sends a fill command, so it stays enabled
        self.refresh_btn = Gtk.Button()
        self.refresh_btn.add_css_class("mmw-refresh")
        self.refresh_btn.add_css_class("mmw-refresh-wide")
        icon = Gtk.Image.new_from_icon_name("view-refresh-symbolic")
        icon.set_pixel_size(18)
        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        content.set_halign(Gtk.Align.CENTER)
        content.append(icon)
        content.append(Gtk.Label(label=i18n.tr("refresh_button").upper()))
        self.refresh_btn.set_child(content)
        self.refresh_btn.update_property(
            [Gtk.AccessibleProperty.LABEL], [i18n.tr("refresh_label")])
        self.refresh_btn.set_tooltip_text(i18n.tr("refresh_label"))
        if on_refresh is not None:
            self.refresh_btn.connect("clicked", lambda _b: on_refresh())
        top.append(self.refresh_btn)
        self.append(top)
        grid = Gtk.Grid(column_homogeneous=True, row_homogeneous=True,
                        row_spacing=8, column_spacing=8)
        grid.set_vexpand(True)
        self.tiles = {}
        for index, key in enumerate(views.TILE_ORDER):
            tile = Tile(key, lambda k, _b=None: on_command(
                views.command_for(k, self._ammo)))
            self.tiles[key] = tile
            grid.attach(tile, index % 3, index // 3, 1, 1)
        self.append(grid)
        self.scrap = ScrapRow(
            lambda amount: on_command(views.scrap_command(amount)))
        self.append(self.scrap)

    def refresh(self, values):
        """Update tiles and scrap total from one status payload."""
        self._ammo = values.get("ammo") or {}
        for tile in views.resource_tiles(values):
            self.tiles[tile["key"]].refresh_from(tile)
        self.scrap.refresh(values)

    def set_enabled(self, enabled):
        """Enable or disable every action on the tab."""
        self.fill_btn.set_sensitive(enabled)
        for tile in self.tiles.values():
            tile.set_enabled(enabled)
        self.scrap.set_enabled(enabled)
