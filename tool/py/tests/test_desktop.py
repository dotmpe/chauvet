"""Tests for host desktop config exporters (Xresources, i3wm, dmenu, tmux, pywal, conky, shell, rofi)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from chauvettk.cli import main
from chauvettk.color import rgb24_to_xterm256
from chauvettk.desktop import (
    export_desktop_bundle,
    export_desktop_dual_bundle,
    render_conky_lua,
    render_dmenu_env,
    render_i3_colors,
    render_pywal_json,
    render_rofi_rasi,
    render_shell_colors,
    render_tmux_colors,
    render_vim_airline,
    render_vim_colorscheme,
    render_xresources_theme,
)
from chauvettk.theme import load_theme

ROOT = Path(__file__).resolve().parents[3]
THEME_PATHS = sorted((ROOT / "src" / "yrgb").glob("theme-*.srgb.yaml"))


@pytest.mark.parametrize("path", THEME_PATHS, ids=lambda p: p.name)
def test_desktop_renderers_deterministic_and_valid(path: Path, tmp_path: Path):
    theme = load_theme(path)

    xres1 = render_xresources_theme(theme)
    xres2 = render_xresources_theme(theme)
    assert xres1 == xres2
    assert "{" not in xres1 and "}" not in xres1
    for marker in (
        "#define Color0",
        "#define Color15",
        "#define ColorBg",
        "#define ColorFg",
        "XTerm*Foreground: ColorFg",
        "XTerm*Background: ColorBg",
        "i3wm.bar.background:",
        "i3wm.bar.statusline:",
        "i3wm.bar.focus.bg:",
        "i3wm.bar.urgent.bg:",
        "i3wm.color00:",
        "i3wm.color20:",
        "i3-nice-gui.title.background:",
        "XMenu.activeBackground:",
        "XOsview*background:",
        "XOsview*meterLabelColor:",
        "XOsview*cpuUserColor:",
        "xosview*background:",
        "xosview*foreground:",
        "xosview*meterLabelColor:",
        "dmenu.selbackground:",
        "XClock*hourColor:",
        "xclock*hourColor:",
        "oclock*jewel:",
        "xload*foreground:",
        "XLogo*foreground:",
        "oneko*foreground:",
    ):
        assert marker in xres1
    assert "blboron" not in xres1
    assert "xclock/bl/" not in xres1
    assert "XLogo/BL*" not in xres1
    assert "XLogo*foreground:" in xres1
    default_tokens = theme.palette(theme.default_polarity).tokens
    assert f"oclock*jewel: {default_tokens['link']}" in xres1
    assert f"oclock*hour: {default_tokens['warn']}" in xres1

    i3_cfg = render_i3_colors(theme)
    assert i3_cfg == render_i3_colors(theme)
    assert "{" not in i3_cfg and "}" not in i3_cfg
    assert "client.focused" in i3_cfg
    assert "$i3wm_bground" in i3_cfg
    for marker in (
        "$i3wm_bar_focus_bd",
        "$i3wm_bar_active_bg",
        "$i3wm_bar_inactive_fg",
        "$i3wm_bar_urgent_bg",
    ):
        assert marker in i3_cfg
    for line in i3_cfg.splitlines():
        if line.startswith("set "):
            parts = line.split()
            assert len(parts) == 3 and parts[1].startswith("$")
            assert re.fullmatch(r"#[0-9A-Fa-f]{6}", parts[2]), line

    dmenu_sh = render_dmenu_env(theme)
    assert dmenu_sh == render_dmenu_env(theme)
    assert "DMENU_COLOR_ARGS=" in dmenu_sh
    dmenu_file = tmp_path / "dmenu.sh"
    dmenu_file.write_text(dmenu_sh, encoding="utf-8")
    subprocess.run(["bash", "-n", str(dmenu_file)], check=True)

    tmux_cfg = render_tmux_colors(theme)
    assert tmux_cfg == render_tmux_colors(theme)
    for marker in (
        "@chauvet_accent",
        "@chauvet_on_accent",
        "@c_ok",
        "@c_bg",
        "status-style",
        "mode-style",
        "display-panes-active-colour",
        "window-status-current-style",
    ):
        assert marker in tmux_cfg

    vim_dual = render_vim_colorscheme(theme)
    assert vim_dual == render_vim_colorscheme(theme)
    assert "if &background ==# 'light'" in vim_dual
    assert "set background=" not in vim_dual
    assert "guifg=#" in vim_dual and "ctermfg=" in vim_dual
    assert "$VIM_THEME_BG" in vim_dual
    assert "g:terminal_color_0" in vim_dual
    vim_dark = render_vim_colorscheme(theme, polarity="dark")
    assert "set background=dark" in vim_dark

    airline_cfg = render_vim_airline(theme)
    assert airline_cfg == render_vim_airline(theme)
    slug = theme.id.replace("-", "_")
    assert f"g:airline#themes#{slug}#palette" in airline_cfg
    assert "if &background ==# 'light'" in airline_cfg
    assert "airline#themes#generate_color_map(" in airline_cfg
    airline_light = render_vim_airline(theme, polarity="light")
    assert "set background=light" in airline_light

    wal_raw = render_pywal_json(theme)
    assert wal_raw == render_pywal_json(theme)
    wal_data = json.loads(wal_raw)
    assert set(wal_data) == {"special", "colors"}
    assert set(wal_data["special"]) == {"background", "foreground", "cursor"}
    assert set(wal_data["colors"]) == {f"color{i}" for i in range(16)}
    hex_re = re.compile(r"^#[0-9A-F]{6}$")
    for val in (*wal_data["special"].values(), *wal_data["colors"].values()):
        assert hex_re.fullmatch(val)

    conky_lua = render_conky_lua(theme)
    assert conky_lua == render_conky_lua(theme)
    assert "return {" in conky_lua
    assert "default_color =" in conky_lua
    for idx in range(10):
        assert f"color{idx} =" in conky_lua
    assert '"#' not in conky_lua
    if shutil.which("luac"):
        conky_file = tmp_path / "conky-colors.lua"
        conky_file.write_text(conky_lua, encoding="utf-8")
        subprocess.run(["luac", "-p", str(conky_file)], check=True)

    shell_sh = render_shell_colors(theme)
    assert shell_sh == render_shell_colors(theme)
    for var in (
        "CHAUVET_BG=",
        "CHAUVET_OK=",
        "CHAUVET_WARN=",
        "CHAUVET_ERR=",
        "CHAUVET_FG_MUTED=",
    ):
        assert var in shell_sh
    shell_file = tmp_path / "colors.sh"
    shell_file.write_text(shell_sh, encoding="utf-8")
    subprocess.run(["bash", "-n", str(shell_file)], check=True)

    rofi_rasi = render_rofi_rasi(theme)
    assert rofi_rasi == render_rofi_rasi(theme)
    assert "* {" in rofi_rasi
    for prop in ("c-bg:", "c-paper:", "c-accent:", "c-on-accent:", "c-err:"):
        assert prop in rofi_rasi
    assert not re.search(r"^\s*border:", rofi_rasi, re.MULTILINE)


def test_bl_boron_preserves_host_ansi_colors():
    boron = load_theme(ROOT / "src" / "yrgb" / "theme-BunsenLabs-boron.srgb.yaml")
    xres = render_xresources_theme(boron, polarity="dark")
    assert "#define Color0  #2B454F" in xres
    assert "#define Color2  #4BBC97" in xres
    assert "#define ColorBg #1E2B2E" in xres
    assert "#define ColorFg #D7E8E8" in xres

    wal_data = json.loads(render_pywal_json(boron, polarity="dark"))
    assert wal_data["special"]["background"] == "#1E2B2E"
    assert wal_data["special"]["foreground"] == "#D7E8E8"
    assert wal_data["colors"]["color0"] == "#2B454F"
    assert wal_data["colors"]["color2"] == "#4BBC97"


def test_export_desktop_bundle_and_cli(tmp_path: Path, capsys):
    boron_path = ROOT / "src" / "yrgb" / "theme-BunsenLabs-boron.srgb.yaml"
    boron = load_theme(boron_path)

    out_dir = tmp_path / "bl-boron"
    written = export_desktop_bundle(boron, out_dir)
    assert [p.name for p in written] == [
        "palette.xdef",
        "Xresources.theme",
        "i3-colors.conf",
        "dmenu.sh",
        "tmux-colors.conf",
        "pywal.json",
        "conky-colors.lua",
        "colors.sh",
        "rofi-colors.rasi",
        "vim-colors.vim",
        "vim-airline.vim",
    ]
    for path in written:
        assert path.is_file()

    cli_dir = tmp_path / "cli-nord"
    main(["export", "desktop", str(ROOT / "src" / "yrgb" / "theme-Nord.srgb.yaml"), "-o", str(cli_dir)])
    out = capsys.readouterr().out
    assert "Xresources.theme" in out
    assert (cli_dir / "i3-colors.conf").is_file()
    assert (cli_dir / "pywal.json").is_file()
    assert (cli_dir / "conky-colors.lua").is_file()
    assert (cli_dir / "colors.sh").is_file()
    assert (cli_dir / "rofi-colors.rasi").is_file()
    assert (cli_dir / "vim-colors.vim").is_file()
    assert (cli_dir / "vim-airline.vim").is_file()

    main(["export", "desktop", str(boron_path), "--target", "dmenu", "--polarity", "light"])
    dmenu_out = capsys.readouterr().out
    assert "CHAUVET_POLARITY='light'" in dmenu_out

    main(["export", "desktop", str(boron_path), "--target", "pywal", "--polarity", "dark"])
    wal_out = json.loads(capsys.readouterr().out)
    assert wal_out["special"]["background"] == "#1E2B2E"

    main(["export", "desktop", str(boron_path), "--target", "conky", "--polarity", "dark"])
    conky_out = capsys.readouterr().out
    assert 'default_color = "D7E8E8"' in conky_out
    assert 'color6 = "4FD5A9"' in conky_out
    assert 'color7 = "4BBC97"' in conky_out

    main(["export", "desktop", str(boron_path), "--target", "shell", "--polarity", "dark"])
    shell_out = capsys.readouterr().out
    assert "CHAUVET_OK='#4FD5A9'" in shell_out
    assert "CHAUVET_ERR='#D54F53'" in shell_out

    main(["export", "desktop", str(boron_path), "--target", "rofi", "--polarity", "dark"])
    rofi_out = capsys.readouterr().out
    assert "c-accent:        #4FD5A9;" in rofi_out

    main(["export", "desktop", str(boron_path), "--target", "vim", "--polarity", "dark"])
    vim_out = capsys.readouterr().out
    assert 'let g:colors_name = "bl_boron"' in vim_out
    assert "set background=dark" in vim_out

    main(["export", "desktop", str(boron_path), "--target", "vim-airline", "--polarity", "light"])
    air_out = capsys.readouterr().out
    assert "g:airline#themes#bl_boron#palette" in air_out
    assert "set background=light" in air_out


def test_rgb24_to_xterm256():
    assert rgb24_to_xterm256((0, 0, 0)) == 16
    assert rgb24_to_xterm256((255, 255, 255)) == 231
    assert rgb24_to_xterm256((255, 135, 0)) in range(16, 256)
    for val in range(0, 256, 17):
        idx = rgb24_to_xterm256((val, 255 - val, val // 2))
        assert 16 <= idx <= 255


def test_export_desktop_dual_bundle_and_cli(tmp_path: Path, capsys):
    chauvet_path = ROOT / "src" / "yrgb" / "theme-Chauvet.srgb.yaml"
    plan9_path = ROOT / "src" / "yrgb" / "theme-Plan9.srgb.yaml"

    chauvet_dir = tmp_path / "chauvet"
    written = export_desktop_dual_bundle(load_theme(chauvet_path), chauvet_dir)
    assert len(written) == 23
    assert (chauvet_dir / "default").readlink() == Path("dark")
    assert "(chauvet / dark)" in (chauvet_dir / "dark" / "Xresources.theme").read_text(encoding="utf-8")
    assert "(chauvet / light)" in (chauvet_dir / "light" / "Xresources.theme").read_text(encoding="utf-8")
    for pol in ("dark", "light"):
        for fname in (
            "palette.xdef",
            "Xresources.theme",
            "i3-colors.conf",
            "dmenu.sh",
            "tmux-colors.conf",
            "pywal.json",
            "conky-colors.lua",
            "colors.sh",
            "rofi-colors.rasi",
            "vim-colors.vim",
            "vim-airline.vim",
        ):
            assert (chauvet_dir / pol / fname).is_file()

    plan9_dir = tmp_path / "plan9"
    main(["export", "desktop", str(plan9_path), "--polarity", "both", "-o", str(plan9_dir)])
    out = capsys.readouterr().out
    assert "light/conky-colors.lua" in out
    assert (plan9_dir / "default").readlink() == Path("light")

    with pytest.raises(SystemExit):
        main([
            "export",
            "desktop",
            str(plan9_path),
            "--polarity",
            "both",
            "--target",
            "pywal",
            "-o",
            "-",
        ])
