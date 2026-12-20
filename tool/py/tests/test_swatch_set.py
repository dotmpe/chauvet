import json
from io import StringIO
from pathlib import Path

import pytest
from chauvettk import RGBSwatch as ExportedSwatch
from chauvettk.cli import main
from chauvettk.rgbtxt import (
    detect_swatch_format,
    dump_swatch_set,
    load_swatch_set,
    read_rgbtxt_datalines_fl,
)
from chauvettk.swatch import RGBSwatch, SwatchError, SwatchSet

ROOT = Path(__file__).resolve().parents[3]

INDEXED = """\
; @version: 0.0.1-dev
; @author: .mpe
; @name: Chauvet 256
; @description: Bright orange
; @baseColor: dark
; @colorSpaceName: sRGB
; @UUID: a2584019-ef05-4989-b06a-905edfbd1f06
; @mood: warm
;; Extended rgb.txt file. Normal X11 rgb.txt has r/g/b cols followed by

255 135 0\tDarkOrange\tFF8700\t207\t208
255 248 220\tCornsilk1\tFFF8DC\t228\t230\tPale beige
"""

EXPECTED_TSV = """\
; @version: 0.0.1-dev
; @author: .mpe
; @name: Chauvet 256
; @description: Bright orange
; @baseColor: dark
; @colorSpaceName: sRGB
; @UUID: a2584019-ef05-4989-b06a-905edfbd1f06
; @mood: warm

255 135 0\tDarkOrange\tFF8700
255 248 220\tCornsilk1\tFFF8DC\tPale beige
"""

CLASSIC = "255 135 0\t\tlight goldenrod\n255 248 220\t\tCornsilk1\n"


def test_same_color_from_hex_and_tuple():
    from_hex = RGBSwatch("DarkOrange", "ff8700")
    from_hash = RGBSwatch("DarkOrange", "#FF8700")
    from_tuple = RGBSwatch("DarkOrange", (255, 135, 0))
    both = RGBSwatch("DarkOrange", hex="ff8700", rgb=(255, 135, 0))
    assert from_hex == from_hash == from_tuple == both
    assert from_hex.hex == "FF8700"
    assert from_hex.rgb == (255, 135, 0)
    assert from_hex != RGBSwatch("DarkOrange", (255, 135, 0), note="warm")


@pytest.mark.parametrize("color", ["fff", "#fff", "ff8700ff", "ff870", "gggggg"])
def test_reject_bad_hex(color):
    with pytest.raises(SwatchError):
        RGBSwatch("C", color)


@pytest.mark.parametrize(
    "rgb",
    [(256, 0, 0), (-1, 0, 0), (1.5, 0, 0), (True, 0, 0), (0, 0), (0, 0, 0, 1)],
)
def test_reject_bad_rgb(rgb):
    with pytest.raises(SwatchError):
        RGBSwatch("C", rgb)


def test_reject_mismatched_pair_and_missing_color():
    with pytest.raises(SwatchError, match="do not match"):
        RGBSwatch("DarkOrange", hex="ff8700", rgb=(0, 0, 0))
    with pytest.raises(SwatchError, match="needs a hex"):
        RGBSwatch("DarkOrange")
    with pytest.raises(SwatchError, match="needs a name"):
        RGBSwatch("  ", "ff0000")


def test_reject_incomplete_or_duplicate_set():
    with pytest.raises(SwatchError, match="a name"):
        SwatchSet("", "1", "A")
    with pytest.raises(SwatchError, match="a version"):
        SwatchSet("N", "", "A")
    with pytest.raises(SwatchError, match="an author"):
        SwatchSet("N", "1", " ")
    with pytest.raises(SwatchError, match="duplicate swatch name"):
        SwatchSet(
            "N",
            "1",
            "A",
            swatches=[RGBSwatch("C", "ff0000"), RGBSwatch("C", "00ff00")],
        )


