"""Tests for pure-Python color science, multi-format I/O, chart, audit, and ramp."""

from __future__ import annotations

import json
import struct
import xml.etree.ElementTree as ET
from io import BytesIO, StringIO
from pathlib import Path

import pytest
from chauvettk.chart import render_svg_chart
from chauvettk.cli import main
from chauvettk.color import (
    best_text_color,
    contrast_ratio,
    lab_to_rgb24,
    oklch_ramp,
    oklch_to_rgb24,
    rgb24_to_lab,
    rgb24_to_oklch,
    rgbhex_to_lab,
    wcag_grade,
)
from chauvettk.formats import (
    dumps_ase,
    dumps_css,
    dumps_gpa,
    dumps_gpl,
    dumps_xdef,
    loads_ase,
    loads_css,
    loads_gpa,
    loads_gpl,
    loads_xdef,
)
from chauvettk.gridutil import find_grid_dimensions
from chauvettk.rgbtxt import detect_swatch_format, dump_swatch_set, load_swatch_set
from chauvettk.swatch import RGBSwatch, SwatchError, SwatchSet

ROOT = Path(__file__).resolve().parents[3]


def _sample_set() -> SwatchSet:
    return SwatchSet(
        "Sample Boron",
        "1.0.0",
        "tester",
        description="Sample theme",
        swatches=[
            RGBSwatch("BunsenBoronBg", (30, 43, 46)),
            RGBSwatch("BunsenBoron2", (75, 188, 151), note="Greeny blue"),
            RGBSwatch("BunsenBoronFg", (215, 232, 232)),
        ],
    )


def test_color_math_lab_oklch_wcag_and_ramp():
    white_lab = rgb24_to_lab((255, 255, 255))
    black_lab = rgb24_to_lab((0, 0, 0))
    assert white_lab.l == pytest.approx(100.0, abs=0.05)
    assert black_lab.l == pytest.approx(0.0, abs=0.05)
    assert rgbhex_to_lab("#FF8700").lab_l == pytest.approx(rgb24_to_lab((255, 135, 0)).l, abs=1e-6)

    for rgb in ((0, 0, 0), (255, 255, 255), (75, 188, 151), (255, 135, 0), (94, 129, 172)):
        lab = rgb24_to_lab(rgb)
        assert lab_to_rgb24(lab.l, lab.a, lab.b) == rgb
        ok = rgb24_to_oklch(rgb)
        assert oklch_to_rgb24(ok.l, ok.c, ok.h) == rgb

    # Out-of-gamut high chroma gets clamped safely into 0..255
    clamped = oklch_to_rgb24(0.7, 0.9, 160.0)
    assert all(0 <= ch <= 255 for ch in clamped)

    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=0.01)
    assert contrast_ratio((75, 188, 151), (75, 188, 151)) == pytest.approx(1.0, abs=1e-6)
    assert wcag_grade(7.2) == "AAA"
    assert wcag_grade(4.6) == "AA"
    assert wcag_grade(3.2) == "AA-large"
    assert wcag_grade(2.5) == "FAIL"
    assert best_text_color((30, 43, 46)) == "#FFFFFF"
    assert best_text_color((215, 232, 232)) == "#111111"

    ramp = oklch_ramp((75, 188, 151), steps=7, l_min=0.18, l_max=0.92)
    assert len(ramp) == 7
    lightnesses = [ok.l for _, ok in ramp]
    assert lightnesses == sorted(lightnesses)


def test_detect_new_formats():
    assert detect_swatch_format("x.gpl") == "gpl"
    assert detect_swatch_format("x.gpa") == "gpa"
    assert detect_swatch_format("x.ase") == "ase"
    assert detect_swatch_format("x.xdef") == "xdef"
    assert detect_swatch_format("Xresources") == "xdef"
    assert detect_swatch_format("theme.css") == "css"


