"""Deterministic SVG swatch chart generator and optional PNG rasterizer."""

from __future__ import annotations

import math
import shutil
import subprocess
from colorsys import rgb_to_hls
from pathlib import Path
from xml.sax.saxutils import escape

from .color import (
    best_text_color,
    contrast_ratio,
    rgb24_to_lab,
    rgb24_to_oklch,
    rgb_norm,
)
from .gridutil import find_grid_dimensions
from .swatch import RGBSwatch, SwatchError, SwatchSet

CHART_METRICS = ("rgbhex", "rgbdec", "hls", "lab", "oklch", "wcag")


def _format_metric(metric: str, swatch: RGBSwatch) -> str:
    if metric == "rgbhex":
        return f"#{swatch.hex}"
    if metric == "rgbdec":
        r, g, b = swatch.rgb
        return f"rgb {r} {g} {b}"
    if metric == "hls":
        h, l_val, s = rgb_to_hls(*rgb_norm(swatch.rgb))
        return f"hls {round(h * 360):d} {l_val:.2f} {s:.2f}"
    if metric == "lab":
        lab = rgb24_to_lab(swatch.rgb)
        return f"lab {lab.l:.1f} {lab.a:.1f} {lab.b:.1f}"
    if metric == "oklch":
        ok = rgb24_to_oklch(swatch.rgb)
        return f"oklch {ok.l:.2f} {ok.c:.3f} {ok.h:.0f}"
    if metric == "wcag":
        cw = contrast_ratio(swatch.rgb, (255, 255, 255))
        cb = contrast_ratio(swatch.rgb, (0, 0, 0))
        return f"W:{cw:.1f} B:{cb:.1f}"
    raise SwatchError(f"unknown chart metric {metric!r}")


def render_svg_chart(
    document: SwatchSet,
    *,
    cols: int | None = None,
    swatch_size: int = 150,
    metrics: tuple[str, ...] = ("rgbhex", "oklch"),
    title: str | None = None,
    bg: str = "#f0f0f0",
    padding: int = 8,
) -> str:
    """Render a deterministic SVG palette chart directly from a SwatchSet."""
    if swatch_size < 60:
        raise SwatchError("swatch_size must be at least 60")
    for metric in metrics:
        if metric not in CHART_METRICS:
            raise SwatchError(
                f"unknown chart metric {metric!r} (known: {', '.join(CHART_METRICS)})"
            )

    swatches = document.swatches
    n = len(swatches)
    if cols is not None:
        if cols < 1:
            raise SwatchError("cols must be >= 1")
        grid_cols = cols
        grid_rows = max(1, math.ceil(n / grid_cols)) if n else 1
    else:
        grid_rows, grid_cols = find_grid_dimensions(max(1, n), (4, 3))

    title_h = 30
    gap = 4
    w = grid_cols * swatch_size + max(0, grid_cols - 1) * gap
    h = title_h + grid_rows * swatch_size + max(0, grid_rows - 1) * gap
    dim_w = w + 2 * padding
    dim_h = h + 2 * padding

    heading = title or f"{document.name} ({n} swatches)"
    title_color = best_text_color(
        (int(bg.lstrip("#")[0:2], 16), int(bg.lstrip("#")[2:4], 16), int(bg.lstrip("#")[4:6], 16))
        if bg.startswith("#") and len(bg) == 7
        else (240, 240, 240)
    )

    parts = [
        '<?xml version="1.0" encoding="utf-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{dim_w}" height="{dim_h}" '
            f'viewBox="0 0 {dim_w} {dim_h}">'
        ),
        f'  <rect x="0" y="0" width="{dim_w}" height="{dim_h}" fill="{escape(bg)}"/>',
        (
            f'  <text x="{padding}" y="{padding + 20}" font-family="sans-serif" '
            f'font-size="16" font-weight="700" fill="{title_color}">{escape(heading)}</text>'
        ),
    ]

    for idx, sw in enumerate(swatches):
        row = idx // grid_cols
        col = idx % grid_cols
        x = padding + col * (swatch_size + gap)
        y = padding + title_h + row * (swatch_size + gap)
        fg = best_text_color(sw.rgb)
        hex_fill = f"#{sw.hex}"

        parts.append(
            f'  <g data-swatch="{escape(sw.name)}">'
            f'<rect x="{x}" y="{y}" width="{swatch_size}" height="{swatch_size}" '
            f'rx="4" fill="{hex_fill}" stroke="rgba(0,0,0,0.16)" stroke-width="1"/>'
        )
        text_x = x + 10
        name_y = y + 24
        parts.append(
            f'<text x="{text_x}" y="{name_y}" font-family="sans-serif" '
            f'font-size="13" font-weight="700" fill="{fg}">{escape(sw.name)}</text>'
        )
        line_y = name_y + 22
        for metric in metrics:
            val = _format_metric(metric, sw)
            parts.append(
                f'<text x="{text_x}" y="{line_y}" font-family="monospace" '
                f'font-size="11.5" fill="{fg}" opacity="0.88">{escape(val)}</text>'
            )
            line_y += 17
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def rasterize_svg_to_png(svg_path: Path, png_path: Path) -> None:
    """Rasterize an SVG chart to PNG using an available system renderer."""
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-o", str(png_path), str(svg_path)], check=True)
        return
    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run(
            [inkscape, str(svg_path), "--export-type=png", f"--export-filename={png_path}"],
            check=True,
        )
        return
    convert = shutil.which("convert")
    if convert:
        subprocess.run([convert, str(svg_path), str(png_path)], check=True)
        return
    raise SwatchError("cannot rasterize PNG: neither rsvg-convert, inkscape, nor convert found")
