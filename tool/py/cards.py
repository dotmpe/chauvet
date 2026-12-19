"""Legacy cards.py entrypoint delegating to chauvettk.chart."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from chauvettk.chart import CHART_METRICS, render_svg_chart
from chauvettk.rgbtxt import load_swatch_set


def main() -> int:
    grid_raw = os.getenv("GRID", "").strip()
    cols = int(grid_raw.split(",")[0]) if grid_raw else None
    swatch_size = int(os.getenv("SWATCH", "150"))
    raw_metrics = tuple(
        m.strip() for m in os.getenv("COLS", "rgbhex,oklch").split(",") if m.strip()
    )
    metrics = tuple(m for m in raw_metrics if m in CHART_METRICS) or ("rgbhex",)
    title = os.getenv("TITLE", "").strip() or None
    output = os.getenv("OUTPUT", "chart.svg")

    doc = load_swatch_set(sys.stdin)
    svg = render_svg_chart(
        doc,
        cols=cols,
        swatch_size=swatch_size,
        metrics=metrics,
        title=title,
    )
    Path(output).write_text(svg, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