def test_json_round_trip_omits_empty_keys_and_keeps_order():
    document = SwatchSet(
        "N",
        "1",
        "A",
        swatches=[
            RGBSwatch("First", (255, 135, 0)),
            RGBSwatch("Second", (255, 248, 220), note="Pale beige"),
        ],
    )
    payload = document.to_dict()
    assert "description" not in payload
    assert "baseColor" not in payload
    assert "id" not in payload
    assert "extra" not in payload
    assert payload["colorSpaceName"] == "sRGB"
    assert "hex" not in payload["swatches"][0]
    assert "note" not in payload["swatches"][0]
    assert payload["swatches"][1]["note"] == "Pale beige"
    assert payload["swatches"][0]["rgb"] == [255, 135, 0]
    again = SwatchSet.from_json(document.to_json())
    assert [swatch.name for swatch in again.swatches] == ["First", "Second"]
    assert again == document
    assert ExportedSwatch is RGBSwatch


def test_json_rejects_unknown_fields():
    text = '{"name":"N","version":"1","author":"A","swatches":[],"hex":"ff0000"}\n'
    with pytest.raises(SwatchError, match="unknown color set fields"):
        SwatchSet.from_json(text)


def test_existing_reader_keeps_classic_double_tab():
    rows = read_rgbtxt_datalines_fl(StringIO("255 135 0\t\tDarkOrange\n"))
    assert rows == [((255, 135, 0), "DarkOrange")]


def test_detect_format_from_suffix():
    assert detect_swatch_format("theme.rgb.tsv") == "rgbtsv"
    assert detect_swatch_format("theme.rgb.txt") == "rgbtsv"
    assert detect_swatch_format("dir/rgb.txt") == "rgbtxt"
    assert detect_swatch_format("theme.json") == "json"
    assert detect_swatch_format("colors.dat") is None
    assert detect_swatch_format("-") is None


def test_classic_round_trip_uses_double_tab():
    document = load_swatch_set(StringIO(CLASSIC), fmt="rgbtxt", origin="rgb.txt")
    assert document.name == "rgb"
    assert document.version == "0"
    assert document.author == "-"
    assert document.swatches[0].name == "light goldenrod"
    assert document.swatches[0].rgb == (255, 135, 0)
    written = StringIO()
    dump_swatch_set(document, written, fmt="rgbtxt")
    assert written.getvalue() == CLASSIC
    assert "\t\t" in written.getvalue()


def test_chauvet_header_round_trip_drops_index_columns():
    document = load_swatch_set(StringIO(INDEXED), fmt="rgbtsv")
    assert document.name == "Chauvet 256"
    assert document.id == "a2584019-ef05-4989-b06a-905edfbd1f06"
    assert document.extra["mood"] == "warm"
    assert document.swatches[0].note is None
    assert document.swatches[1].note == "Pale beige"
    written = StringIO()
    dump_swatch_set(document, written, fmt="rgbtsv")
    assert written.getvalue() == EXPECTED_TSV
    assert "207" not in written.getvalue()
    again = load_swatch_set(StringIO(written.getvalue()), fmt="rgbtsv")
    assert again == document


def test_hex_column_must_match_rgb():
    text = """\
; @version: 1
; @author: a
; @name: N

255 135 0\tDarkOrange\t000000
"""
    with pytest.raises(SwatchError, match="does not match"):
        load_swatch_set(StringIO(text), fmt="rgbtsv")


def test_rgbtsv_requires_envelope_and_unique_names():
    missing = "; @name: N\n; @version: 1\n\n1 2 3\tC\t010203\n"
    with pytest.raises(SwatchError, match="author"):
        load_swatch_set(StringIO(missing), fmt="rgbtsv")
    duplicate = """\
; @version: 1
; @author: a
; @name: Dup

1 2 3\tSame\t010203
4 5 6\tSame\t040506
"""
    with pytest.raises(SwatchError, match="duplicate swatch name"):
        load_swatch_set(StringIO(duplicate), fmt="rgbtsv")


