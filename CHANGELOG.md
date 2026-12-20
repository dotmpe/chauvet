# Changelog

All notable changes to Chauvet and `chauvettk` will be documented in this file.

The format is based on [Keep a Changelog][], and this project adheres to [Semantic Versioning][].

## [Unreleased][]

## [0.1.0] (2026-12-20)

### Added
- **Palette format I/O** (`chauvet-tk show` / `convert`): read and write Chauvet `.rgb.tsv` (with `@` metadata envelope), classic X11 `rgb.txt`, `.json`, `.gpl`, `.gpa`, `.ase`, `.xdef`, and `.css`.
- **Pure-Python color science**: CIE Lab (D65), OKLab/OKLCH conversion with chroma-bisection sRGB gamut mapping, WCAG 2.1 contrast auditing (`chauvet-tk audit`), OKLCH lightness ramp generation (`chauvet-tk ramp`), deterministic SVG/PNG swatch charts (`chauvet-tk chart`), and perceptual `rgb24_to_xterm256` mapping.
- **Two-layer semantic themes** (`src/yrgb/theme-*.srgb.yaml`): schema validation (`chauvet-tk theme validate`), inspection (`theme show`), polarity extraction (`theme convert`), and the 31-swatch **Chauvet OKLCH** palette (`v1.0.0`) alongside BunsenLabs Boron, Nord, Plan 9, and Solarized.
- **Web UI exporters**: `chauvet-tk export css` (`[data-palette]` + `[data-theme]` custom properties) and `chauvet-tk export json` (theme + derived realm accents manifest).
- **Desktop configuration exporters** (`chauvet-tk export desktop [--polarity both]`):
  - `palette.xdef`, `Xresources.theme` (generic `XOsview*`/`XClock*`/`XLogo*` plus `i3wm`, `i3-nice-gui`, `xmenu`, `dmenu`, `oclock`, `xload`, `oneko`), `i3-colors.conf` (flat literal hex), `dmenu.sh`, `pywal.json`, `conky-colors.lua`, `colors.sh`, and `rofi-colors.rasi` (`c-` prefixed properties).
  - Upgraded `tmux-colors.conf` with `@chauvet_*` semantic options, `@c_*` compatibility options, and full truecolor UI styles (`mode-style`, `display-panes-*`, `clock-mode-colour`).
  - Dual-polarity `vim-colors.vim` (with `$VIM_THEME_BG` transparency toggle, diagnostics/ALE, and `:terminal` ANSI palette) and `vim-airline.vim` with truecolor + OKLab xterm-256 fallback.
- **Wallpapers** (`chauvet-tk wallpaper`): deterministic zero-texture OKLCH SVG generators (`waves`, `aura`, `topo`, optional `--png` rasterization) and ImageMagick `-clut` OKLCH 1D-LUT photo grading (`--image`, `--profile root|backdrop`, `--tint neutral|accent|link`, `--contrast`, `--invert`).
- **Pipeline documentation**: `doc/PIPELINE.md` and refreshed `README.md`.
- **Single-source PEP 440 versioning**: dynamic `pyproject.toml` version sourced from `chauvettk.__version__` with optional lazy `git describe` for `.dev0` builds.

### Removed
- Legacy `Makefile`, SASS/ThemeX build scripts, `Chauvet.txt`, and superseded Python utilities (`rgbtxt.py`, `science.py`).
- Legacy `XLogo/BL*` instance override from `render_xresources_theme()`.

[Keep a Changelog]: https://keepachangelog.com/en/1.1.0/
[Semantic Versioning]: http://semver.org
[Unreleased]: https://github.com/dotmpe/chauvet/compare/v0.1.0...HEAD
