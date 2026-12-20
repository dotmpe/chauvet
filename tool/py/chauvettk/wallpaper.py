"""Pure-Python deterministic SVG wallpaper generator using OKLCH gradients."""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import escape

from .color import oklch_to_rgb24, rgb24_to_oklch
from .swatch import SwatchError
from .theme import SemanticTheme

WALLPAPER_PROFILES: tuple[str, ...] = ("root", "backdrop")
WALLPAPER_STYLES: tuple[str, ...] = ("waves", "aura", "topo")
WALLPAPER_TINTS: tuple[str, ...] = ("neutral", "accent", "link")
DEFAULT_WALLPAPER_SIZE: tuple[int, int] = (1920, 1080)

_PROFILE_DEFAULT_CONTRAST: dict[str, float] = {
    "root": 0.90,
    "backdrop": 0.65,
}

_MIN_DIM = 64
_MAX_DIM = 16384
_SIZE_RE = re.compile(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$")


def parse_size(spec: str) -> tuple[int, int]:
    """Parse a '<width>x<height>' wallpaper size specification."""
    match = _SIZE_RE.fullmatch(spec)
    if not match:
        raise SwatchError(f"invalid wallpaper size {spec!r} (expected WxH, e.g. 1920x1080)")
    width = int(match.group(1))
    height = int(match.group(2))
    if not (_MIN_DIM <= width <= _MAX_DIM and _MIN_DIM <= height <= _MAX_DIM):
        raise SwatchError(
            f"wallpaper dimensions {width}x{height} out of range ({_MIN_DIM}..{_MAX_DIM})"
        )
    return width, height


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    digits = hex_color.lstrip("#")
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _oklch_lerp(hex_a: str, hex_b: str, t: float) -> str:
    """Interpolate two hex colors in OKLCH along the shortest hue arc."""
    u = max(0.0, min(1.0, t))
    ok_a = rgb24_to_oklch(_hex_to_rgb(hex_a))
    ok_b = rgb24_to_oklch(_hex_to_rgb(hex_b))

    if ok_a.c < 1e-4 and ok_b.c < 1e-4:
        h = 0.0
    elif ok_a.c < 1e-4:
        h = ok_b.h
    elif ok_b.c < 1e-4:
        h = ok_a.h
    else:
        dh = ((ok_b.h - ok_a.h + 180.0) % 360.0) - 180.0
        h = (ok_a.h + dh * u) % 360.0

    l_val = ok_a.l + (ok_b.l - ok_a.l) * u
    c_val = ok_a.c + (ok_b.c - ok_a.c) * u
    return _rgb_to_hex(oklch_to_rgb24(l_val, c_val, h))


def _shift_l(hex_color: str, delta_l: float, chroma_scale: float = 1.0) -> str:
    """Shift a hex color subtly in OKLCH lightness and chroma."""
    ok = rgb24_to_oklch(_hex_to_rgb(hex_color))
    new_l = max(0.04, min(0.98, ok.l + delta_l))
    new_c = max(0.0, ok.c * chroma_scale)
    return _rgb_to_hex(oklch_to_rgb24(new_l, new_c, ok.h))


def _fmt(val: float) -> str:
    return f"{val:.1f}"


def _linear_gradient_xml(
    grad_id: str,
    x1: str,
    y1: str,
    x2: str,
    y2: str,
    hex_a: str,
    hex_b: str,
    *,
    steps: int = 6,
    opacity_a: float = 1.0,
    opacity_b: float = 1.0,
) -> str:
    """Emit a smooth multi-stop OKLCH-interpolated SVG linearGradient."""
    lines = [
        f'    <linearGradient id="{grad_id}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
    ]
    denom = max(1, steps - 1)
    for i in range(steps):
        u = i / denom
        color = _oklch_lerp(hex_a, hex_b, u)
        op = opacity_a + (opacity_b - opacity_a) * u
        op_attr = f' stop-opacity="{op:.3f}"' if op < 0.999 else ""
        lines.append(
            f'      <stop offset="{u * 100.0:.1f}%" stop-color="{color}"{op_attr}/>'
        )
    lines.append("    </linearGradient>")
    return "\n".join(lines)


def _radial_bloom_xml(
    grad_id: str,
    cx: float,
    cy: float,
    r: float,
    color_hex: str,
    peak_opacity: float,
    *,
    steps: int = 7,
) -> str:
    """Emit a smooth cosine-falloff SVG radialGradient without blur filters."""
    lines = [
        (
            f'    <radialGradient id="{grad_id}" gradientUnits="userSpaceOnUse" '
            f'cx="{_fmt(cx)}" cy="{_fmt(cy)}" r="{_fmt(r)}">'
        )
    ]
    denom = max(1, steps - 1)
    for i in range(steps):
        u = i / denom
        op = peak_opacity * 0.5 * (1.0 + math.cos(math.pi * u))
        if i == steps - 1:
            op = 0.0
        lines.append(
            f'      <stop offset="{u * 100.0:.1f}%" stop-color="{color_hex}" '
            f'stop-opacity="{op:.4f}"/>'
        )
    lines.append("    </radialGradient>")
    return "\n".join(lines)


def _accent_crest_gradient_xml(grad_id: str, accent_hex: str, link_hex: str) -> str:
    """Horizontal gradient fading from transparent through accent -> link -> transparent."""
    stops = (
        (0.0, accent_hex, 0.0),
        (22.0, _oklch_lerp(accent_hex, link_hex, 0.15), 0.72),
        (52.0, _oklch_lerp(accent_hex, link_hex, 0.65), 1.0),
        (80.0, _oklch_lerp(accent_hex, link_hex, 0.35), 0.65),
        (100.0, link_hex, 0.0),
    )
    lines = [f'    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="0%">']
    for offset, color, op in stops:
        lines.append(
            f'      <stop offset="{offset:.1f}%" stop-color="{color}" '
            f'stop-opacity="{op:.3f}"/>'
        )
    lines.append("    </linearGradient>")
    return "\n".join(lines)


def _wave_path(
    w: float,
    h: float,
    y_left: float,
    c1x: float,
    c1y: float,
    c2x: float,
    c2y: float,
    y_mid: float,
    c3x: float,
    c3y: float,
    c4x: float,
    c4y: float,
    y_right: float,
    *,
    close_bottom: bool = True,
) -> str:
    d = (
        f"M 0,{_fmt(y_left * h)} "
        f"C {_fmt(c1x * w)},{_fmt(c1y * h)} {_fmt(c2x * w)},{_fmt(c2y * h)} "
        f"{_fmt(0.52 * w)},{_fmt(y_mid * h)} "
        f"C {_fmt(c3x * w)},{_fmt(c3y * h)} {_fmt(c4x * w)},{_fmt(c4y * h)} "
        f"{_fmt(w)},{_fmt(y_right * h)}"
    )
    if close_bottom:
        d += f" L {_fmt(w)},{_fmt(h)} L 0,{_fmt(h)} Z"
    return d


def _render_waves(tokens: dict[str, str], polarity: str, width: int, height: int) -> str:
    """BL-Boron-inspired smooth layered Bezier strata with calm Conky-safe zones."""
    w = float(width)
    h = float(height)
    is_dark = polarity == "dark"

    if is_dark:
        sky_top = _shift_l(tokens["bg"], -0.025)
        sky_bot = _oklch_lerp(tokens["bg"], tokens["paper"], 0.65)
        glow_color = _oklch_lerp(tokens["panel"], tokens["accent"], 0.35)
        glow_peak = 0.16
        w1_a = _oklch_lerp(tokens["bg.alt"], tokens["paper"], 0.55)
        w1_b = _oklch_lerp(tokens["paper"], tokens["panel"], 0.35)
        w2_a = _oklch_lerp(tokens["paper"], tokens["panel"], 0.55)
        w2_b = _oklch_lerp(tokens["panel"], tokens["link"], 0.10)
        w3_a = _oklch_lerp(tokens["bg.alt"], tokens["panel"], 0.72)
        w3_b = _oklch_lerp(tokens["bg"], tokens["paper"], 0.80)
        w4_a = _oklch_lerp(tokens["bg"], tokens["bg.alt"], 0.45)
        w4_b = tokens["bg"]
        crest_opacity = 0.22
    else:
        sky_top = _shift_l(tokens["paper"], 0.015)
        sky_bot = _oklch_lerp(tokens["paper"], tokens["bg"], 0.60)
        glow_color = _oklch_lerp(tokens["panel"], tokens["accent"], 0.28)
        glow_peak = 0.11
        w1_a = _oklch_lerp(tokens["paper"], tokens["bg.alt"], 0.45)
        w1_b = _oklch_lerp(tokens["bg"], tokens["panel"], 0.30)
        w2_a = _oklch_lerp(tokens["bg.alt"], tokens["panel"], 0.50)
        w2_b = _oklch_lerp(tokens["panel"], tokens["link"], 0.08)
        w3_a = _oklch_lerp(tokens["bg"], tokens["panel"], 0.65)
        w3_b = _oklch_lerp(tokens["bg"], tokens["paper"], 0.45)
        w4_a = _oklch_lerp(tokens["bg"], tokens["bg.alt"], 0.55)
        w4_b = _shift_l(tokens["bg"], -0.020)
        crest_opacity = 0.18

    # Gentle sweeping curves keeping top_right (cheatsheet) and bottom_middle (calendar) calm.
    p1 = _wave_path(w, h, 0.56, 0.16, 0.46, 0.34, 0.61, 0.55, 0.70, 0.49, 0.84, 0.39, 0.44)
    p2 = _wave_path(w, h, 0.65, 0.18, 0.56, 0.36, 0.68, 0.63, 0.68, 0.58, 0.84, 0.51, 0.55)
    p3 = _wave_path(w, h, 0.74, 0.18, 0.67, 0.36, 0.75, 0.72, 0.70, 0.69, 0.86, 0.64, 0.68)
    p4 = _wave_path(w, h, 0.84, 0.22, 0.80, 0.38, 0.83, 0.82, 0.68, 0.81, 0.85, 0.78, 0.80)
    crest = _wave_path(
        w,
        h,
        0.65,
        0.18,
        0.56,
        0.36,
        0.68,
        0.63,
        0.68,
        0.58,
        0.84,
        0.51,
        0.55,
        close_bottom=False,
    )

    defs = "\n".join([
        _linear_gradient_xml("bg-grad", "0%", "0%", "100%", "100%", sky_top, sky_bot),
        _radial_bloom_xml("ambient-glow", 0.28 * w, 0.46 * h, 0.52 * w, glow_color, glow_peak),
        _linear_gradient_xml("wave-1", "0%", "35%", "100%", "95%", w1_a, w1_b),
        _linear_gradient_xml("wave-2", "0%", "48%", "100%", "100%", w2_a, w2_b),
        _linear_gradient_xml("wave-3", "0%", "60%", "100%", "100%", w3_a, w3_b),
        _linear_gradient_xml("wave-4", "0%", "76%", "100%", "100%", w4_a, w4_b),
        _accent_crest_gradient_xml("crest-grad", tokens["accent"], tokens["link"]),
    ])

    body = "\n".join([
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#bg-grad)"/>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#ambient-glow)"/>',
        f'  <path d="{p1}" fill="url(#wave-1)" opacity="0.88"/>',
        f'  <path d="{p2}" fill="url(#wave-2)" opacity="0.92"/>',
        f'  <path d="{p3}" fill="url(#wave-3)" opacity="0.94"/>',
        f'  <path d="{p4}" fill="url(#wave-4)" opacity="0.96"/>',
        (
            f'  <path d="{crest}" fill="none" stroke="url(#crest-grad)" '
            f'stroke-width="1.6" stroke-linecap="round" opacity="{crest_opacity:.2f}"/>'
        ),
    ])
    return f"  <defs>\n{defs}\n  </defs>\n{body}"


def _render_aura(tokens: dict[str, str], polarity: str, width: int, height: int) -> str:
    """Completely textureless diffused ambient glow using smooth radial gradients."""
    w = float(width)
    h = float(height)
    is_dark = polarity == "dark"

    if is_dark:
        base_a = _shift_l(tokens["bg"], -0.020)
        base_b = tokens["bg.alt"]
        op1, op2, op3 = 0.42, 0.26, 0.22
    else:
        base_a = _shift_l(tokens["paper"], 0.015)
        base_b = tokens["bg"]
        op1, op2, op3 = 0.32, 0.20, 0.16

    glow1 = _oklch_lerp(tokens["panel"], tokens["link"], 0.25)
    glow2 = _oklch_lerp(tokens["paper"], tokens["accent"], 0.22)
    glow3 = _oklch_lerp(tokens["bg.alt"], tokens["info"], 0.20)

    defs = "\n".join([
        _linear_gradient_xml("bg-grad", "0%", "0%", "100%", "100%", base_a, base_b),
        _radial_bloom_xml("aura-1", 0.28 * w, 0.45 * h, 0.55 * w, glow1, op1),
        _radial_bloom_xml("aura-2", 0.64 * w, 0.62 * h, 0.48 * w, glow2, op2),
        _radial_bloom_xml("aura-3", 0.18 * w, 0.78 * h, 0.42 * w, glow3, op3),
    ])

    body = "\n".join([
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#bg-grad)"/>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#aura-1)"/>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#aura-2)"/>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#aura-3)"/>',
    ])
    return f"  <defs>\n{defs}\n  </defs>\n{body}"


def _render_topo(tokens: dict[str, str], polarity: str, width: int, height: int) -> str:
    """Minimal technical contour arcs biased away from Conky text zones."""
    w = float(width)
    h = float(height)
    is_dark = polarity == "dark"

    if is_dark:
        top_c = _shift_l(tokens["bg"], -0.015)
        bot_c = tokens["paper"]
    else:
        top_c = _shift_l(tokens["paper"], 0.010)
        bot_c = tokens["bg"]

    cx = 0.26 * w
    cy = 0.56 * h
    scale = min(w, h)
    accent_ring = _oklch_lerp(tokens["accent"], tokens["link"], 0.50)

    defs = _linear_gradient_xml("bg-grad", "0%", "0%", "0%", "100%", top_c, bot_c)

    lines = [
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#bg-grad)"/>',
        f'  <g transform="rotate(-12 {_fmt(cx)} {_fmt(cy)})" fill="none">',
    ]
    for i in range(9):
        t = i / 8.0
        rx = scale * (0.14 + 0.115 * i)
        ry = scale * (0.10 + 0.082 * i)
        stroke = tokens["border.strong"] if i % 2 == 0 else tokens["border"]
        opacity = 0.24 - 0.14 * t
        lines.append(
            f'    <ellipse cx="{_fmt(cx)}" cy="{_fmt(cy)}" '
            f'rx="{_fmt(rx)}" ry="{_fmt(ry)}" '
            f'stroke="{stroke}" stroke-width="1.2" opacity="{opacity:.3f}"/>'
        )
    for idx in (2, 5):
        rx = scale * (0.14 + 0.115 * idx)
        ry = scale * (0.10 + 0.082 * idx)
        lines.append(
            f'    <ellipse cx="{_fmt(cx)}" cy="{_fmt(cy)}" '
            f'rx="{_fmt(rx)}" ry="{_fmt(ry)}" '
            f'stroke="{accent_ring}" stroke-width="1.4" opacity="0.22"/>'
        )
    lines.append("  </g>")

    body = "\n".join(lines)
    return f"  <defs>\n{defs}\n  </defs>\n{body}"


_STYLE_RENDERERS = {
    "waves": _render_waves,
    "aura": _render_aura,
    "topo": _render_topo,
}


def render_wallpaper_svg(
    theme: SemanticTheme,
    *,
    polarity: str | None = None,
    style: str = "waves",
    width: int = DEFAULT_WALLPAPER_SIZE[0],
    height: int = DEFAULT_WALLPAPER_SIZE[1],
) -> str:
    """Render a deterministic, smooth, zero-texture SVG wallpaper from a SemanticTheme."""
    if style not in _STYLE_RENDERERS:
        choices = ", ".join(WALLPAPER_STYLES)
        raise SwatchError(f"unknown wallpaper style {style!r} (expected one of: {choices})")
    if not (_MIN_DIM <= width <= _MAX_DIM and _MIN_DIM <= height <= _MAX_DIM):
        raise SwatchError(
            f"wallpaper dimensions {width}x{height} out of range ({_MIN_DIM}..{_MAX_DIM})"
        )

    pol = polarity or theme.default_polarity
    pal = theme.palette(pol)
    inner = _STYLE_RENDERERS[style](pal.tokens, pol, width, height)

    header = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'data-theme="{escape(theme.id)}" data-polarity="{escape(pol)}" '
        f'data-style="{escape(style)}">'
    )
    return f"{header}\n{inner}\n</svg>\n"


