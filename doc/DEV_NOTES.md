# Chauvet development notes

## Current status
- Native color sets are `RGBSwatch` and `SwatchSet` in `tool/py/chauvettk/swatch.py`. Edit rgb.txt or a Chauvet `.rgb.tsv`.
  `chauvet-tk show` prints the set, and `chauvet-tk convert` writes JSON only as a machine copy.
- rgb.txt reading and SVG/PNG renders are somewhat working, mostly. And I'm
  more interesting in comparing and eventually picking colors on a calibrated
  setup.
- Both Vim and Tmux repos are out of date, and parts of this are a bit stale.

- A the different theme file support is on the backburner, more effort in
  tooling and source format changes are needed.
- This document ends in a mess of copy-paste pieces, the tasks (TODO.txt) should
  hold all temporary notes; and move to both source and doc files.

See the plan section as well, for the when/where of certain features.

## Legacy Components Status

As of the `chauvettk` + two-layer semantic schema revival (`theme-*.srgb.yaml` + `chauvet-tk`):

| Component | Status | Notes |
| --- | --- | --- |
| `tool/py/chauvettk/` (`chart`, `audit`, `ramp`, `theme`, `export`) | **Active** | Pure-Python Lab/OKLCH/WCAG, 8 swatch formats, web CSS/JSON & desktop X11/i3/dmenu/tmux/pywal/conky/shell/rofi exporters |
| `tool/py/cards.py` | **Updated** | Thin wrapper delegating to `chauvettk.chart` (legacy `eval()`/`svgwrite`/`colormath` removed) |
| `default.do`, `.build-select.sh`, `.env.sh` | **Legacy (retained)** | `redo` build plumbing kept; dead SASS/ThemeX targets pruned |
| `chauvet-vim/` | **Submodule (stale)** | Manual Vim/Airline colors; update from `theme-Chauvet.srgb.yaml` or archive |
| `chauvet-tmux/` | **Submodule (stale)** | Hardcoded 256-color powerline snippet; superseded by `chauvet-tk export desktop --target tmux` |
| `rules/*.sass`, `tool/sass/`, `tool/chauvet/bashtpl/`, `tool/sh/`, `tool/bash/{rgb,sass}.sh`, `Chauvet.themex/`, `Makefile`, `Chauvet.txt`, `tool/py/{rgbtxt,science}.py`, `requirements.{apt,build}.txt` | **Removed** | Superseded by `chauvet-tk` + `pyproject.toml`; history retained in git |

## Dependencies
- Runtime and dev dependencies are declared in `pyproject.toml`:

```bash
python3 -m venv .local/chauvet-dev-venv
.local/chauvet-dev-venv/bin/pip install -e '.[dev]'
```

- Optional Jupyter/notebook dependencies remain in `requirements.science.txt` for `notebook/` experiments.

- Install +Redo (apenwarr/redo, or the fork from dotmpe/redo) manually.

- Copy common_env.bash from +User-Scripts r0.0 (dotmpe/user-scripts),
  or clone the entire work tree at `$U_S`.

## Getting started
To run RGB.txt update::

  redo -k

To generate all artefacts (palette charts, var files)::

  redo -k @dist

XXX: here the document gets out of date, the proper setup is below but the
above should be adopted/updated again for specific artefact configs.

---

The build is a sequence of redo targets, hardcoded in .env.sh to

```bash
redo @build @check
```

This is the default, same as providing no target or `all` argument.
See project config section for details on the target to recipe mapping.

| Option | |
| --- | ---|
| `-k` | Build all possible targets, continuing beyond first failed branch |
| `-j<Cores>` | Parallelize the build (see `nproc`) |
| `--shuffle` | Attempt to expose hidden build sequence dependencies |

The redo targets should be idempotent, randomizable, cope with parallelization,
and rebuild exactly when appropriate.

Use the ``nproc`` command or the equivalent ``grep -c ^processor /proc/cpuinfo`` to check for the cores.

XXX: the rest is partially stale, partially new snippets I do not care to
currently write out properly

## Overview
- Current Chauvet is a selection from such X11 color set. Want to plot colors on
  diagrams (ie. LAB or HSV or whatever seems/feels suitable) and then select
  Chauvet colors in a more systematic way later. Current selection doesnt match
  perfectly to my liking and feels a bit awkward at times.

