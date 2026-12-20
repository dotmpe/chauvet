"""Shared web-UI CSS custom-property bundle and JSON manifest exporters."""

from __future__ import annotations

import json
from collections.abc import Sequence

from .theme import SemanticPalette, SemanticTheme


def _hex_rgb(hex_color: str) -> tuple[int, int, int]:
    digits = hex_color.lstrip("#")
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _mix_hex(hex_a: str, hex_b: str, weight_a: float) -> str:
    ra, ga, ba = _hex_rgb(hex_a)
    rb, gb, bb = _hex_rgb(hex_b)
    wb = 1.0 - weight_a
    r = max(0, min(255, round(ra * weight_a + rb * wb)))
    g = max(0, min(255, round(ga * weight_a + gb * wb)))
    b = max(0, min(255, round(ba * weight_a + bb * wb)))
    return f"#{r:02x}{g:02x}{b:02x}"


def _rgba(hex_color: str, alpha: float) -> str:
    r, g, b = _hex_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def derive_realm_accents(theme: SemanticTheme, *, limit: int = 8) -> list[str]:
    """Derive a deterministic ordered list of distinct accent hexes for a theme."""
    candidates = [
        theme.dark.tokens["accent"],
        theme.dark.tokens["link"],
        theme.dark.tokens["info"],
        theme.dark.tokens["ok"],
        theme.dark.tokens["warn"],
        theme.dark.tokens["link.visited"],
        theme.dark.tokens["err"],
        theme.dark.tokens["border.strong"],
        theme.light.tokens["accent"],
        theme.light.tokens["link"],
        theme.light.tokens["info"],
        theme.light.tokens["warn"],
        theme.light.tokens["err"],
    ]
    out: list[str] = []
    seen: set[str] = set()
    for raw in candidates:
        hx = raw.lower()
        if hx not in seen:
            seen.add(hx)
            out.append(hx)
        if len(out) >= limit:
            break
    return out