def _eval_piecewise_oklch(
    stops: Sequence[tuple[float, str]], u: float
) -> tuple[int, int, int]:
    """Evaluate a piecewise-linear OKLCH gradient across sorted (pos, hex) stops."""
    clamped = max(0.0, min(1.0, u))
    if clamped <= stops[0][0]:
        return _hex_to_rgb(stops[0][1])
    for idx in range(len(stops) - 1):
        p0, c0 = stops[idx]
        p1, c1 = stops[idx + 1]
        if clamped <= p1:
            span = p1 - p0
            local_u = 0.0 if span <= 0.0 else (clamped - p0) / span
            return _hex_to_rgb(_oklch_lerp(c0, c1, local_u))
    return _hex_to_rgb(stops[-1][1])


def build_oklch_lut(
    theme: SemanticTheme,
    *,
    polarity: str | None = None,
    profile: str = "root",
    contrast: float | None = None,
    tint: str = "neutral",
    steps: int = 256,
) -> list[tuple[int, int, int]]:
    """Build a 1D OKLCH RGB lookup table for photo grading."""
    if profile not in WALLPAPER_PROFILES:
        choices = ", ".join(WALLPAPER_PROFILES)
        raise SwatchError(f"unknown wallpaper profile {profile!r} (expected one of: {choices})")
    if tint not in WALLPAPER_TINTS:
        choices = ", ".join(WALLPAPER_TINTS)
        raise SwatchError(f"unknown wallpaper tint {tint!r} (expected one of: {choices})")
    eff_contrast = _PROFILE_DEFAULT_CONTRAST[profile] if contrast is None else contrast
    if not (0.1 <= eff_contrast <= 1.0):
        raise SwatchError(f"wallpaper contrast {eff_contrast!r} out of range (0.1..1.0)")
    if steps < 2:
        raise SwatchError(f"LUT steps must be >= 2 (got {steps})")

    pol = polarity or theme.default_polarity
    t = theme.palette(pol).tokens

    if profile == "root":
        if pol == "dark":
            c0 = _shift_l(t["bg"], -0.050)
            c1_raw = _oklch_lerp(t["bg"], t["panel"], 0.65)
            c2_raw = _oklch_lerp(t["border.strong"], t["fg.muted"], 0.55)
            c3_raw = _oklch_lerp(t["fg.muted"], t["fg"], 0.75)
            if tint != "neutral":
                c2_raw = _oklch_lerp(c2_raw, t[tint], 0.15)
                c3_raw = _oklch_lerp(c3_raw, t[tint], 0.22)
        else:
            c0 = _shift_l(t["paper"], 0.010)
            c1_raw = _oklch_lerp(t["bg"], t["panel"], 0.65)
            c2_raw = _oklch_lerp(t["border.strong"], t["fg.muted"], 0.55)
            c3_raw = _oklch_lerp(t["fg.muted"], t["fg"], 0.55)
            if tint != "neutral":
                c2_raw = _oklch_lerp(c2_raw, t[tint], 0.12)
                c3_raw = _oklch_lerp(c3_raw, t[tint], 0.18)
        positions = (0.0, 0.30, 0.65, 1.0)
    else:
        if pol == "dark":
            c0 = _shift_l(t["bg"], -0.025)
            c1_raw = _oklch_lerp(t["bg"], t["paper"], 0.70)
            c2_raw = _oklch_lerp(t["paper"], t["panel"], 0.85)
            c3_raw = _oklch_lerp(t["border.strong"], t["fg.muted"], 0.45)
            if tint != "neutral":
                c2_raw = _oklch_lerp(c2_raw, t[tint], 0.14)
                c3_raw = _oklch_lerp(c3_raw, t[tint], 0.24)
        else:
            c0 = _shift_l(t["paper"], 0.010)
            c1_raw = _oklch_lerp(t["paper"], t["bg"], 0.65)
            c2_raw = _oklch_lerp(t["bg"], t["panel"], 0.85)
            c3_raw = _oklch_lerp(t["border.strong"], t["fg.muted"], 0.45)
            if tint != "neutral":
                c2_raw = _oklch_lerp(c2_raw, t[tint], 0.12)
                c3_raw = _oklch_lerp(c3_raw, t[tint], 0.20)
        positions = (0.0, 0.35, 0.70, 1.0)

    c1 = _oklch_lerp(c0, c1_raw, eff_contrast)
    c2 = _oklch_lerp(c0, c2_raw, eff_contrast)
    c3 = _oklch_lerp(c0, c3_raw, eff_contrast)
    stops = (
        (positions[0], c0),
        (positions[1], c1),
        (positions[2], c2),
        (positions[3], c3),
    )

    denom = steps - 1
    return [_eval_piecewise_oklch(stops, i / denom) for i in range(steps)]


