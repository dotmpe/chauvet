# Palette-to-Config & Documentation Pipeline

This document describes the end-to-end flow in Chauvet from canonical color swatches to host desktop configurations, web UI themes, and reference visuals/documentation.

## Architecture Overview

```text
  [Capture / Upstream]   Gpick (.gpa), GIMP (.gpl), X11 rgb.txt, OKLCH tuning
           |
           |  chauvet-tk convert / ramp / audit
           v
  Layer 0: src/rgbtab/*.rgb.tsv
           |  Canonical named 24-bit RGB swatches + @ metadata envelope
           |  (referenced via metadata.palette)
           v
  Layer 1: src/yrgb/theme-*.srgb.yaml
           |  uc-ymap hex map + 16 semantic tokens (dark & light) + target maps
           |  chauvet-tk theme validate  (uc-ymap resolution + WCAG AA check)
           +------------------------------+------------------------------+
           |                              |                              |
           v                              v                              v
  Reference Docs & Visuals       Web UIs (doc-atlas)           Desktop Configs (conf-mpe)
  - chauvet-tk chart -> .svg/.png - chauvet-tk export css       - chauvet-tk export desktop --polarity both
  - chauvet-tk audit -> table/json   -> chauvet_themes.css        -> etc/chauvet/<id>/{dark,light}/ + default
  - chauvet-tk theme show         - chauvet-tk export json      - apply-theme.sh -> current -> <id>/<polarity>
                                     -> themes.json                  (--reload -> xrdb, i3, wal/pywalfox, conky SIGUSR1)
```

---

## Stage 1 — Source Palettes (`src/rgbtab/*.rgb.tsv`)

1. **Formats supported by `chauvet-tk show` and `chauvet-tk convert`**:
   `.rgb.tsv`, classic X11 `rgb.txt`, `.json`, `.gpl` (GIMP/Inkscape), `.gpa` (Gpick), `.ase` (Adobe Swatch Exchange), `.xdef` (Xresources `#define`), and `.css` (CSS custom properties).
2. **Import / inspect / tune**:

```bash
# Convert an upstream or picked palette into canonical .rgb.tsv
.local/chauvet-dev-venv/bin/chauvet-tk convert picks.gpa src/rgbtab/Custom.rgb.tsv

# Generate a perceptually uniform OKLCH lightness ramp around an accent color
.local/chauvet-dev-venv/bin/chauvet-tk ramp "#FD9033" --steps 7 --format rgbtsv

# Audit Lab/OKLCH coordinates and WCAG 2.1 contrast against dark and light papers
.local/chauvet-dev-venv/bin/chauvet-tk audit src/rgbtab/Chauvet-oklch.rgb.tsv --bg 201C16 --bg FBF8ED
```

3. **Schema rules** (see [RGBTXT_CONVENTIONS](RGBTXT_CONVENTIONS.md)): single-tab delimited `R G B\tName\tHEX[\tNote]`, requiring `; @version:`, `; @author:`, and `; @name:` header lines for `.rgb.tsv`.

---

## Stage 2 — Two-Layer Semantic Themes (`src/yrgb/theme-*.srgb.yaml`)

Each theme pairs `metadata` (`id`, `name`, `version`, `author`, `defaultPolarity`, `palette`), an integer-keyed `colors:` block (`0:`, `1:`, ...), and both `maps.semantic_dark` and `maps.semantic_light` across the 16 canonical tokens (`bg`, `bg.alt`, `paper`, `panel`, `border`, `border.strong`, `fg`, `fg.strong`, `fg.muted`, `accent`, `link`, `link.visited`, `ok`, `warn`, `err`, `info`). See [THEME_SCHEMA](THEME_SCHEMA.md).

```bash
# Inspect semantic tokens and contrast ratios vs paper
.local/chauvet-dev-venv/bin/chauvet-tk theme show src/yrgb/theme-Chauvet.srgb.yaml

# Validate resolution (uc-ymap), palette linkage, and WCAG AA fg/fg.strong contrast (>= 4.5)
.local/chauvet-dev-venv/bin/chauvet-tk theme validate src/yrgb/theme-*.srgb.yaml

# Extract one polarity into any swatch format (e.g. .xdef, .gpl, .json)
.local/chauvet-dev-venv/bin/chauvet-tk theme convert src/yrgb/theme-Chauvet.srgb.yaml - --polarity light --format xdef
```