def test_suffix_wins_over_format_flag(tmp_path):
    path = tmp_path / "in.rgb.tsv"
    path.write_text(INDEXED)
    document = load_swatch_set(path, fmt="json")
    assert document.name == "Chauvet 256"
    dest = tmp_path / "out.rgb.tsv"
    dump_swatch_set(document, dest, fmt="json")
    text = dest.read_text()
    assert text.startswith("; @version:")
    assert not text.lstrip().startswith("{")


def test_load_chauvet_palette_file():
    document = load_swatch_set(ROOT / "src" / "rgbtab" / "Chauvet.rgb.tsv")
    assert document.name == "Chauvet 256"
    assert document.version == "0.0.1-dev"
    assert document.author == ".mpe"
    assert document.description == "Bright orange"
    assert document.base_color == "dark"
    assert document.color_space_name == "sRGB"
    assert document.id == "a2584019-ef05-4989-b06a-905edfbd1f06"
    by_name = {swatch.name: swatch for swatch in document.swatches}
    assert by_name["DarkOrange"].hex == "FF8700"
    assert by_name["DarkOrange"].note is None
    assert by_name["Cornsilk1"].rgb == (255, 248, 220)
    assert by_name["Cornsilk1"].note == "Pale beige"
    assert by_name["Gold1"].note == "Bold warm yellow"
    assert by_name["LightSlateGray"].note == "Blue-green tinted medium grey"


def test_load_stdin(monkeypatch):
    monkeypatch.setattr("chauvettk.rgbtxt.sys.stdin", StringIO(CLASSIC))
    document = load_swatch_set("-", fmt="rgbtxt")
    assert document.name == "untitled"
    assert document.swatches[0].name == "light goldenrod"


def test_cli_show_and_convert(tmp_path, capsys):
    source = tmp_path / "in.rgb.tsv"
    source.write_text(INDEXED)
    main(["show", str(source)])
    shown = capsys.readouterr().out
    assert "name: Chauvet 256\n" in shown
    assert "version: 0.0.1-dev\n" in shown
    assert "count: 2\n" in shown
    assert "DarkOrange #FF8700\n" in shown
    assert "Cornsilk1 #FFF8DC\n" in shown
    assert "{" not in shown

    json_path = tmp_path / "out.json"
    main(["convert", str(source), str(json_path)])
    payload = json.loads(json_path.read_text())
    assert payload["swatches"][1]["note"] == "Pale beige"
    assert "hex" not in payload["swatches"][0]

    classic_path = tmp_path / "rgb.txt"
    main(["convert", str(json_path), str(classic_path)])
    classic_text = classic_path.read_text()
    assert "\t\t" in classic_text
    assert "Pale beige" not in classic_text
    restored = load_swatch_set(classic_path)
    assert [swatch.rgb for swatch in restored.swatches] == [
        (255, 135, 0),
        (255, 248, 220),
    ]

    back = tmp_path / "back.rgb.tsv"
    main(["convert", str(json_path), str(back)])
    round_trip = load_swatch_set(back)
    assert round_trip.swatches[1].note == "Pale beige"
    assert round_trip.extra["mood"] == "warm"
    assert round_trip.id == "a2584019-ef05-4989-b06a-905edfbd1f06"


def test_cli_convert_stdout_json_and_errors(tmp_path, capsys):
    source = tmp_path / "in.rgb.tsv"
    source.write_text(INDEXED)
    main(["convert", str(source), "-", "--format", "json"])
    out = capsys.readouterr().out
    assert out.lstrip().startswith("{")
    assert json.loads(out)["name"] == "Chauvet 256"

    dest = tmp_path / "kept.rgb.tsv"
    main(["convert", str(source), str(dest), "--format", "json"])
    kept = dest.read_text()
    assert kept.startswith("; @version:")
    assert "{" not in kept

    with pytest.raises(SystemExit) as caught:
        main([])
    assert caught.value.code == 2

    bad = tmp_path / "rgb.txt"
    bad.write_text("255 0 0\t\tNope\t00FF00\n")
    with pytest.raises(SystemExit) as caught:
        main(["show", str(bad)])
    assert caught.value.code == 1
    assert "does not match" in capsys.readouterr().err


