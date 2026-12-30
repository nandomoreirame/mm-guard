---
version: alpha
status: draft # /design document sets final after extracting the built system
name: mm-guard Wasteland
description: A dark graphite and amber panel with condensed type, inspired by the game's pause menu without using its art.
colors:
  primary: "#F2A33A"
  secondary: "#E9E4D8"
  tertiary: "#E0674F"
  neutral: "#9A968A"
  background: "#1C1C1B"
  surface: "#262624"
  border: "#3A3935"
  foreground: "#E9E4D8"
  muted-foreground: "#9A968A"
  success: "#F2A33A"
  warning: "#F2A33A"
  destructive: "#E0674F"
typography:
  display:
    fontFamily: Oswald
    fontSize: 28px
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: 0.06em
  headline-md:
    fontFamily: Oswald
    fontSize: 18px
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: 0.1em
  body-md:
    fontFamily: Oswald
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.4
  label-sm:
    fontFamily: Oswald
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: 0.12em
  value:
    fontFamily: Barlow Condensed
    fontSize: 28px
    fontWeight: 600
    lineHeight: 1
  mono:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: 400
    lineHeight: 1.55
rounded:
  sm: 2px
  md: 2px
  lg: 2px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.background}"
    typography: "{typography.headline-md}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm}"
  button-outline:
    backgroundColor: "{colors.background}"
    textColor: "{colors.primary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm}"
  tile-resource:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.foreground}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.md}"
    padding: "{spacing.sm}"
---

# mm-guard - Design

## Overview

A square, floating window of 480 by 480 px that recalls the game's pause menu: a graphite background, bone-colored text, an amber highlight and condensed uppercase type. The tone is dense and direct, like an instrument panel, with no decorative cards and no glow. It is a single dark theme; there is no light theme.

Using the game's screenshots and art was ruled out (Warner Bros. rights). The Terminal Noir theme of the author's other personal projects was also ruled out: the author explicitly asked for this interface to recall the game, so the palette comes from the game's Workshop and Legend screens and is recorded here as an exception.

**References:** the game's pause menu: the amber underline on the active tab, the condensed uppercase and the thin attribute bars.

## Colors

The palette comes from one scene: a car's instrument panel at night in the desert, with burnt metal and dust.

- **Primary (#F2A33A):** amber. Active tab, main action, switch on, highlighted value and the status dot. Reserved for action and state, never decoration.
- **Secondary (#E9E4D8):** bone. Main text and title.
- **Tertiary (#E0674F):** light rust. Error and low value, in text and bars.
- **Neutral (#9A968A):** dust. Labels, secondary text and the log timestamp.
- **Background (#1C1C1B)** and **Surface (#262624):** graphite. The window background and the plate of the blocks. The input field and the log panel use `#141413`, one step darker than the background.
- **Border (#3A3935):** a 1 px line between areas.

Minimum contrast is 4.5:1 for normal text and 3:1 for large text and icons. No information is conveyed by color alone: a low value also shows as a number.

### Named Rules

- The draft's rust (`#C2452D`) fails contrast on small text over graphite (about 3:1). Error text uses `#E0674F` (about 5:1). The dark rust is only valid on bars and borders.
- Amber never appears as the background of long text; the amber button carries graphite text.
- The off state uses `#141413` with a `#3A3935` border and a dust-colored knob.

## Typography

- **Oswald** (condensed, uppercase, open tracking) for title, tabs, labels and buttons. It recalls the game menu's condensed face without copying it.
- **Barlow Condensed** for the big numbers (health, nitro, scrap, the slot table).
- **JetBrains Mono** only for the log panel.

All three are open fonts (OFL). The font of the game's title is a custom logotype and is not used.

Running text stays between 45 and 75 characters per line; the window only has short labels and a description of up to two lines.

### Named Rules

- Tracking of 0.06 to 0.12 on small uppercase; never below -0.04em.
- Sizes: 11, 12, 13, 14, 16, 18, 22 and 28 px. Nothing outside that list.
- Numeric values in Barlow Condensed 600, with tabular figures where there is a column.

## Layout

A 580 px wide window with a fixed width, whose height follows the tallest page. A fixed structure in four bands: header (title and status), tabs, body and a 44 px footer. Side margin of 24 px. Spacing rhythm of 4, 8, 12, 16 and 24 px.

No horizontal scroll. The body is a single column; the Resources tab uses a grid of three equal columns of 138 px, and the Map and Modes tabs are a list of rows, each with a label, a hint and a switch.

Navigation is by tabs at the top (Resources, Modes, Map); Logs and About are icons at the top right, and Service opens from the footer button. The active tab carries a 2 px amber underline. The main task sits on the first tab.

## Elevation & Depth

No shadows. Hierarchy comes from luminance steps (background, plate and input field) and a 1 px line between areas. On a dark theme, a border reads better than a shadow.

### Named Rules

- One elevation mechanism per surface: a 1 px border **or** a color step, never a shadow on top of both.
- No glow, no gradient and no blur as decoration.

## Shapes

A 2 px radius on everything (blocks, buttons, fields); only the switches and the status dot are fully rounded. 1 px borders; 2 px only on the active tab's underline.

Icons from the Lucide library, 14 to 20 px, stroke 1.75 to 2 px, in bone or amber. Never emoji and never a hand-drawn icon.

## Components

Base: GTK4 and libadwaita with custom CSS. No shadcn and no web library.

- **Primary button:** amber background, graphite text, 44 px high, full width ("Fill all").
- **Outline button:** a 1 px amber border, amber text; secondary actions (Add, Rise, Refresh).
- **Neutral button:** a `#3A3935` border, bone text (Stop, Reinstall, Copy).
- **Reload button:** 24 by 24 px, a `#3A3935` border, an amber reload icon, with an accessible name per item.
- **Resource block:** a `#262624` plate, a header with icon, label and reload button, a large value and a 4 px bar.
- **Switch:** 44 by 22 px, on in amber with a graphite knob, off in `#141413` with a dust knob.
- **Numeric field:** a `#141413` background, a `#3A3935` border, an amber value aligned right.
- **Log panel:** `#141413`, JetBrains Mono 11 px, timestamp in dust, errors in light rust, commands in amber.

Every interactive component has `default`, `hover`, `focus-visible`, `active` and `disabled`. Screens with data have `loading`, `empty` (for example "Game closed" and "No reading"), `error` and `success`.

### Motion

A single moment: when a value updates, the bar changes in 200 ms with ease-out. Everything honors `prefers-reduced-motion`, with an instant swap as the static path.

## Do's and Don'ts

- Do keep a visible amber focus ring on every interactive element.
- Do give every field a label and every icon-only control an accessible name.
- Do keep touch targets at 32 px or more on the reload buttons and 40 px on the others.
- Don't use a value that is not a token.
- Don't use game art, screenshots or the game's title font.
- Don't show an invented number: where there is no reading, the text is "No reading".
- Don't use error text in `#C2452D`; use `#E0674F`.
