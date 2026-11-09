---
title: Chauvet theme and color toolkit project conventions
status: draft
category: [conventions]
---

Goal: make color themeing more easy.

## Objectives
- I/O with common color formats:

  - X11 rgb.txt file,
  - TextMate support (and Sublime and other editor/app/picker/toolchain suites) for most coverage.

- Some way to record mappings of abstracts (syntax, backgrounds, chrome
  elements, and states) to palette swatches. And work towards a scheme to cover
  the desktop, terminal and web domains cq. different platforms.

- Generate flat formats but also (templated) scripts, for adaptive themeing.

- Do some intro docs/scripting for perception testing, calibration, science
  behind color (CIE/ICC).

- Document various other common or popular palettes and themes I like, and
  incorporate and use them as source just like Chauvet itself. Move these
  to a separate overflow repository eventually, if the local tooling matures.

- Help to solve building a unified color theme experience on Linux/X11 for
  various environments, without unecessary dependencies or artefacts, 
  and with support for light and dark (and perhaps other parametric) variation.

## Project conventions

- Work done on the project should be reflected not just in source and config files, but as well in updated conventions, tasks, and tests; to track data, code and related ideas and references in history effectively.

- There is no dev branch, there are dev docs: [Chauvet dev notes](CHAUVET_DEV.md).

  Those should cover most current project aspects, and planning.
  Outside of any (quasi-formal) conventions document.

- Sub-projects are linked as submodules from the Chauvet project tree.

- New documents should be written in markdown and appear in [Chauvet documents directory](DOC_MANIFEST.md).

- Tasks are kept in TODO.txt files, and closed when done.
  (See also sub-projects for TODO files.)

- The toolchain choices should be restricted to Bash, Python, or alternatively branch to something more simple (ie. Lua based, or some ready-made, widely deployable third party suite or project).

  It is fine to use some modern tooling, but we prefer stable releases/channels.
  And specific, only the set necessary to make a certain artefact.

- Having versions also very much helps with redo-style, forward chaining progressive builds.
  To make those more precise and rebuild them on changes (invalidate build cache).

  For details refer to the dev notes.
  
  This document and project setup should follow the User-Tools suite (+User-Scripts etc.) of projects.
  But is is not curently configured specifically for that, all the scripts here are copies.
  (Except for one, see task for +User-Script common_env.bash)

## Data schema

- Palettes are simplified YAML. Everything is objects, and lists are converted
  to keys; but only in color set context.

- Multiple color sets can be present per palette; but they do not have metadata
  other than their name. Themes can have multiple palettes in separate source
  files.

- Color sets are named colors. Lists are converted to names `<set>_<nr>`.

- Use _dark and _light suffix a set name if needed, to mark them as adjusted
  for use with black/dark or white/light backgrounds in particular.

- Color space is sRGB for most standard sRGB but uncalibrated devices.
  Use uncal / nocal or appropiate tag; other color spaces are possible.

```yaml
metadata:
    version: 0.0.1-example
    description: An example palette
    author: Author <email/domain/key>
    colorSpaceName: sRGB-nocal

colors:
    colorset_dark:
    colorset_light:

maps:

tag:

    moodTag:

    baseColor: black
    baseSaturation:
    baseContrast:
    baseHue:

    focusColor:
    focusColor:
    attentionColor:

```
