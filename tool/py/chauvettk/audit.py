"""WCAG contrast auditing and OKLCH ramp generation helpers."""

from __future__ import annotations

import re

from .color import (
    contrast_ratio,
    oklch_ramp,
    rgb24_to_lab,
    rgb24_to_oklch,
    wcag_grade,
)
from .swatch import RGBSwatch, SwatchError, SwatchSet

_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6})$")


def parse_hex_rgb(raw: str) -> tuple[int, int, int]:
    """Parse a 6-digit hex string into an 8-bit RGB tuple."""
    m = _HEX_RE.fullmatch(raw.strip())
    if not m:
        raise SwatchError(f"invalid 6-digit hex color: {raw!r}")
    digits = m.group(1)
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def resolve_background(spec: str, document: SwatchSet) -> tuple[str, tuple[int, int, int]]:
    """Resolve a --bg spec (swatch name in document or #RRGGBB hex) to (label, rgb)."""
    by_name = {sw.name: sw for sw in document.swatches}
    if spec in by_name:
        sw = by_name[spec]
        return (f"{sw.name}(#{sw.hex})", sw.rgb)
    m = _HEX_RE.fullmatch(spec.strip())
    if m:
        digits = m.group(1).upper()
        rgb = (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
        return (f"#{digits}", rgb)
    raise SwatchError(f"unknown background color or swatch {spec!r}")


def audit_swatch_set(
    document: SwatchSet,
    backgrounds: list[tuple[str, tuple[int, int, int]]] | None = None,
) -> dict:
    """Compute Lab, OKLCH, and WCAG contrast ratios/grades for all swatches."""
    bgs = backgrounds if backgrounds is not None else [
        ("white(#FFFFFF)", (255, 255, 255)),
        ("black(#000000)", (0, 0, 0)),
    ]

    rows = []
    for sw in document.swatches:
        lab = rgb24_to_lab(sw.rgb)
        oklch = rgb24_to_oklch(sw.rgb)
        contrasts = {}
        for label, bg_rgb in bgs:
            ratio = contrast_ratio(sw.rgb, bg_rgb)
            contrasts[label] = {
                "ratio": round(ratio, 2),
                "grade": wcag_grade(ratio),
            }
        rows.append(
            {
                "name": sw.name,
                "hex": f"#{sw.hex}",
                "rgb": list(sw.rgb),
                "lab": [round(lab.l, 2), round(lab.a, 2), round(lab.b, 2)],
                "oklch": [round(oklch.l, 3), round(oklch.c, 3), round(oklch.h, 1)],
                "contrasts": contrasts,
            }
        )

    return {
        "name": document.name,
        "version": document.version,
        "count": len(document.swatches),
        "backgrounds": [{"label": lbl, "rgb": list(rgb)} for lbl, rgb in bgs],
        "swatches": rows,
    }


def render_audit_table(report: dict) -> str:
    """Format an audit report as a human-readable aligned text table."""
    bg_labels = [bg["label"] for bg in report["backgrounds"]]
    lines = [
        f"name: {report['name']} ({report['count']} swatches)",
    ]
    name_w = max([len("Swatch")] + [len(r["name"]) for r in report["swatches"]])
    hdr = f"{'Swatch':<{name_w}}  {'Hex':<7}  {'OKLCH':<17}"
    for lbl in bg_labels:
        hdr += f"  {lbl:<16}"
    lines.append(hdr)
    lines.append("-" * len(hdr))

    for row in report["swatches"]:
        l_val, c_val, h_val = row["oklch"]
        ok_str = f"{l_val:.2f} {c_val:.3f} {h_val:5.1f}"
        line = f"{row['name']:<{name_w}}  {row['hex']:<7}  {ok_str:<17}"
        for lbl in bg_labels:
            cinfo = row["contrasts"][lbl]
            cell = f"{cinfo['ratio']:5.2f} ({cinfo['grade']})"
            line += f"  {cell:<16}"
        lines.append(line)

    return "\n".join(lines) + "\n"


def build_ramp_swatch_set(
    seed_rgb: tuple[int, int, int],
    *,
    seed_name: str,
    steps: int = 9,
    l_min: float = 0.14,
    l_max: float = 0.96,
    chroma_scale: float = 1.0,
    set_name: str | None = None,
) -> SwatchSet:
    """Build a SwatchSet representing an OKLCH lightness ramp around a seed color."""
    ramp = oklch_ramp(
        seed_rgb,
        steps=steps,
        l_min=l_min,
        l_max=l_max,
        chroma_scale=chroma_scale,
    )
    swatches = [
        RGBSwatch(
            f"{seed_name}_{idx:02d}",
            rgb=rgb,
            note=f"L={ok.l:.3f} C={ok.c:.3f} H={ok.h:.1f}",
        )
        for idx, (rgb, ok) in enumerate(ramp, start=1)
    ]
    return SwatchSet(
        name=set_name or f"{seed_name} Ramp",
        version="0.1.0",
        author="chauvet-tk",
        description=f"OKLCH lightness ramp from #{seed_rgb[0]:02X}{seed_rgb[1]:02X}{seed_rgb[2]:02X}",
        color_space_name="sRGB",
        swatches=swatches,
    )