def test_gpl_round_trip_and_duplicates():
    doc = _sample_set()
    text = dumps_gpl(doc)
    assert text.startswith("GIMP Palette\nName: Sample Boron\n")
    back = loads_gpl(text, origin="sample.gpl")
    assert back.name == "Sample Boron"
    assert [(s.name, s.rgb) for s in back.swatches] == [(s.name, s.rgb) for s in doc.swatches]

    dup_gpl = "GIMP Palette\nName: Dups\n#\n10 20 30\tDark grey\n40 50 60\tDark grey\n"
    dup_doc = loads_gpl(dup_gpl)
    assert [s.name for s in dup_doc.swatches] == ["Dark grey", "Dark grey_2"]


def test_gpa_round_trip_and_sniff(tmp_path):
    doc = _sample_set()
    raw = dumps_gpa(doc)
    assert raw.startswith(b"GPA version 0.2\x00")
    back = loads_gpa(raw, origin="boron.gpa")
    assert [(s.name, s.rgb) for s in back.swatches] == [(s.name, s.rgb) for s in doc.swatches]

    # Extensionless GPA file sniffed by magic bytes
    extless = tmp_path / "blboron"
    extless.write_bytes(raw)
    loaded = load_swatch_set(extless)
    assert loaded.name == "blboron"
    assert [s.hex for s in loaded.swatches] == [s.hex for s in doc.swatches]

    with pytest.raises(SwatchError, match="not a Gpick GPA"):
        loads_gpa(b"NOTGPA")


def test_ase_round_trip_and_color_models(tmp_path):
    doc = _sample_set()
    raw = dumps_ase(doc)
    assert raw.startswith(b"ASEF")
    back = loads_ase(raw, origin="boron.ase")
    assert [(s.name, s.rgb) for s in back.swatches] == [(s.name, s.rgb) for s in doc.swatches]

    # Synthetic ASE with group header + GRAY + CMYK + LAB blocks
    grp_name = "TestGroup\x00".encode("utf-16-be")
    grp_block = struct.pack(">H", len("TestGroup") + 1) + grp_name
    gray_name = "MidGray\x00".encode("utf-16-be")
    gray_block = struct.pack(">H", len("MidGray") + 1) + gray_name + b"GRAY" + struct.pack(">fH", 0.5, 0)
    cmyk_name = "CyanInk\x00".encode("utf-16-be")
    cmyk_block = struct.pack(">H", len("CyanInk") + 1) + cmyk_name + b"CMYK" + struct.pack(">4fH", 1.0, 0.0, 0.0, 0.0, 0)
    lab_name = "WhiteLab\x00".encode("utf-16-be")
    lab_block = struct.pack(">H", len("WhiteLab") + 1) + lab_name + b"LAB " + struct.pack(">3fH", 1.0, 0.0, 0.0, 0)

    ase_bytes = (
        b"ASEF"
        + struct.pack(">HHI", 1, 0, 5)
        + struct.pack(">HI", 0xC001, len(grp_block)) + grp_block
        + struct.pack(">HI", 0x0001, len(gray_block)) + gray_block
        + struct.pack(">HI", 0x0001, len(cmyk_block)) + cmyk_block
        + struct.pack(">HI", 0x0001, len(lab_block)) + lab_block
        + struct.pack(">HI", 0xC002, 0)
    )
    parsed = load_swatch_set(BytesIO(ase_bytes))
    assert parsed.name == "TestGroup"
    assert [(s.name, s.rgb) for s in parsed.swatches] == [
        ("MidGray", (128, 128, 128)),
        ("CyanInk", (0, 255, 255)),
        ("WhiteLab", (255, 255, 255)),
    ]

    with pytest.raises(SwatchError, match="ASEF"):
        loads_ase(b"BAD!")


