"""Grid layout dimension helper for palette swatch charts."""

from __future__ import annotations

import math


def find_grid_dimensions(n: int, aspect_ratio: tuple[int, int]) -> tuple[int, int]:
    """Return (rows, cols) covering at least n cells closest to aspect_ratio (w, h)."""
    if n <= 0:
        return (0, 0)
    w, h = aspect_ratio
    target_ratio = w / h
    best_pair: tuple[int, int] = (1, n)
    min_diff = float("inf")

    for r in range(1, n + 1):
        c = math.ceil(n / r)
        ratio = c / r
        diff = abs(ratio - target_ratio)
        if diff < min_diff:
            min_diff = diff
            best_pair = (r, c)

    return best_pair
