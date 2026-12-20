# Chauvet

An earthy/mossy color theme with bright orange and blue accents, together with `chauvettk` (`chauvet-tk`) — a Python toolkit and palette repository for working with color sets across X11, terminal emulators, window managers, and web UIs.

Named after the [Chauvet Cave](https://en.wikipedia.org/wiki/Chauvet_Cave) paintings of red ochre and charcoal on pale limestone.

## Fonts

Chauvet manages **color palettes and semantic themes only** — font configuration, sizing, and fallback chains are left to your host setup (`fontconfig`, `Xresources`, `rofi`, `conky`, etc.).

- **Recommended monospace:** [Iosevka](https://github.com/be5invis/Iosevka) (especially `Iosevka Term` or custom parameterized builds for compact, tall terminal/launcher layouts).
- **Statusline & icon glyphs:** Vim/Airline, Tmux, and bar configs that use rounded/slanted separators or UI icons expect a font patched with [Powerline Extra Symbols](https://github.com/ryanoasis/powerline-extra-symbols) and/or [Nerd Fonts](https://www.nerdfonts.com/) (see the [`ryanoasis/nerd-fonts`](https://github.com/ryanoasis/nerd-fonts) releases or `font-patcher` for Material/Devicons/Powerline glyphs).

## Repository Layout

- `src/rgbtab/*.rgb.tsv` — Canonical palette sources in Chauvet extended `rgb.txt` TSV format (`R G B`, name, hex, optional xterm index, note) with `@` metadata envelopes.
- `src/yrgb/*.srgb.yaml` — YAML color sets and semantic app role maps (`i3wm`, `dmenu`, `xresources`) for `user-conf-ymap` (`uc-ymap`).
- `tool/py/chauvettk/` — Python package and `chauvet-tk` CLI (`RGBSwatch`, `SwatchSet`, `rgbtxt` / `rgbtsv` / `json` I/O).
- `tool/py/tests/` — Pytest suite for `chauvettk` and `src/rgbtab/` palettes.
- `doc/` — Format specs, project conventions, palette manifest, and development notes.
- `TODO.txt` — Active task tracker.
- `chauvet-vim/`, `chauvet-tmux/`, `default.do`, `.build-select.sh` — Editor/tmux submodules and legacy `redo` build plumbing (see [DEV_NOTES](doc/DEV_NOTES.md)).

## Palettes (`src/rgbtab/`)

| Palette | File | Swatches | Notes |
| --- | --- | ---: | --- |
| BunsenLabs Boron | `src/rgbtab/BunsenLabs-boron.rgb.tsv` | 20 | 16 terminal colors + Bg/Fg + host BarBg/TitleBarBg |
| BunsenLabs Boron (hex) | `src/rgbtab/BunsenLabs-boron-byhex.rgb.tsv` | 20 | Same set ordered by hex/brightness |
| Chauvet 256 | `src/rgbtab/Chauvet.rgb.tsv` | 17 | Original xterm-256 quantized earthy/orange/blue palette |
| Chauvet (HSL) | `src/rgbtab/Chauvet-hsl.rgb.tsv` | 17 | Hue-ordered xterm-256 quantized variants |
| Chauvet OKLCH | `src/rgbtab/Chauvet-oklch.rgb.tsv` | 31 | Signature 24-bit OKLCH palette with WCAG AA+ dark/light poles |
| Grayscale 23 | `src/rgbtab/Grayscale23.rgb.tsv` | 23 | Xterm 24-step greyscale ramp |
| Nord | `src/rgbtab/Nord.rgb.tsv` | 16 | Arctic Ice Studio Nord palette |
| Plan 9 | `src/rgbtab/Plan9.rgb.tsv` | 17 | Plan 9 `rio`/`acme` UI palette (via Gpick) |
| Solarized | `src/rgbtab/Solarized.rgb.tsv` | 16 | Ethan Schoonover Solarized (dark terminal order) |
| Tango | `src/rgbtab/Tango.rgb.tsv` | 27 | Tango Desktop Project icon palette |
| Tango 16 Dark | `src/rgbtab/Tango16dark.rgb.tsv` | 16 | 16-color terminal mapping of Tango |
| Xorg | `src/rgbtab/Xorg.rgb.tsv` | 535 | Classic X11 `rgb.txt` reference set |
| Xterm 16 | `src/rgbtab/Xterm16.rgb.tsv` | 16 | Standard ANSI/Xterm 16-color set |
| i3wm Default | `src/rgbtab/i3wm.rgb.tsv` | 22 | Default i3 window manager palette (`0`–`21`) |

## Setup & CLI Usage

Requires Python `>= 3.10`.

```bash
python3 -m venv .local/chauvet-dev-venv
.local/chauvet-dev-venv/bin/pip install -e '.[dev]'

# Inspect a palette
.local/chauvet-dev-venv/bin/chauvet-tk show src/rgbtab/Chauvet.rgb.tsv

# Convert between .rgb.tsv, classic rgb.txt, .gpl/.gpa/.ase/.xdef/.css, and .json
.local/chauvet-dev-venv/bin/chauvet-tk convert src/rgbtab/Plan9.rgb.tsv - --format json

# Audit WCAG contrast, inspect OKLCH ramps, and render SVG palette charts/wallpapers
.local/chauvet-dev-venv/bin/chauvet-tk audit src/rgbtab/Chauvet-oklch.rgb.tsv --bg 201C16
.local/chauvet-dev-venv/bin/chauvet-tk ramp "#FD9033" --steps 5
.local/chauvet-dev-venv/bin/chauvet-tk chart src/rgbtab/Chauvet-oklch.rgb.tsv /tmp/chauvet-oklch.svg
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Nord.srgb.yaml /tmp/nord.svg --style waves --png /tmp/nord.png
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Chauvet.srgb.yaml ~/.local/share/backgrounds/chauvet/chauvet-photo.png --image /path/to/photo.jpg --polarity dark --profile root --tint accent

# Validate semantic themes and export web/desktop bundles
.local/chauvet-dev-venv/bin/chauvet-tk theme validate src/yrgb/theme-*.srgb.yaml
.local/chauvet-dev-venv/bin/chauvet-tk export css src/yrgb/theme-*.srgb.yaml -o /tmp/chauvet_themes.css
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Chauvet.srgb.yaml --polarity both -o /tmp/chauvet-desktop
# Single target (e.g. dual-polarity Vim colorscheme or Airline theme)
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Chauvet.srgb.yaml --target vim -o /tmp/chauvet.vim
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Chauvet.srgb.yaml --target vim-airline -o /tmp/airline-chauvet.vim

# Run tests
.local/chauvet-dev-venv/bin/pytest -q tool/py/tests/
```

## Documentation

- [Development Notes](doc/DEV_NOTES.md) — Current status, legacy `redo` build notes, and references (see also ImageMagick Lab colorspace notes[^1]).
- [Palette-to-Config Pipeline](doc/PIPELINE.md) — End-to-end flow from swatch sources to desktop configs, `doc-atlas` web UIs, and reference charts.
- [Theme Schema](doc/THEME_SCHEMA.md) — Two-layer semantic theme YAML schema (`colors` + `semantic_light`/`semantic_dark`).
- [Project Conventions](doc/CHAUVET_CONVENTIONS.md) — Design goals, repository conventions, and YAML schema notes.
- [rgb.txt Conventions](doc/RGBTXT_CONVENTIONS.md) — Classic X11 `rgb.txt` and Chauvet `.rgb.tsv` envelope specification.
- [Palette Manifest](doc/PALETTE_MANIFEST.md) — Notable palettes and origins.
- [Project History](doc/CHAUVET_HISTORY.md) — Chronological notes on Chauvet's evolution.
- [Gpick Notes](doc/APP_GPICK.md) & [Xorg rgb.txt Notes](doc/XORG_RGBTXT.md) — Tooling and upstream reference notes.
- [Doc Manifest](doc/DOC_MANIFEST.md) — Index of documents in `doc/`.

[^1]: <https://legacy.imagemagick.org/Usage/color_basics/#colorspace_LAB>
