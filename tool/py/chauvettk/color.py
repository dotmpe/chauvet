"""Pure-Python sRGB, CIE Lab, OKLab/OKLCH, WCAG contrast, and ramp color math."""

from __future__ import annotations

import math
from typing import NamedTuple


class Lab(NamedTuple):
    """CIE L*a*b* (D65) color."""

    l: float
    a: float
    b: float

    @property
    def lab_l(self) -> float:
        return self.l

    @property
    def lab_a(self) -> float:
        return self.a

    @property
    def lab_b(self) -> float:
        return self.b


class Oklab(NamedTuple):
    """Perceptual OKLab color."""

    l: float
    a: float
    b: float


class Oklch(NamedTuple):
    """Cylindrical OKLCH color (L in [0, 1], C >= 0, H in [0, 360))."""

    l: float
    c: float
    h: float


# CIE D65 reference white
_D65_XN = 0.95047
_D65_YN = 1.00000
_D65_ZN = 1.08883
_LAB_EPS = 216.0 / 24389.0
_LAB_KAPPA = 24389.0 / 27.0


def rgb_norm(rgb24bitdec: tuple[int, int, int]) -> tuple[float, float, float]:
    """Normalize an 8-bit RGB tuple (0..255) to [0.0, 1.0] floats."""
    return (rgb24bitdec[0] / 255.0, rgb24bitdec[1] / 255.0, rgb24bitdec[2] / 255.0)


