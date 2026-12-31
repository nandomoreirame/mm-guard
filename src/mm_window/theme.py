"""Graphite and amber theme tokens, contrast math and generated CSS."""

import os

BONE = "#E9E4D8"
DUST = "#9A968A"
AMBER = "#F2A33A"
RUST = "#E0674F"
BACKGROUND = "#1C1C1B"
SURFACE = "#262624"
FIELD = "#141413"
BORDER = "#3A3935"
ROW_DIVIDER = "#2A2A28"


def _linear(channel):
    """sRGB channel (0-255) to linear light."""
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    """Relative luminance of a #RRGGBB color."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast(fg, bg):
    """WCAG contrast ratio between two #RRGGBB colors."""
    lighter = max(luminance(fg), luminance(bg))
    darker = min(luminance(fg), luminance(bg))
    return (lighter + 0.05) / (darker + 0.05)


def find_texture(assets_dir):
    """Path of texture.png when its license file names a public-domain grant.

    The license file must carry Source:, Author: and License: lines, and the
    license must be exactly CC0-1.0 or Public Domain. Anything else (or no
    texture at all) means None and the background stays solid graphite.
    """
    png = os.path.join(assets_dir, "texture.png")
    lic = os.path.join(assets_dir, "TEXTURE-LICENSE.md")
    if not (os.path.isfile(png) and os.path.isfile(lic)):
        return None
    fields = {}
    with open(lic, encoding="utf-8") as f:
        for line in f.read().splitlines():
            name, _, value = line.partition(":")
            fields[name.strip()] = value.strip()
    if not fields.get("Source") or not fields.get("Author"):
        return None
    if fields.get("License") not in ("CC0-1.0", "Public Domain"):
        return None
    return png