---

## Stage 3A — Reference Visuals & Documentation Artifacts

- **SVG / PNG swatch cards** (replace legacy `cards.py` / `make` / `redo` card flows):

```bash
.local/chauvet-dev-venv/bin/chauvet-tk chart src/rgbtab/Chauvet-oklch.rgb.tsv /tmp/Chauvet-oklch.svg
.local/chauvet-dev-venv/bin/chauvet-tk chart src/rgbtab/Chauvet-oklch.rgb.tsv /tmp/Chauvet-oklch.svg --png /tmp/Chauvet-oklch.png
```

- **Smooth OKLCH SVG / PNG wallpapers** (`waves`, `aura`, `topo` — deterministic, zero-texture, calm around Conky zones):

```bash
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Nord.srgb.yaml /tmp/nord-waves.svg --style waves --png /tmp/nord-waves.png
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Chauvet.srgb.yaml /tmp/chauvet-aura.svg --style aura --size 1920x1080 --png /tmp/chauvet-aura.png
```

- **OKLCH LUT photo grading** (grades a local low-contrast photograph via ImageMagick `convert -clut` without storing third-party images in git; `--profile root` is the default for already-shaded terminals and `--profile backdrop` flattens range for bare unshaded text):

```bash
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Chauvet.srgb.yaml ~/.local/share/backgrounds/chauvet/chauvet-photo.png --image /path/to/photo.jpg --polarity dark --profile root --tint accent
.local/chauvet-dev-venv/bin/chauvet-tk wallpaper src/yrgb/theme-Chauvet.srgb.yaml ~/.local/share/backgrounds/chauvet/chauvet-backdrop.png --image /path/to/photo.jpg --polarity dark --profile backdrop
```

- **Machine-readable audits & theme dumps** for docs or static site generators:

```bash
.local/chauvet-dev-venv/bin/chauvet-tk audit src/rgbtab/Chauvet-oklch.rgb.tsv --bg 201C16 --bg FBF8ED --json
.local/chauvet-dev-venv/bin/chauvet-tk theme show src/yrgb/theme-Chauvet.srgb.yaml --json
```

---

## Stage 3B — Web UI Bundle (`doc-atlas`)

Web consumers receive both dark and light CSS custom properties for every theme under `[data-palette="<id>"]` + `[data-theme="light"|"dark"]` (respecting `prefers-color-scheme` by default), plus a JSON manifest with derived realm accents:

```bash
.local/chauvet-dev-venv/bin/chauvet-tk export css src/yrgb/theme-*.srgb.yaml \
  -o ../doc-atlas+dev+current/src/py/doc_atlas/templates/chauvet_themes.css

.local/chauvet-dev-venv/bin/chauvet-tk export json src/yrgb/theme-*.srgb.yaml \
  -o ../doc-atlas+dev+current/src/py/doc_atlas/themes.json
```

---

## Stage 3C — Host Desktop Config Parts (`conf-mpe`)

Passing `--polarity both` exports dark and light polarity subdirectories plus a `default` symlink matching `metadata.defaultPolarity` into each theme directory under `conf-mpe/etc/chauvet/<id>/`:

```text
conf-mpe+current/etc/chauvet/
  apply-theme.sh
  current -> nord/dark
  <theme-id>/                  (bl-boron, chauvet, nord, plan9, solarized)
    default -> dark | light
    dark/
      palette.xdef
      Xresources.theme
      i3-colors.conf
      dmenu.sh
      tmux-colors.conf
      pywal.json
      conky-colors.lua
      colors.sh
      rofi-colors.rasi
      vim-colors.vim
      vim-airline.vim
    light/
      ... (same 11 files)
```