def rgbhex_norm(rgbhex: str) -> tuple[float, float, float]:
    """Normalize a 6-digit hex color string to [0.0, 1.0] floats."""
    digits = rgbhex.lstrip("#")
    rgb24 = (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
    return rgb_norm(rgb24)


def srgb_to_linear(c: float) -> float:
    """Convert an sRGB component in [0, 1] to linear light."""
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    """Convert a linear-light sRGB component to gamma-encoded sRGB."""
    if c <= 0.0:
        return 0.0
    if c >= 1.0:
        return 1.0
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _clamp_rgb24(rgb_lin: tuple[float, float, float]) -> tuple[int, int, int]:
    return (
        max(0, min(255, round(linear_to_srgb(rgb_lin[0]) * 255.0))),
        max(0, min(255, round(linear_to_srgb(rgb_lin[1]) * 255.0))),
        max(0, min(255, round(linear_to_srgb(rgb_lin[2]) * 255.0))),
    )


def rgb_to_lab(rgb: tuple[float, float, float]) -> Lab:
    """Convert normalized sRGB ([0..1]^3) to CIE L*a*b* (D65)."""
    r = srgb_to_linear(rgb[0])
    g = srgb_to_linear(rgb[1])
    b = srgb_to_linear(rgb[2])

    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    def _f(t: float) -> float:
        return math.cbrt(t) if t > _LAB_EPS else (_LAB_KAPPA * t + 16.0) / 116.0

    fx = _f(x / _D65_XN)
    fy = _f(y / _D65_YN)
    fz = _f(z / _D65_ZN)

    return Lab(116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def rgb24_to_lab(rgb24: tuple[int, int, int]) -> Lab:
    """Convert 8-bit sRGB tuple to CIE L*a*b* (D65)."""
    return rgb_to_lab(rgb_norm(rgb24))


def rgbhex_to_lab(rgbhex: str) -> Lab:
    """Convert 6-digit hex color string to CIE L*a*b* (D65)."""
    return rgb_to_lab(rgbhex_norm(rgbhex))


def lab_to_rgb24(l_val: float, a_val: float, b_val: float) -> tuple[int, int, int]:
    """Convert CIE L*a*b* (D65) to clamped 8-bit sRGB."""
    fy = (l_val + 16.0) / 116.0
    fx = a_val / 500.0 + fy
    fz = fy - b_val / 200.0

    def _inv(t: float) -> float:
        t3 = t * t * t
        return t3 if t3 > _LAB_EPS else (116.0 * t - 16.0) / _LAB_KAPPA

    x = _D65_XN * _inv(fx)
    y = _D65_YN * _inv(fy)
    z = _D65_ZN * _inv(fz)

    r_lin = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g_lin = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    b_lin = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z
    return _clamp_rgb24((r_lin, g_lin, b_lin))


def rgb24_to_oklab(rgb24: tuple[int, int, int]) -> Oklab:
    """Convert 8-bit sRGB to perceptual OKLab (Bjorn Ottosson matrices)."""
    r = srgb_to_linear(rgb24[0] / 255.0)
    g = srgb_to_linear(rgb24[1] / 255.0)
    b = srgb_to_linear(rgb24[2] / 255.0)

    l_c = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_c = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_c = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)

    return Oklab(
        0.2104542553 * l_c + 0.7936177850 * m_c - 0.0040720468 * s_c,
        1.9779984951 * l_c - 2.4285922050 * m_c + 0.4505937099 * s_c,
        0.0259040371 * l_c + 0.7827717662 * m_c - 0.8086757660 * s_c,
    )


def oklab_to_linear_srgb(oklab: Oklab) -> tuple[float, float, float]:
    """Convert OKLab to linear sRGB (may be outside [0, 1] for out-of-gamut colors)."""
    l_val, a_val, b_val = oklab
    l_c = l_val + 0.3963377774 * a_val + 0.2158037573 * b_val
    m_c = l_val - 0.1055613458 * a_val - 0.0638541728 * b_val
    s_c = l_val - 0.0894841775 * a_val - 1.2914855480 * b_val

    l3 = l_c * l_c * l_c
    m3 = m_c * m_c * m_c
    s3 = s_c * s_c * s_c

    return (
        4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3,
        -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3,
        -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3,
    )


def rgb24_to_oklch(rgb24: tuple[int, int, int]) -> Oklch:
    """Convert 8-bit sRGB to OKLCH (with hue normalized to [0, 360))."""
    ok = rgb24_to_oklab(rgb24)
    c = math.hypot(ok.a, ok.b)
    if c < 1e-7:
        return Oklch(ok.l, 0.0, 0.0)
    h = math.degrees(math.atan2(ok.b, ok.a)) % 360.0
    return Oklch(ok.l, c, h)


def _in_srgb_gamut(lin: tuple[float, float, float], tol: float = 1e-6) -> bool:
    return all(-tol <= ch <= 1.0 + tol for ch in lin)


def oklch_to_rgb24(l_val: float, c_val: float, h_deg: float) -> tuple[int, int, int]:
    """Convert OKLCH to gamut-mapped 8-bit sRGB via chroma bisection."""
    l_clamped = max(0.0, min(1.0, l_val))
    c_clamped = max(0.0, c_val)
    if l_clamped <= 0.0:
        return (0, 0, 0)
    if l_clamped >= 1.0:
        return (255, 255, 255)

    rad = math.radians(h_deg)
    cos_h = math.cos(rad)
    sin_h = math.sin(rad)

    lin = oklab_to_linear_srgb(Oklab(l_clamped, c_clamped * cos_h, c_clamped * sin_h))
    if _in_srgb_gamut(lin):
        return _clamp_rgb24(lin)

    lo = 0.0
    hi = c_clamped
    best = oklab_to_linear_srgb(Oklab(l_clamped, 0.0, 0.0))
    for _ in range(24):
        mid = (lo + hi) * 0.5
        cand = oklab_to_linear_srgb(Oklab(l_clamped, mid * cos_h, mid * sin_h))
        if _in_srgb_gamut(cand):
            lo = mid
            best = cand
        else:
            hi = mid
    return _clamp_rgb24(best)


def relative_luminance(rgb24: tuple[int, int, int]) -> float:
    """Compute WCAG 2.1 relative luminance in [0.0, 1.0]."""
    r = srgb_to_linear(rgb24[0] / 255.0)
    g = srgb_to_linear(rgb24[1] / 255.0)
    b = srgb_to_linear(rgb24[2] / 255.0)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb_a: tuple[int, int, int], rgb_b: tuple[int, int, int]) -> float:
    """Compute WCAG 2.1 contrast ratio between two 8-bit sRGB colors (1.0..21.0)."""
    la = relative_luminance(rgb_a)
    lb = relative_luminance(rgb_b)
    l1, l2 = (la, lb) if la >= lb else (lb, la)
    return (l1 + 0.05) / (l2 + 0.05)


