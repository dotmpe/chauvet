"""Tests for deterministic OKLCH SVG wallpaper generation."""

from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from chauvettk import (
    WALLPAPER_PROFILES,
    WALLPAPER_STYLES,
    WALLPAPER_TINTS,
    SwatchError,
    build_oklch_lut,
    grade_wallpaper_image,
    load_theme,
    parse_size,
    render_wallpaper_svg,
)
from chauvettk.cli import main
from chauvettk.color import rgb24_to_oklch

REPO_ROOT = Path(__file__).resolve().parents[3]
THEME_FILES = sorted((REPO_ROOT / "src" / "yrgb").glob("theme-*.srgb.yaml"))


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("1920x1080", (1920, 1080)),
        ("2560X1440", (2560, 1440)),
        (" 1366x768 ", (1366, 768)),
        ("64x64", (64, 64)),
    ],
)
def test_parse_size_valid(spec: str, expected: tuple[int, int]) -> None:
    assert parse_size(spec) == expected


@pytest.mark.parametrize("spec", ["abc", "0x1080", "-10x20", "10x10", "1920", "1920x99999"])
def test_parse_size_invalid(spec: str) -> None:
    with pytest.raises(SwatchError):
        parse_size(spec)


def test_theme_files_present() -> None:
    assert len(THEME_FILES) >= 5


