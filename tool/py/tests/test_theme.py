"""Tests for two-layer semantic themes, uc-ymap expansion, validation, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from chauvettk.cli import main
from chauvettk.rgbtxt import load_swatch_set
from chauvettk.theme import (
    SEMANTIC_TOKENS,
    ThemeError,
    load_theme,
    validate_theme,
)

ROOT = Path(__file__).resolve().parents[3]
YRGB_DIR = ROOT / "src" / "yrgb"

EXPECTED_THEMES = [
    ("theme-BunsenLabs-boron.srgb.yaml", "bl-boron", "dark"),
    ("theme-Nord.srgb.yaml", "nord", "dark"),
    ("theme-Solarized.srgb.yaml", "solarized", "dark"),
    ("theme-Plan9.srgb.yaml", "plan9", "light"),
    ("theme-Chauvet.srgb.yaml", "chauvet", "dark"),
]


def _uc_ymap_bin() -> str:
    return str(Path(sys.executable).parent / "uc-ymap")


@pytest.mark.parametrize("filename,theme_id,default_pol", EXPECTED_THEMES)
def test_theme_loads_validates_and_matches_uc_ymap(filename: str, theme_id: str, default_pol: str):
    path = YRGB_DIR / filename
    theme = load_theme(path)
    assert theme.id == theme_id
    assert theme.default_polarity == default_pol
    assert validate_theme(theme) == []

    for pol in ("light", "dark"):
        pal = theme.palette(pol)
        assert tuple(pal.tokens.keys()) == SEMANTIC_TOKENS
        # Verify exact match with uc-ymap CLI expansion
        res = subprocess.run(
            [_uc_ymap_bin(), "merge", str(path), f"semantic_{pol}"],
            check=True,
            capture_output=True,
            text=True,
        )
        expanded = json.loads(res.stdout.strip())
        assert {k: v.upper() for k, v in expanded.items()} == pal.tokens


def test_boron_i3wm_target_maps_resolve_cleanly():
    path = YRGB_DIR / "theme-BunsenLabs-boron.srgb.yaml"
    theme = load_theme(path)
    for map_name in ("i3wm_bar", "i3wm_client", "i3wm_nagbar", "i3blocks", "dmenu"):
        assert map_name in theme.target_maps
        for key, val in theme.target_maps[map_name].items():
            assert "{" not in val, f"unresolved placeholder in {map_name}.{key}: {val}"


def test_theme_validation_errors(tmp_path: Path):
    # Missing token
    missing = tmp_path / "missing.srgb.yaml"
    missing.write_text(
        """\
---
profile: srgb-hex-names
metadata:
  id: bad
  name: Bad
  version: "1.0"
  author: test
colors:
  Base:
    0: "112233 bg"
    1: "EEEEEE fg"
maps:
  semantic_light:
    bg: "#{0}"
  semantic_dark:
    bg: "#{0}"
""",
        encoding="utf-8",
    )
    with pytest.raises(ThemeError, match="missing required tokens"):
        load_theme(missing)

    # Unresolved placeholder
    unresolved = tmp_path / "unresolved.srgb.yaml"
    tok_lines = "\n".join(f'    {tok}: "#{{0}}"' for tok in SEMANTIC_TOKENS[:-1])
    unresolved.write_text(
        f"""\
---
profile: srgb-hex-names
metadata:
  id: bad2
  name: Bad2
  version: "1.0"
  author: test
colors:
  Base:
    0: "112233 bg"
maps:
  semantic_light:
{tok_lines}
    info: "#{{999}}"
  semantic_dark:
{tok_lines}
    info: "#{{0}}"
""",
        encoding="utf-8",
    )
    with pytest.raises(ThemeError, match="unresolved placeholder"):
        load_theme(unresolved)

    # Low contrast diagnostic
    low_c = tmp_path / "low.srgb.yaml"
    all_same = "\n".join(f'    {tok}: "#{{0}}"' for tok in SEMANTIC_TOKENS)
    low_c.write_text(
        f"""\
---
profile: srgb-hex-names
metadata:
  id: low
  name: Low
  version: "1.0"
  author: test
colors:
  Base:
    0: "777777 grey"
maps:
  semantic_light:
{all_same}
  semantic_dark:
{all_same}
""",
        encoding="utf-8",
    )
    low_theme = load_theme(low_c)
    errs = validate_theme(low_theme)
    assert any("missing metadata.palette" in e for e in errs)
    assert any("contrast" in e for e in errs)


def test_cli_theme_show_validate_and_convert(tmp_path: Path, capsys):
    boron = YRGB_DIR / "theme-BunsenLabs-boron.srgb.yaml"

    main(["theme", "show", str(boron), "--polarity", "dark", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["id"] == "bl-boron"
    assert "dark" in payload
    assert "light" not in payload
    assert payload["dark"]["paper"] == "#1E2B2E"

    theme_files = [str(YRGB_DIR / fname) for fname, _, _ in EXPECTED_THEMES]
    main(["theme", "validate", *theme_files])
    val_out = capsys.readouterr().out
    assert val_out.count("OK:") == 5

    css_out = tmp_path / "nord-light.css"
    main([
        "theme",
        "convert",
        str(YRGB_DIR / "theme-Nord.srgb.yaml"),
        str(css_out),
        "--polarity",
        "light",
    ])
    sw = load_swatch_set(css_out)
    assert len(sw.swatches) == 16
    assert {s.name: s.hex for s in sw.swatches}["paper"] == "FAFBFD"

    xdef_out = tmp_path / "chauvet-dark.xdef"
    main([
        "theme",
        "convert",
        str(YRGB_DIR / "theme-Chauvet.srgb.yaml"),
        str(xdef_out),
        "--polarity",
        "dark",
    ])
    xdef_text = xdef_out.read_text(encoding="utf-8")
    assert "#define accent" in xdef_text
    assert "#FD9033" in xdef_text


def test_chauvet_oklch_all_foreground_and_accent_tokens_pass_wcag_aa():
    theme = load_theme(YRGB_DIR / "theme-Chauvet.srgb.yaml")
    expected_tokens = {
        "fg",
        "fg.strong",
        "fg.muted",
        "accent",
        "link",
        "link.visited",
        "ok",
        "warn",
        "err",
        "info",
    }
    for polarity in ("dark", "light"):
        pal = theme.palette(polarity)
        contrast = pal.contrast_against_paper()
        assert set(contrast) == expected_tokens
        for tok, entry in contrast.items():
            assert entry["ratio"] >= 4.5, f"{polarity}.{tok} ratio {entry['ratio']} < 4.5"
            assert entry["grade"] in {"AA", "AAA"}