def test_cli_show_chauvet_palette(capsys):
    main(["show", str(ROOT / "src" / "rgbtab" / "Chauvet.rgb.tsv")])
    out = capsys.readouterr().out
    assert "name: Chauvet 256\n" in out
    assert "version: 0.0.1-dev\n" in out
    assert "DarkOrange #FF8700\n" in out
    assert "Cornsilk1 #FFF8DC\n" in out
    assert "{" not in out


def test_sniff_without_format():
    document = load_swatch_set(StringIO(INDEXED))
    assert document.name == "Chauvet 256"
    classic = load_swatch_set(StringIO(CLASSIC))
    assert classic.swatches[0].name == "light goldenrod"
    payload = SwatchSet("N", "1", "A", swatches=[RGBSwatch("C", "ff0000")]).to_json()
    assert load_swatch_set(StringIO(payload)).swatches[0].hex == "FF0000"
    with pytest.raises(SwatchError, match="cannot tell"):
        load_swatch_set(StringIO("not a palette\n"))


def test_grid_spacers_and_signed_indexes():
    text = """\
; @version: 1
; @author: a
; @name: Spacers

-
30 43 46\tBunsenBoronBg\t1E2B2E\t-7
7 54 66\tbase02\t073642\t-27\tDark bg
"""
    document = load_swatch_set(StringIO(text), fmt="rgbtsv")
    assert [s.name for s in document.swatches] == ["BunsenBoronBg", "base02"]
    assert document.swatches[0].note is None
    assert document.swatches[1].note == "Dark bg"

    bad = "; @version: 1\n; @author: a\n; @name: Bad\n\n-\tGhost\n"
    with pytest.raises(SwatchError, match="no RGB value"):
        load_swatch_set(StringIO(bad), fmt="rgbtsv")


def test_all_rgbtab_palettes_load_and_reconciled():
    files = sorted((ROOT / "src" / "rgbtab").glob("*.rgb.tsv"))
    assert len(files) == 14
    loaded = {}
    for path in files:
        doc = load_swatch_set(path)
        assert doc.name
        assert len(doc.swatches) > 0
        loaded[path.name] = {s.name: s for s in doc.swatches}

    assert len(loaded["Chauvet-oklch.rgb.tsv"]) == 31
    assert loaded["Chauvet-oklch.rgb.tsv"]["ChauvetOrange"].hex == "FD9033"
    assert loaded["Nord.rgb.tsv"]["nord10"].hex == "5E81AC"
    assert loaded["BunsenLabs-boron.rgb.tsv"]["BunsenBoronBarBg"].hex == "162022"
    assert loaded["BunsenLabs-boron.rgb.tsv"]["BunsenBoronTitleBarBg"].hex == "78CC96"
    assert loaded["BunsenLabs-boron-byhex.rgb.tsv"]["BunsenBoronBarBg"].hex == "162022"
    assert loaded["BunsenLabs-boron-byhex.rgb.tsv"]["BunsenBoronTitleBarBg"].hex == "78CC96"
    assert len(loaded["Plan9.rgb.tsv"]) == 17
    assert loaded["Plan9.rgb.tsv"]["LightCyan"].hex == "9EEFEF"
    assert len(loaded["i3wm.rgb.tsv"]) == 22
    assert loaded["i3wm.rgb.tsv"]["i3wm0"].hex == "4C7899"
    assert [loaded["Xterm16.rgb.tsv"][n].note for n in ("Maroon", "Green", "Olive", "Navy")] == [
        "color1",
        "color2",
        "color3",
        "color4",
    ]

