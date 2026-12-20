---
title: Chauvet Two-Layer Semantic Theme Schema
category: [conventions, schema]
status: active
---

# Two-Layer Theme Schema

Chauvet separates **raw color palettes** from **semantic UI/desktop role maps**:

1. **Layer 1 — Raw Palette (`src/rgbtab/*.rgb.tsv`):** Named sRGB swatches (`RGBSwatch` / `SwatchSet`) with no UI role assumptions.
2. **Layer 2 — Semantic & Target Maps (`src/yrgb/theme-*.srgb.yaml`):** `user-conf-ymap` (`uc-ymap`) documents linking a source palette to 16 canonical semantic tokens for both `light` and `dark` polarities, plus optional app-specific target maps (`i3wm_bar`, `i3wm_client`, `dmenu`, etc.).

## File Structure (`theme-*.srgb.yaml`)

```yaml
profile: srgb-hex-names
metadata:
  id: nord
  name: Nord
  version: 2.0.0
  author: Arctic Ice Studio (nordtheme.com)
  description: An arctic, north-bluish color theme
  defaultPolarity: dark            # 'light' | 'dark'
  palette: ../rgbtab/Nord.rgb.tsv  # relative path to Layer 1 palette
colors:
  Nord:                            # MUST be an integer-keyed mapping for uc-ymap
    0: 2E3440 nord0
    ...
maps:
  semantic_dark:
    bg: "#{0}"
    ...
  semantic_light:
    bg: "#{6}"
    ...
```

> **Note on `colors:` keys:** Always use integer keys (`0:`, `1:`, ...) rather than YAML lists (`- ...`) so `uc-ymap`'s `YqRgbHexThemeResolver` never misinterprets hex codes starting with `0` (such as `002B36` or `000000`) as list index prefixes.

## Canonical Semantic Tokens (`SEMANTIC_TOKENS`)

Every theme defines all 16 tokens in both `maps.semantic_dark` and `maps.semantic_light`:

| Token | Role |
| --- | --- |
| `bg` | Outer viewport / backdrop surface |
| `bg.alt` | Secondary / alternating row / code surface |
| `paper` | Primary document / card surface |
| `panel` | Elevated chrome / header / popover surface |
| `border` | Hairline border and divider |
| `border.strong` | Emphasized border and active rule |
| `fg` | Primary body text |
| `fg.strong` | Headings and high-emphasis text |
| `fg.muted` | Captions, metadata, and secondary labels |
| `accent` | Primary brand / active highlight |
| `link` | Hyperlink ink |
| `link.visited` | Visited link / relation pill ink |
| `ok` | Success / done / pass indicator |
| `warn` | Warning / hold indicator |
| `err` | Error / critical / urgent indicator |
| `info` | Informational / secondary highlight |

## CLI Usage

```bash
# Inspect expanded light + dark semantic tokens and WCAG paper contrast
chauvet-tk theme show src/yrgb/theme-BunsenLabs-boron.srgb.yaml

# Validate schema completeness, palette link, and WCAG AA (4.5+) fg/fg.strong contrast
chauvet-tk theme validate src/yrgb/theme-*.srgb.yaml

# Export one polarity as CSS custom properties or any swatch format
chauvet-tk theme convert src/yrgb/theme-Solarized.srgb.yaml - --polarity light --format css

# Expand directly via user-conf-ymap
uc-ymap merge src/yrgb/theme-Nord.srgb.yaml semantic_dark
```

## Web App Bundle Export (`chauvet-tk export`)

Export all validated semantic themes into a single CSS custom-property stylesheet (`html[data-palette="<id>"]`, `@media (prefers-color-scheme: dark)`, and `html[data-palette="<id>"][data-theme="dark"]`) plus a JSON manifest of tokens and realm accent palettes:

```bash
chauvet-tk export css src/yrgb/theme-*.srgb.yaml \
  -o /src/local/doc-atlas+dev+current/src/py/doc_atlas/templates/chauvet_themes.css

chauvet-tk export json src/yrgb/theme-*.srgb.yaml \
  -o /src/local/doc-atlas+dev+current/src/py/doc_atlas/themes.json
```

Sibling local web UIs (`doc-atlas`, `atlas-simmap`, `x-dashboard-5126`, `nice-plan`) can consume the same generated CSS variables (`--bg`, `--bg-alt`, `--paper`, `--panel`, `--border`, `--border-strong`, `--fg`, `--fg-strong`, `--fg-muted`, `--text`, `--ink`, `--muted`, `--accent`, `--link`, `--ok`, `--warn`, `--err`, `--info`) by setting `data-palette="<id>"` and `data-theme="light"|"dark"` on `<html>`.

## Host Desktop Export (`chauvet-tk export desktop`)

Generate coordinated host X11 / i3wm / dmenu / tmux theme files from any `theme-*.srgb.yaml`:

```bash
chauvet-tk export desktop src/yrgb/theme-BunsenLabs-boron.srgb.yaml \
  -o /src/local/conf-mpe+current/etc/chauvet/bl-boron
```

Each bundle writes 5 files:
- `palette.xdef` — X11 `#define` palette derived from Layer 1 `rgbtab`
- `Xresources.theme` — `Color0..Color15`, `i3wm.color00..20`, `i3-nice-gui`, `xmenu`, and `xosview` resources
- `i3-colors.conf` — `client.*` window rules + `$i3wm_*` variables
- `dmenu.sh` — `DMENU_NB`/`NF`/`SB`/`SF` and `DMENU_COLOR_ARGS`
- `tmux-colors.conf` — truecolor tmux status/pane/window styling

Use `--target xresources|i3|dmenu|tmux` and `--polarity light|dark` to render a single target to stdout or a file.