def wcag_grade(ratio: float) -> str:
    """Return WCAG 2.1 contrast level label for a contrast ratio."""
    if ratio >= 7.0:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    if ratio >= 3.0:
        return "AA-large"
    return "FAIL"


def best_text_color(bg_rgb24: tuple[int, int, int]) -> str:
    """Pick dark (#111111) or white (#FFFFFF) foreground with higher WCAG contrast."""
    dark = (17, 17, 17)
    white = (255, 255, 255)
    return "#111111" if contrast_ratio(bg_rgb24, dark) >= contrast_ratio(bg_rgb24, white) else "#FFFFFF"


def oklch_ramp(
    seed_rgb24: tuple[int, int, int],
    steps: int = 9,
    *,
    l_min: float = 0.14,
    l_max: float = 0.96,
    chroma_scale: float = 1.0,
) -> list[tuple[tuple[int, int, int], Oklch]]:
    """Generate a lightness ramp in OKLCH preserving seed hue and gamut-mapped chroma."""
    if steps < 1:
        raise ValueError("steps must be >= 1")
    if not (0.0 <= l_min <= l_max <= 1.0):
        raise ValueError("l_min and l_max must satisfy 0.0 <= l_min <= l_max <= 1.0")
    if chroma_scale < 0.0:
        raise ValueError("chroma_scale must be >= 0.0")

    seed = rgb24_to_oklch(seed_rgb24)
    target_c = seed.c * chroma_scale
    if steps == 1:
        levels = [seed.l]
    else:
        step = (l_max - l_min) / (steps - 1)
        levels = [l_min + i * step for i in range(steps)]

    out: list[tuple[tuple[int, int, int], Oklch]] = []
    for lv in levels:
        rgb = oklch_to_rgb24(lv, target_c, seed.h)
        out.append((rgb, rgb24_to_oklch(rgb)))
    return out


_XTERM_CUBE_LEVELS: tuple[int, ...] = (0, 95, 135, 175, 215, 255)


def _build_xterm256_oklab() -> tuple[tuple[int, Oklab], ...]:
    table: list[tuple[int, Oklab]] = []
    for r_i, r in enumerate(_XTERM_CUBE_LEVELS):
        for g_i, g in enumerate(_XTERM_CUBE_LEVELS):
            for b_i, b in enumerate(_XTERM_CUBE_LEVELS):
                idx = 16 + 36 * r_i + 6 * g_i + b_i
                table.append((idx, rgb24_to_oklab((r, g, b))))
    for step in range(24):
        idx = 232 + step
        v = 8 + 10 * step
        table.append((idx, rgb24_to_oklab((v, v, v))))
    return tuple(table)


_XTERM256_OKLAB: tuple[tuple[int, Oklab], ...] = _build_xterm256_oklab()


def rgb24_to_xterm256(rgb24: tuple[int, int, int]) -> int:
    """Map an 8-bit sRGB tuple to the nearest xterm-256 index (16..255) in OKLab."""
    target = rgb24_to_oklab(rgb24)
    best_idx = 16
    best_dist = float("inf")
    for idx, lab in _XTERM256_OKLAB:
        dl = target.l - lab.l
        da = target.a - lab.a
        db = target.b - lab.b
        dist = dl * dl + da * da + db * db
        if dist < best_dist:
            best_dist = dist
            best_idx = idx
    return best_idx