@pytest.mark.parametrize("theme_path", THEME_FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("polarity", ["dark", "light"])
@pytest.mark.parametrize("style", WALLPAPER_STYLES)
def test_render_wallpaper_svg_all_themes_styles_polarities(
    theme_path: Path, polarity: str, style: str
) -> None:
    theme = load_theme(theme_path)
    svg = render_wallpaper_svg(theme, polarity=polarity, style=style, width=1280, height=720)
    svg_again = render_wallpaper_svg(theme, polarity=polarity, style=style, width=1280, height=720)

    assert svg == svg_again
    assert "<feGaussianBlur" not in svg
    assert "<feTurbulence" not in svg

    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert root.attrib["width"] == "1280"
    assert root.attrib["height"] == "720"
    assert root.attrib["viewBox"] == "0 0 1280 720"
    assert root.attrib["data-theme"] == theme.id
    assert root.attrib["data-polarity"] == polarity
    assert root.attrib["data-style"] == style


def test_render_wallpaper_invalid_inputs() -> None:
    theme = load_theme(THEME_FILES[0])
    with pytest.raises(SwatchError):
        render_wallpaper_svg(theme, style="plasma")
    with pytest.raises(SwatchError):
        render_wallpaper_svg(theme, width=32, height=1080)
    with pytest.raises(SwatchError):
        render_wallpaper_svg(theme, width=1920, height=16)


def test_cli_wallpaper_file_and_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    theme_path = str(THEME_FILES[0])
    out_svg = tmp_path / "wall.svg"

    main([
        "wallpaper",
        theme_path,
        str(out_svg),
        "--polarity",
        "dark",
        "--style",
        "aura",
        "--size",
        "1024x576",
    ])
    written = out_svg.read_text(encoding="utf-8")
    root = ET.fromstring(written)
    assert root.attrib["width"] == "1024"
    assert root.attrib["height"] == "576"
    assert root.attrib["data-style"] == "aura"

    main([
        "wallpaper",
        theme_path,
        "-",
        "--polarity",
        "dark",
        "--style",
        "aura",
        "--size",
        "1024x576",
    ])
    captured = capsys.readouterr()
    assert captured.out == written


def test_cli_wallpaper_rejects_stdout_with_png(capsys: pytest.CaptureFixture[str]) -> None:
    theme_path = str(THEME_FILES[0])
    with pytest.raises(SystemExit) as exc:
        main(["wallpaper", theme_path, "-", "--png", "/tmp/unused.png"])
    assert exc.value.code == 1
    assert "--png requires an SVG file path" in capsys.readouterr().err


@pytest.mark.parametrize("theme_path", THEME_FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("polarity", ["dark", "light"])
@pytest.mark.parametrize("profile", WALLPAPER_PROFILES)
@pytest.mark.parametrize("tint", WALLPAPER_TINTS)
def test_build_oklch_lut_all_themes_polarities_tints(
    theme_path: Path, polarity: str, profile: str, tint: str
) -> None:
    theme = load_theme(theme_path)
    lut = build_oklch_lut(theme, polarity=polarity, profile=profile, tint=tint)
    lut_again = build_oklch_lut(theme, polarity=polarity, profile=profile, tint=tint)

    assert lut == lut_again
    assert len(lut) == 256
    assert all(
        len(rgb) == 3 and all(0 <= ch <= 255 for ch in rgb)
        for rgb in lut
    )

    l_start = rgb24_to_oklch(lut[0]).l
    l_end = rgb24_to_oklch(lut[-1]).l
    if profile == "backdrop":
        if polarity == "dark":
            assert l_start < l_end < 0.75
        else:
            assert l_start > l_end > 0.45
    else:
        backdrop_lut = build_oklch_lut(
            theme, polarity=polarity, profile="backdrop", tint=tint
        )
        root_span = abs(l_end - l_start)
        backdrop_span = abs(
            rgb24_to_oklch(backdrop_lut[-1]).l - rgb24_to_oklch(backdrop_lut[0]).l
        )
        assert root_span > backdrop_span
        if polarity == "dark":
            assert l_start < l_end < 0.97
        else:
            assert l_start > l_end > 0.15


def test_build_oklch_lut_contrast_and_errors() -> None:
    theme = load_theme(THEME_FILES[0])
    low = build_oklch_lut(theme, polarity="dark", contrast=0.4)
    high = build_oklch_lut(theme, polarity="dark", contrast=0.9)
    low_span = rgb24_to_oklch(low[-1]).l - rgb24_to_oklch(low[0]).l
    high_span = rgb24_to_oklch(high[-1]).l - rgb24_to_oklch(high[0]).l
    assert low_span < high_span

    with pytest.raises(SwatchError):
        build_oklch_lut(theme, profile="vivid")
    with pytest.raises(SwatchError):
        build_oklch_lut(theme, tint="neon")
    with pytest.raises(SwatchError):
        build_oklch_lut(theme, contrast=0.05)
    with pytest.raises(SwatchError):
        build_oklch_lut(theme, contrast=1.5)
    with pytest.raises(SwatchError):
        build_oklch_lut(theme, steps=1)


def _write_gradient_ppm(path: Path, width: int = 32, height: int = 18) -> None:
    header = f"P6\n{width} {height}\n255\n".encode("ascii")
    data = bytearray()
    for y in range(height):
        for x in range(width):
            v = round(255 * (0.6 * (x / max(1, width - 1)) + 0.4 * (y / max(1, height - 1))))
            data.extend((v, v, v))
    path.write_bytes(header + bytes(data))


@pytest.mark.skipif(shutil.which("convert") is None, reason="ImageMagick convert not installed")
def test_grade_wallpaper_image_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "grad.ppm"
    _write_gradient_ppm(src)
    theme_path = THEME_FILES[0]
    theme = load_theme(theme_path)

    out_direct = tmp_path / "direct.png"
    grade_wallpaper_image(
        theme,
        src,
        out_direct,
        polarity="dark",
        width=160,
        height=90,
        contrast=0.7,
        tint="accent",
    )
    raw_direct = out_direct.read_bytes()
    assert raw_direct.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(raw_direct) > 100

    out_cli = tmp_path / "cli.png"
    main([
        "wallpaper",
        str(theme_path),
        str(out_cli),
        "--image",
        str(src),
        "--polarity",
        "light",
        "--profile",
        "root",
        "--tint",
        "link",
        "--size",
        "160x90",
    ])
    raw_cli = out_cli.read_bytes()
    assert raw_cli.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(raw_cli) > 100

    out_backdrop = tmp_path / "backdrop.png"
    main([
        "wallpaper",
        str(theme_path),
        str(out_backdrop),
        "--image",
        str(src),
        "--polarity",
        "dark",
        "--profile",
        "backdrop",
        "--size",
        "160x90",
    ])
    raw_backdrop = out_backdrop.read_bytes()
    assert raw_backdrop.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(raw_backdrop) > 100

    with pytest.raises(SystemExit) as exc1:
        main(["wallpaper", str(theme_path), "-", "--image", str(src)])
    assert exc1.value.code == 1
    assert "--image requires an output file path" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc2:
        main([
            "wallpaper",
            str(theme_path),
            str(tmp_path / "bad.png"),
            "--image",
            str(src),
            "--png",
            str(tmp_path / "bad2.png"),
        ])
    assert exc2.value.code == 1
    assert "--png cannot be combined with --image" in capsys.readouterr().err