def _polarity_css_vars(pal: SemanticPalette) -> list[tuple[str, str]]:
    t = pal.tokens
    is_dark = pal.polarity == "dark"

    link_hover = (
        t["accent"].lower()
        if is_dark
        else _mix_hex(t["link"], t["fg.strong"], 0.72)
    )
    header_top = _mix_hex(t["bg.alt"], t["paper"], 0.55)
    card_bg = _mix_hex(t["bg.alt"], t["paper"], 0.45)
    pri_c = t["warn"].lower() if is_dark else _mix_hex(t["warn"], t["ok"], 0.75)

    shadow_base = (
        _mix_hex(t["bg"], "#000000", 0.35) if is_dark else t["fg.strong"]
    )
    lb_stage_bg = (
        _mix_hex(t["bg"], "#000000", 0.70) if is_dark else t["fg.strong"].lower()
    )

    if is_dark:
        shadow_sheet = (
            f"0 12px 32px {_rgba(shadow_base, 0.50)}, "
            f"0 2px 8px {_rgba(shadow_base, 0.34)}"
        )
        shadow_region = f"0 2px 12px {_rgba(shadow_base, 0.30)}"
        shadow_pop = f"0 8px 22px {_rgba(shadow_base, 0.52)}"
        backdrop = _rgba(shadow_base, 0.62)
    else:
        shadow_sheet = (
            f"0 10px 28px {_rgba(shadow_base, 0.09)}, "
            f"0 2px 6px {_rgba(shadow_base, 0.05)}"
        )
        shadow_region = f"0 2px 10px {_rgba(shadow_base, 0.06)}"
        shadow_pop = f"0 6px 18px {_rgba(shadow_base, 0.13)}"
        backdrop = _rgba(shadow_base, 0.38)

    vars_list: list[tuple[str, str]] = [
        ("color-scheme", "dark" if is_dark else "light"),
        ("--bg", t["bg"].lower()),
        ("--bg-alt", t["bg.alt"].lower()),
        ("--paper", t["paper"].lower()),
        ("--panel", t["panel"].lower()),
        ("--border", t["border"].lower()),
        ("--border-strong", t["border.strong"].lower()),
        ("--fg", t["fg"].lower()),
        ("--fg-strong", t["fg.strong"].lower()),
        ("--fg-muted", t["fg.muted"].lower()),
        ("--accent", t["accent"].lower()),
        ("--link", t["link"].lower()),
        ("--link-visited", t["link.visited"].lower()),
        ("--ok", t["ok"].lower()),
        ("--warn", t["warn"].lower()),
        ("--err", t["err"].lower()),
        ("--info", t["info"].lower()),
        ("--text", "var(--fg)"),
        ("--text-strong", "var(--fg-strong)"),
        ("--ink", "var(--fg)"),
        ("--muted", "var(--fg-muted)"),
        ("--link-hover", link_hover),
        ("--accent-border", "var(--accent)"),
        ("--rel-color", "var(--link-visited)"),
        ("--header-top", header_top),
        ("--docinfo-bg", "var(--bg-alt)"),
        ("--code-bg", "var(--bg-alt)"),
        ("--card-bg", card_bg),
        ("--pill-bg", "var(--panel)"),
        ("--card", "var(--paper)"),
        ("--pill", "var(--pill-bg)"),
        ("--glyph-muted", "var(--fg-muted)"),
        ("--pri-a", "var(--err)"),
        ("--pri-b", "var(--warn)"),
        ("--pri-c", pri_c),
        ("--proj-accent", "var(--info)"),
        ("--schema-bg", _rgba(t["link.visited"], 0.16 if is_dark else 0.14)),
        ("--schema-border", _rgba(t["link.visited"], 0.44 if is_dark else 0.42)),
        ("--hover-tint", _rgba(t["accent"], 0.15 if is_dark else 0.18)),
        ("--row-hover", _rgba(t["info"], 0.11 if is_dark else 0.12)),
        ("--quote-bg", _rgba(t["border"], 0.48 if is_dark else 0.16)),
        ("--gutter-sign-bg", _rgba(t["paper"], 0.82 if is_dark else 0.76)),
        ("--gutter-focus-bg", _rgba(t["paper"], 0.48)),
        ("--gutter-focus-border", _rgba(t["border"], 0.68)),
        ("--gutter-hover-bg", _rgba(t["paper"], 0.94 if is_dark else 0.90)),
        ("--shadow-sheet", shadow_sheet),
        ("--shadow-region", shadow_region),
        ("--shadow-pop", shadow_pop),
        ("--backdrop", backdrop),
        ("--lb-stage-bg", lb_stage_bg),
    ]
    return vars_list


def _format_rule(selector: str, decls: list[tuple[str, str]], indent: str = "  ") -> list[str]:
    lines = [f"{indent}{selector} {{"]
    for prop, val in decls:
        lines.append(f"{indent}  {prop}: {val};")
    lines.append(f"{indent}}}")
    return lines


def render_css_theme_bundle(themes: Sequence[SemanticTheme]) -> str:
    """Render a deterministic multi-theme CSS custom-property bundle."""
    ids = ", ".join(t.id for t in themes)
    lines = [
        f"  /* Generated by chauvet-tk export css ({ids}) */",
    ]
    for theme in themes:
        light_vars = _polarity_css_vars(theme.light)
        dark_vars = _polarity_css_vars(theme.dark)
        lines.append(f"  /* Theme: {theme.name} ({theme.id} v{theme.version}) */")
        lines.extend(_format_rule(f'html[data-palette="{theme.id}"]', light_vars))
        lines.append("  @media (prefers-color-scheme: dark) {")
        lines.extend(
            _format_rule(
                f'html[data-palette="{theme.id}"]:not([data-theme="light"])',
                dark_vars,
                indent="    ",
            )
        )
        lines.append("  }")
        lines.extend(
            _format_rule(
                f'html[data-palette="{theme.id}"][data-theme="dark"]',
                dark_vars,
            )
        )
    return "\n".join(lines) + "\n"


def render_web_manifest_json(themes: Sequence[SemanticTheme]) -> str:
    """Render a deterministic JSON manifest of semantic themes and realm accents."""
    items = [
        {
            "id": theme.id,
            "name": theme.name,
            "version": theme.version,
            "defaultPolarity": theme.default_polarity,
            "accents": derive_realm_accents(theme),
            "light": dict(theme.light.tokens),
            "dark": dict(theme.dark.tokens),
        }
        for theme in themes
    ]
    return json.dumps({"themes": items}, indent=2) + "\n"