- Initial redo setup is still simple, but applying parameters could use some rule system as well.
  See other work in +User-Scripts suite.

  XXX: want to trash Makefile as its an arcane format, but it documents some old,
  stale but unconsolidated recipes and work still.
  And eventually may include it as minimal viable builder.

- ThemeX is another tool that promises a universal highlight colorscheme
  format. Uses a sensible YAML format.

## High level plan
- Current color selection is for dark background, need to evaluate with light
  background more.

- Keep as much of the redo build working, while integrating with
  better scripts from upstream and adding features.

- Some preliminary app config templates in ``tools/sh/*-e/*.tpl``...

The SASS idea is to hijack an existing format.

The work is getting a Bash (subset) parser working (indented properties or
map/dict objects basically only).
That is not the focus of this project.

Now that build tooling is a bit more flexible (better Bash common DSL),
want to focus on outputting not just plain vars, arrays or tables for other
languages.

But building the mapping, of copying palette swatch to a theme/template swatch
so to speak.

- Current palette is not really adequate.
  Need color transform tool to give alternative versions for swatches, or
  even use more systematic approaches to generate ranges.

  Filters for i.e. darker colors for example. Those only work for proper
  displays, and depend on lighting conditions, backlight age and user
  preferences and perception, the coating, or viewing angle even.

  For run- of-the-mill office and home budget displays could want to generate
  variant schemes that stay in "safe regions"?

## Implementation
- There is no way yet to specifically select a certain artefact, without mucking
  with the .env.sh settings

The (old build/@dist) build process summarized in an outline of three steps:

1. generate SASS formatted color definitions from rgb.txt format
2. combine this file with any number of other SASS files containing styling
   rules, to apply the colors to any set of id, class and/or element selectors.
3. Use those SASS files as-is in systems that support it, as a selectable
   (user) theme. But more importantly for purposes of this project: to use as
   input to generate other more specific files.

## Templates
Turns out there with eval-echo text can contain HERE docs.

Aside from that I think echo-e or cat-e templates should allow for the
same functionality.

----

## Build branches
  
  the gist is that by using the version in build result checksums (redo-stamp), it is easier to control (avoid or trigger) build cache invalidation.

  And all the current project tasks are all redo based, or implemented. But the
  dependencies are very rough, and intentionally decoupled from the scripts as
  other any change to them would taint the build cache (for **every** target,
  unecessarily). Ie. that always happens when you touch/update default.do, as
  all targets are led through that script.

---

## SASS
TODO: using name attribute (among others) in SASS rules,
which are for sure not DOM/CSS standards compatible fields.
Unsure about how different SASS processor would fare.

- Hope to move all style rules (ie. app themes) to Chauvet.sass

- Still would like to use a SASS inspired rule set.

  Need to map variables to properties in different structres efficiently,
  and SASS (normally used for CSS ie. DOM style attributes) seems like a good
  fit.

  SASS tooling was a bit of an experimental hack to have minimal deps at first, or in the basis. Instead of pulling in NodeJS/NPM, or finding and selecting a Python toolchain, just Bash would make the project work for the most basic CI/dev or source deployments.

  But sass.sh was never complete/bugfree. So need to review current setup, and for output templates as well.

Rules
-----

The rules files use one Id type selector as the root for all of their rules.
There is no other metadata (yet), just a filename and the one id element
used as root. (But any metadata will probably be @field: tags in comments.)

This root has two main classes 'below' it:
one called ``.settings`` and one ``.rules``.

The classes below 'rules' correspond roughly to TextMate's old classication
hierarchy for source markup highlight and (some) GUI/editor stuff.
It was the only/most well-defined standard I could find.

Settings is there because I may want to allow further run-time configuration
of a theme, basing that on this part of the rules. But I'm not sure yet.

---

## References

- `nordtheme/nord` is a clean and well-setup project to take ideas from

- `pouyakary/themeX` for tmTheme (Visual Studio/Sublime/TextMate) highlight
  template conversions

  ```
  npm install -g themex
  ```

- for names:

  - meodai/color-names project has over 31k named colors (MIT license)
  - colornames.org has >4M named colors, crowdsourced (CC0 license)
  - the xckd survey has ~950, crowdsourced (naming/voting)
  - opencolors.org is just starting

---
