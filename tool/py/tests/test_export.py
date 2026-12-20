"""Tests for shared web-UI CSS and JSON bundle exporters."""

from __future__ import annotations

import json
from pathlib import Path

from chauvettk.cli import main
from chauvettk.export import (
    derive_realm_accents,
    render_css_theme_bundle,
    render_web_manifest_json,
)
from chauvettk.theme import load_theme

ROOT = Path(__file__).resolve().parents[3]
THEME_PATHS = sorted((ROOT / "src" / "yrgb").glob("theme-*.srgb.yaml"))


def test_render_css_and_json_bundle_deterministic():
    themes = [load_theme(p) for p in THEME_PATHS]
    assert len(themes) == 5

    css1 = render_css_theme_bundle(themes)
    css2 = render_css_theme_bundle(themes)
    assert css1 == css2

    for tid in ("bl-boron", "chauvet", "nord", "plan9", "solarized"):
        assert f'html[data-palette="{tid}"]' in css1
        assert f'html[data-palette="{tid}"]:not([data-theme="light"])' in css1
        assert f'html[data-palette="{tid}"][data-theme="dark"]' in css1

    for prop in (
        "--bg:",
        "--bg-alt:",
        "--paper:",
        "--panel:",
        "--border:",
        "--border-strong:",
        "--fg:",
        "--fg-strong:",
        "--fg-muted:",
        "--accent:",
        "--link:",
        "--link-visited:",
        "--ok:",
        "--warn:",
        "--err:",
        "--info:",
        "--text:",
        "--ink:",
        "--muted:",
        "--pri-a:",
    ):
        assert prop in css1

    manifest_text = render_web_manifest_json(themes)
    manifest = json.loads(manifest_text)
    by_id = {entry["id"]: entry for entry in manifest["themes"]}
    assert set(by_id) == {"bl-boron", "chauvet", "nord", "plan9", "solarized"}
    for entry in by_id.values():
        assert len(entry["accents"]) >= 6
        assert len(entry["light"]) == 16
        assert len(entry["dark"]) == 16

    for theme in themes:
        assert len(derive_realm_accents(theme)) >= 6


def test_cli_export_css_and_json(tmp_path: Path, capsys):
    css_out = tmp_path / "themes.css"
    json_out = tmp_path / "themes.json"
    str_paths = [str(p) for p in THEME_PATHS]

    main(["export", "css", *str_paths, "-o", str(css_out)])
    main(["export", "json", *str_paths, "-o", str(json_out)])

    assert 'html[data-palette="chauvet"]' in css_out.read_text(encoding="utf-8")
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert len(data["themes"]) == 5

    main(["export", "json", str(THEME_PATHS[0])])
    stdout_data = json.loads(capsys.readouterr().out)
    assert len(stdout_data["themes"]) == 1