def write_ppm_lut(rgb_entries: Sequence[tuple[int, int, int]], path: Path) -> None:
    """Write a 1D RGB lookup table as a binary P6 PPM image strip (Wx1)."""
    header = f"P6\n{len(rgb_entries)} 1\n255\n".encode("ascii")
    payload = bytearray()
    for r, g, b in rgb_entries:
        payload.extend((r, g, b))
    path.write_bytes(header + bytes(payload))


def grade_wallpaper_image(
    theme: SemanticTheme,
    image_path: Path | str,
    out_path: Path | str,
    *,
    polarity: str | None = None,
    width: int = DEFAULT_WALLPAPER_SIZE[0],
    height: int = DEFAULT_WALLPAPER_SIZE[1],
    profile: str = "root",
    contrast: float | None = None,
    tint: str = "neutral",
    invert: bool = False,
) -> Path:
    """Grade a local photograph into a theme's OKLCH tonal ramp via ImageMagick -clut."""
    src = Path(image_path)
    if not src.is_file():
        raise SwatchError(f"wallpaper source image not found: {src}")
    if not (_MIN_DIM <= width <= _MAX_DIM and _MIN_DIM <= height <= _MAX_DIM):
        raise SwatchError(
            f"wallpaper dimensions {width}x{height} out of range ({_MIN_DIM}..{_MAX_DIM})"
        )
    convert_bin = shutil.which("convert")
    if not convert_bin:
        raise SwatchError("cannot grade wallpaper image: ImageMagick 'convert' not found")

    lut = build_oklch_lut(
        theme,
        polarity=polarity,
        profile=profile,
        contrast=contrast,
        tint=tint,
    )
    if invert:
        lut = list(reversed(lut))

    dst = Path(out_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        lut_path = Path(tmpdir) / "lut.ppm"
        write_ppm_lut(lut, lut_path)
        subprocess.run(
            [
                convert_bin,
                str(src),
                "-auto-orient",
                "-resize",
                f"{width}x{height}^",
                "-gravity",
                "center",
                "-extent",
                f"{width}x{height}",
                "-colorspace",
                "Gray",
                "-colorspace",
                "sRGB",
                str(lut_path),
                "-clut",
                "-strip",
                str(dst),
            ],
            check=True,
        )
    return dst