def build_css():
    """Application CSS from the theme tokens. No shadows, 2 px radius."""
    return f"""
.mmw-window {{
    background-color: {BACKGROUND};
    color: {BONE};
}}

/* Header & Tabs */
.mmw-header {{
    background-color: {BACKGROUND};
    padding: 16px 24px 0 24px;
}}
.mmw-titlebar {{
    background-color: {BACKGROUND};
}}
.mmw-title {{
    font-family: "Oswald", sans-serif;
    font-size: 28px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: {BONE};
}}
.mmw-status {{
    font-family: "Oswald", sans-serif;
    font-size: 13px;
    font-weight: 400;
    letter-spacing: 0.12em;
    color: {DUST};
}}
.mmw-dot-active {{ background-color: {AMBER}; border-radius: 9999px; }}
.mmw-dot-idle {{ background-color: {DUST}; border-radius: 9999px; }}
.mmw-dot-bad {{ background-color: {RUST}; border-radius: 9999px; }}

.mmw-tabs {{
    background-color: {BACKGROUND};
    border-bottom: 1px solid {BORDER};
    margin-top: 10px;
}}
button.mmw-tab {{
    background-color: transparent;
    background-image: none;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 2px;
    box-shadow: none;
    padding: 0 0 8px 0;
    min-height: 0;
    min-width: 0;
}}
button.mmw-tab:focus, button.mmw-tab:focus-visible {{
    outline: none;
    outline-width: 0;
    box-shadow: none;
}}
button.mmw-tab:focus-visible label {{
    color: {AMBER};
}}
button.mmw-tab label {{
    padding: 2px 0;
    font-family: "Oswald", sans-serif;
    font-size: 16px;
    font-weight: 500;
    letter-spacing: 0.1em;
    color: {BONE};
}}
button.mmw-tab:hover label {{
    color: {AMBER};
}}
button.mmw-tab:checked {{
    background-color: transparent;
    background-image: none;
    border-bottom: 2px solid {AMBER};
}}
button.mmw-tab:checked label {{
    color: {AMBER};
}}

/* Body & Footer */
.mmw-body {{
    padding: 12px 24px 10px 24px;
}}
.mmw-footer {{
    background-color: {BACKGROUND};
    border-top: 1px solid {BORDER};
    min-height: 44px;
    padding: 0 24px;
}}
.mmw-footer label {{
    font-family: "Oswald", sans-serif;
    font-size: 12px;
    font-weight: 400;
    letter-spacing: 0.12em;
    color: {DUST};
}}

/* Buttons */
button.mmw-primary {{
    background-color: {AMBER};
    background-image: none;
    border: none;
    border-radius: 2px;
    box-shadow: none;
    min-height: 44px;
    padding: 0 16px;
}}
button.mmw-primary label {{
    font-family: "Oswald", sans-serif;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: {BACKGROUND};
}}
button.mmw-primary:hover {{
    background-color: #f5b358;
}}
button.mmw-primary:disabled {{
    opacity: 0.45;
}}

button.mmw-outline {{
    background-color: transparent;
    background-image: none;
    border: 1px solid {AMBER};
    border-radius: 2px;
    box-shadow: none;
    min-height: 40px;
    padding: 0 16px;
}}
button.mmw-outline label {{
    font-family: "Oswald", sans-serif;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.12em;
    color: {AMBER};
}}
button.mmw-step {{
    padding: 0 4px;
    color: {AMBER};
}}
button.mmw-outline:hover {{
    background-color: rgba(242, 163, 58, 0.12);
}}
button.mmw-outline:disabled {{
    opacity: 0.45;
}}

button.mmw-neutral {{
    background-color: transparent;
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    min-height: 40px;
    padding: 0 16px;
}}
button.mmw-neutral label {{
    font-family: "Oswald", sans-serif;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.12em;
    color: {BONE};
}}
button.mmw-neutral:hover {{
    border-color: {DUST};
}}
button.mmw-neutral:disabled {{
    opacity: 0.45;
}}

/* Resource Tiles */
button.mmw-tile {{
    background-color: {SURFACE};
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    outline: none;
    min-width: 0;
    min-height: 0;
    padding: 8px 8px 10px 10px;
}}
button.mmw-tile:hover, button.mmw-tile:focus-visible {{
    border-color: {AMBER};
}}
.mmw-tile-action {{
    color: {AMBER};
}}
.mmw-tile-icon {{
    color: {BONE};
}}
.mmw-tile-name {{
    font-family: "Oswald", sans-serif;
    padding: 3px 0;
    font-size: 13px;
    font-weight: 500;
    letter-spacing: 0.08em;
    color: {DUST};
}}
button.mmw-refresh {{
    background-color: transparent;
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    padding: 0;
    min-width: 24px;
    min-height: 24px;
    color: {AMBER};
}}
button.mmw-refresh:hover, button.mmw-refresh.mmw-on {{
    border-color: {AMBER};
}}
button.mmw-refresh-wide {{
    min-width: 44px;
    min-height: 44px;
    padding: 0 14px;
}}
button.mmw-refresh-wide label {{
    font-family: "Oswald", sans-serif;
    font-size: 14px;
    font-weight: 500;
    letter-spacing: 0.12em;
    color: {AMBER};
}}
button.mmw-tab-icon {{
    color: {BONE};
    padding: 4px 4px 2px 4px;
}}
button.mmw-tab-icon:hover, button.mmw-tab-icon:checked {{
    color: {AMBER};
}}
button.mmw-refresh:disabled {{
    opacity: 0.45;
}}
.mmw-value {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 28px;
    font-weight: 600;
    color: {BONE};
}}
.mmw-ammo-name {{
    font-family: "Oswald", sans-serif;
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.08em;
    padding: 1px 0;
    color: {DUST};
}}
.mmw-ammo-count {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    color: {BONE};
}}
.mmw-value-low {{
    color: {RUST};
}}
.mmw-no-reading {{
    font-family: "Oswald", sans-serif;
    font-size: 13px;
    font-weight: 300;
    letter-spacing: 0.04em;
    color: {DUST};
}}
.mmw-percent {{
    font-family: "Oswald", sans-serif;
    padding: 3px 0;
    font-size: 13px;
    letter-spacing: 0.04em;
    color: {DUST};
}}
progressbar.mmw-bar, progressbar.mmw-bar trough, progressbar.mmw-bar progress {{
    min-width: 0;
}}
progressbar.mmw-bar trough {{
    background-color: {FIELD};
    border-radius: 2px;
    min-height: 4px;
    border: none;
}}
progressbar.mmw-bar progress {{
    background-color: {AMBER};
    border-radius: 2px;
    min-height: 4px;
}}
progressbar.mmw-bar-low progress {{
    background-color: {RUST};
}}

/* Scrap & Numeric Field */
.mmw-label-sm {{
    font-family: "Oswald", sans-serif;
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.12em;
    color: {DUST};
}}
.mmw-scrap-total {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 22px;
    font-weight: 600;
    color: {BONE};
}}
entry.mmw-field, spinbutton.mmw-field {{
    background-color: {FIELD};
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    min-height: 40px;
    min-width: 0;
    color: {AMBER};
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 0 12px;
}}
entry.mmw-field:focus-within {{
    outline: none;
    border-color: {AMBER};
}}
entry.mmw-field text, entry.mmw-field text:focus {{
    background: transparent;
    border: none;
    outline: none;
    box-shadow: none;
    min-height: 0;
}}
spinbutton.mmw-field text {{
    background-color: transparent;
    color: {AMBER};
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 0 8px;
    min-width: 0;
}}
spinbutton.mmw-field button {{
    background-color: transparent;
    background-image: none;
    border: none;
    border-left: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    color: {DUST};
    min-width: 24px;
}}
spinbutton.mmw-field button:hover {{
    color: {AMBER};
}}

/* Modes Tab */
.mmw-mode-section {{
    border-bottom: 1px solid {BORDER};
    padding: 4px 0 6px 0;
}}
.mmw-mode-section-last {{
    border-bottom: none;
}}
.mmw-mode-row {{
    border-bottom: 1px solid {ROW_DIVIDER};
    min-height: 38px;
}}
.mmw-mode-row-last {{
    min-height: 38px;
}}
.mmw-mode-title {{
    font-family: "Oswald", sans-serif;
    font-size: 18px;
    font-weight: 600;
    letter-spacing: 0.1em;
    color: {BONE};
}}
.mmw-mode-title-sm {{
    font-family: "Oswald", sans-serif;
    font-size: 16px;
    font-weight: 500;
    letter-spacing: 0.1em;
    color: {BONE};
}}
.mmw-mode-desc {{
    font-family: "Oswald", sans-serif;
    font-size: 13px;
    font-weight: 300;
    letter-spacing: 0.04em;
    color: {DUST};
}}
switch.mmw-switch {{
    min-width: 44px;
    min-height: 22px;
    background-color: {FIELD};
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 9999px;
    box-shadow: none;
}}
switch.mmw-switch:checked {{
    background-color: {AMBER};
    border-color: {AMBER};
}}
switch.mmw-switch slider {{
    min-width: 16px;
    min-height: 16px;
    margin: 2px;
    background-color: {DUST};
    background-image: none;
    border: none;
    border-radius: 9999px;
    box-shadow: none;
}}
switch.mmw-switch:checked slider {{
    background-color: {BACKGROUND};
}}

/* Service Tab */
.mmw-service-section {{
    border-bottom: 1px solid {BORDER};
    padding-bottom: 14px;
}}
.mmw-service-state {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 24px;
    font-weight: 600;
    color: {BONE};
}}
.mmw-kv-key {{
    font-family: "Oswald", sans-serif;
    font-size: 14px;
    font-weight: 500;
    letter-spacing: 0.1em;
    color: {BONE};
}}
.mmw-kv-val {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    color: {BONE};
}}
.mmw-kv-val-amber {{
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    color: {AMBER};
}}
button.mmw-link, button.mmw-link:hover {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0;
    min-height: 0;
    font-family: "Barlow Condensed", sans-serif;
    font-size: 18px;
    font-weight: 600;
    color: {AMBER};
}}
button.mmw-link:hover label {{
    text-decoration: underline;
}}
button.mmw-link:focus-visible {{
    outline: 2px solid {AMBER};
    outline-offset: 2px;
}}

/* Logs Tab */
button.mmw-chip {{
    background-color: transparent;
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    min-height: 28px;
    padding: 0 12px;
}}
button.mmw-chip label {{
    font-family: "Oswald", sans-serif;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.12em;
    color: {BONE};
}}
button.mmw-chip:checked {{
    border-color: {AMBER};
}}
button.mmw-chip:checked label {{
    color: {AMBER};
}}
button.mmw-copy {{
    background-color: transparent;
    background-image: none;
    border: 1px solid {BORDER};
    border-radius: 2px;
    box-shadow: none;
    min-height: 28px;
    padding: 0 12px;
}}
button.mmw-copy label {{
    font-family: "Oswald", sans-serif;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.12em;
    color: {BONE};
}}
.mmw-log-box {{
    background-color: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 2px;
}}
list.mmw-log, list.mmw-log row {{
    background-color: {FIELD};
    font-family: "JetBrains Mono", monospace;
    font-size: 11px;
    color: {BONE};
    padding: 1px 6px;
}}
.mmw-log-row {{
    background-color: {FIELD};
    font-family: "JetBrains Mono", monospace;
    font-size: 11px;
    color: {BONE};
}}
.mmw-log-time {{
    color: {DUST};
}}
.mmw-log-error {{
    color: {RUST};
}}
.mmw-log-command {{
    color: {AMBER};
}}

*:focus:focus-visible {{
    outline: 2px solid {AMBER};
    outline-offset: 1px;
}}
"""