def test_xdef_and_css_round_trips_and_sniff(tmp_path):
    doc = _sample_set()

    xdef_txt = dumps_xdef(doc)
    assert "#define BunsenBoronBg" in xdef_txt
    assert "#1E2B2E" in xdef_txt
    xdef_back = loads_xdef(xdef_txt)
    assert xdef_back.name == "Sample Boron"
    assert [(s.name, s.rgb, s.note) for s in xdef_back.swatches] == [
        (s.name, s.rgb, s.note) for s in doc.swatches
    ]

    # Extensionless xdef sniffed automatically
    no_ext = tmp_path / "palette_x11"
    no_ext.write_text("#define AccentOne #4BBC97\n#define Ignored 123\n", encoding="utf-8")
    sniffed_xdef = load_swatch_set(no_ext)
    assert sniffed_xdef.swatches[0] == RGBSwatch("AccentOne", "#4BBC97")

    css_txt = dumps_css(doc)
    assert "--bunsen-boron-bg: #1e2b2e;" in css_txt
    assert "--bunsen-boron2: #4bbc97;" in css_txt
    css_back = loads_css(css_txt)
    assert css_back.name == "Sample Boron"
    assert [s.hex for s in css_back.swatches] == [s.hex for s in doc.swatches]

    sniffed_css = load_swatch_set(StringIO(":root {\n  --ink: #112233;\n}\n"))
    assert sniffed_css.swatches[0] == RGBSwatch("ink", "#112233")


def test_gridutil_and_deterministic_svg_chart():
    for count in (1, 16, 17, 20, 23, 27):
        rows, cols = find_grid_dimensions(count, (4, 3))
        assert rows * cols >= count
    assert find_grid_dimensions(0, (4, 3)) == (0, 0)

    doc = load_swatch_set(ROOT / "src" / "rgbtab" / "BunsenLabs-boron.rgb.tsv")
    svg1 = render_svg_chart(doc, metrics=("rgbhex", "oklch", "wcag"))
    svg2 = render_svg_chart(doc, metrics=("rgbhex", "oklch", "wcag"))
    assert svg1 == svg2
    root = ET.fromstring(svg1)
    assert root.tag.endswith("svg")
    assert "BunsenBoronTitleBarBg" in svg1
    assert "#78CC96" in svg1


def test_cli_convert_chart_audit_and_ramp(tmp_path, capsys):
    src = ROOT / "src" / "rgbtab" / "BunsenLabs-boron.rgb.tsv"

    # convert to all new formats
    for ext in ("gpl", "gpa", "ase", "xdef", "css"):
        out = tmp_path / f"boron.{ext}"
        main(["convert", str(src), str(out)])
        reloaded = load_swatch_set(out)
        assert len(reloaded.swatches) == 20

    # chart CLI
    svg_out = tmp_path / "boron.svg"
    main(["chart", str(src), str(svg_out), "--cols", "5", "--metrics", "rgbhex,lab"])
    svg_text = svg_out.read_text(encoding="utf-8")
    assert ET.fromstring(svg_text).tag.endswith("svg")

    # audit CLI (text + JSON)
    main(["audit", str(src), "--bg", "BunsenBoronBg", "--bg", "#F6FAFA", "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["count"] == 20
    by_name = {row["name"]: row for row in report["swatches"]}
    assert by_name["BunsenBoronFg"]["contrasts"]["BunsenBoronBg(#1E2B2E)"]["grade"] == "AAA"

    # ramp CLI from hex -> css
    ramp_css = tmp_path / "ramp.css"
    main(["ramp", "#4BBC97", "--steps", "5", "--name", "Mint", "-o", str(ramp_css)])
    ramp_doc = load_swatch_set(ramp_css)
    assert len(ramp_doc.swatches) == 5

    # ramp CLI from palette file + swatch name -> json stdout
    main(["ramp", str(src), "--swatch", "BunsenBoron2", "--steps", "4", "--format", "json"])
    ramp_payload = json.loads(capsys.readouterr().out)
    assert len(ramp_payload["swatches"]) == 4

    # dump_swatch_set stdout for binary format raises only if misused? No, writes bytes cleanly
    buf = BytesIO()
    dump_swatch_set(_sample_set(), buf, fmt="ase")
    assert buf.getvalue().startswith(b"ASEF")


def test_host_bl_boron_xdef_loads_if_present():
    host_bl = Path("/mnt/25-5/src/local/conf-mpe+current/etc/X11/palette/bl_boron")
    if not host_bl.is_file():
        pytest.skip("host conf-mpe bl_boron not present")
    doc = load_swatch_set(host_bl)
    names = {sw.name: sw.hex for sw in doc.swatches}
    assert names["BunsenBoronBg"] == "1E2B2E"
    assert names["BunsenBoronTitleBarBg"] == "78CC96"
    assert len(doc.swatches) == 20