| Generated File | Consumer & Mechanism | Notes |
| --- | --- | --- |
| `palette.xdef` | X11 `cpp` / `xrdb` | `#define` macros for raw swatches from `metadata.palette` |
| `Xresources.theme` | `Xresources`, `xterm`, `urxvt`, `i3wm.*`, `i3-nice-gui`, `xmenu`, `xosview` | `Color0..15`, `*.foreground`/`*.background`, `XTerm*Foreground`/`Background`, app resources |
| `i3-colors.conf` | `i3` (`include ~/.conf/etc/chauvet/current/i3-colors.conf`) | Flat literal-hex `$theme_*`, `$i3wm_*`, `$i3wm_bar_*`, and `client.*` rules (non-recursive `set` safe) |
| `dmenu.sh` | `dmenu_run` / `etc/chauvet/dmenu-run.sh` wrapper | Exports `DMENU_NB`, `DMENU_NF`, `DMENU_SB`, `DMENU_SF`, `DMENU_COLOR_ARGS` |
| `tmux-colors.conf` | `tmux` (`source-file .../current/tmux-colors.conf`) | `@chauvet_*` semantic vars, `@c_*` legacy compat vars, and truecolor UI/pane/status styles |
| `pywal.json` | `wal -n --theme` / Pywalfox | `special` (`background`, `foreground`, `cursor`) + `colors.color0..color15` |
| `conky-colors.lua` | Conky Lua configs (`dofile`) | Semantic tokens + `default_color`, `own_window_colour`, `color0..color9` (hex without `#`) |
| `colors.sh` | POSIX shell scripts (`i3status/render.sh`, `i3blocks/*`) | Exports `CHAUVET_*` variables for all 16 semantic tokens + contrast helpers |
| `rofi-colors.rasi` | Rofi layout themes (`etc/rofi/{launcher,window,bar}.rasi`) | Exports `c-` prefixed custom properties imported via `@import` |
| `vim-colors.vim` | Vim / Neovim (`source .../current/vim-colors.vim` or drop-in `colors/`) | Dual-polarity truecolor + OKLab xterm-256 fallback, `$VIM_THEME_BG` transparency toggle, diagnostics/ALE, `:terminal` ANSI |
| `vim-airline.vim` | `vim-airline` (`autoload/airline/themes/`) | Dual-polarity `[guifg, guibg, ctermfg, ctermbg]` palette for `normal`, `insert`, `visual`, `replace`, `inactive`, `tabline` |

### Host Switching & Polarity Control (`apply-theme.sh`)

All desktop consumers point at the single `etc/chauvet/current` symlink, so switching theme or polarity requires no edits to host configs:

```bash
etc/chauvet/apply-theme.sh status               # print active <theme>/<polarity>
etc/chauvet/apply-theme.sh chauvet --reload     # switch to chauvet default polarity + reload
etc/chauvet/apply-theme.sh chauvet light --reload
etc/chauvet/apply-theme.sh light --reload       # switch active theme to light
etc/chauvet/apply-theme.sh toggle --reload      # flip dark <-> light on active theme
```

Under `--reload`, `apply-theme.sh` updates `etc/i3status/current.conf` (via `etc/i3status/render.sh`) and refreshes live sessions with `xrdb -merge`, `i3-msg reload`, `wal -n --theme`, `pywalfox`, `feh --no-fehbg --bg-fill` (when `$BASE_DIR/current/wallpaper.png` exists), and `pkill -USR1 -x conky`.

---

## Full Regeneration Checklist

After editing any `src/rgbtab/*.rgb.tsv` or `src/yrgb/theme-*.srgb.yaml`:

```bash
# 1. Validate themes and run test suite
.local/chauvet-dev-venv/bin/chauvet-tk theme validate src/yrgb/theme-*.srgb.yaml
.local/chauvet-dev-venv/bin/pytest -q tool/py/tests/

# 2. Refresh doc-atlas web bundle
.local/chauvet-dev-venv/bin/chauvet-tk export css src/yrgb/theme-*.srgb.yaml \
  -o ../doc-atlas+dev+current/src/py/doc_atlas/templates/chauvet_themes.css
.local/chauvet-dev-venv/bin/chauvet-tk export json src/yrgb/theme-*.srgb.yaml \
  -o ../doc-atlas+dev+current/src/py/doc_atlas/themes.json

# 3. Refresh all 5 dual-polarity conf-mpe desktop bundles
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-BunsenLabs-boron.srgb.yaml --polarity both -o ../conf-mpe+current/etc/chauvet/bl-boron
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Chauvet.srgb.yaml --polarity both -o ../conf-mpe+current/etc/chauvet/chauvet
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Nord.srgb.yaml --polarity both -o ../conf-mpe+current/etc/chauvet/nord
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Plan9.srgb.yaml --polarity both -o ../conf-mpe+current/etc/chauvet/plan9
.local/chauvet-dev-venv/bin/chauvet-tk export desktop src/yrgb/theme-Solarized.srgb.yaml --polarity both -o ../conf-mpe+current/etc/chauvet/solarized
```
