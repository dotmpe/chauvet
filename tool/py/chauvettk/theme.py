"""Two-layer semantic theme schema backed by user-conf-ymap."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from userconf_ymap.format import NestedListItemExpander
from userconf_ymap.leaf import ConfigError, ContextError, RunTimeError
from userconf_ymap.resolve import YqResolver, YqRgbHexThemeResolver

from .color import contrast_ratio, wcag_grade
from .rgbtxt import load_swatch_set
from .swatch import RGBSwatch, SwatchError, SwatchSet

SEMANTIC_TOKENS: tuple[str, ...] = (
    "bg",
    "bg.alt",
    "paper",
    "panel",
    "border",
    "border.strong",
    "fg",
    "fg.strong",
    "fg.muted",
    "accent",
    "link",
    "link.visited",
    "ok",
    "warn",
    "err",
    "info",
)
SEMANTIC_TOKEN_SET = frozenset(SEMANTIC_TOKENS)
POLARITIES: tuple[str, str] = ("light", "dark")

_CONTRAST_TOKENS: tuple[str, ...] = (
    "fg",
    "fg.strong",
    "fg.muted",
    "link",
    "link.visited",
    "accent",
    "ok",
    "warn",
    "err",
    "info",
)
_HEX6_RE = re.compile(r"^#([0-9A-Fa-f]{6})$")
_UNRESOLVED_RE = re.compile(r"\{[^}]+\}")


class ThemeError(SwatchError):
    """A semantic theme definition could not be loaded or validated."""


def _parse_hex(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ThemeError(f"{label} must be a #RRGGBB hex string, got {type(value).__name__}")
    text = value.strip()
    if _UNRESOLVED_RE.search(text):
        raise ThemeError(f"{label} has unresolved placeholder: {text!r}")
    m = _HEX6_RE.fullmatch(text)
    if not m:
        raise ThemeError(f"{label} must be #RRGGBB hex, got {text!r}")
    return f"#{m.group(1).upper()}"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    digits = hex_color.lstrip("#")
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


@dataclass(frozen=True)
class SemanticPalette:
    """Expanded 16-token semantic color palette for a single polarity."""

    polarity: str
    tokens: dict[str, str]

    def __post_init__(self) -> None:
        if self.polarity not in POLARITIES:
            raise ThemeError(f"polarity must be 'light' or 'dark', got {self.polarity!r}")

    def rgb(self, token: str) -> tuple[int, int, int]:
        if token not in self.tokens:
            raise ThemeError(f"unknown semantic token {token!r}")
        return _hex_to_rgb(self.tokens[token])

    def to_swatch_set(
        self,
        name: str,
        version: str,
        author: str,
        *,
        description: str | None = None,
    ) -> SwatchSet:
        """Convert semantic tokens in canonical order into a SwatchSet."""
        swatches = [
            RGBSwatch(tok, self.tokens[tok])
            for tok in SEMANTIC_TOKENS
        ]
        return SwatchSet(
            name=name,
            version=version,
            author=author,
            description=description,
            base_color=self.polarity,
            color_space_name="sRGB",
            swatches=swatches,
        )

    def contrast_against_paper(self) -> dict[str, dict[str, object]]:
        """Compute WCAG 2.1 contrast ratios and grades against `paper`."""
        paper_rgb = self.rgb("paper")
        out: dict[str, dict[str, object]] = {}
        for tok in _CONTRAST_TOKENS:
            ratio = contrast_ratio(self.rgb(tok), paper_rgb)
            out[tok] = {
                "hex": self.tokens[tok],
                "ratio": round(ratio, 2),
                "grade": wcag_grade(ratio),
            }
        return out


@dataclass(frozen=True)
class SemanticTheme:
    """Two-layer theme pairing metadata, light/dark semantic maps, and target maps."""

    id: str
    name: str
    version: str
    author: str
    description: str | None
    default_polarity: str
    palette_ref: str | None
    light: SemanticPalette
    dark: SemanticPalette
    source_path: Path | None = None
    target_maps: dict[str, dict[str, str]] = field(default_factory=dict)

    def palette(self, polarity: str) -> SemanticPalette:
        if polarity == "light":
            return self.light
        if polarity == "dark":
            return self.dark
        raise ThemeError(f"polarity must be 'light' or 'dark', got {polarity!r}")

    def resolved_palette_path(self) -> Path | None:
        if not self.palette_ref:
            return None
        p = Path(self.palette_ref)
        if not p.is_absolute() and self.source_path is not None:
            return (self.source_path.parent / p).resolve()
        return p

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "author": self.author,
            "defaultPolarity": self.default_polarity,
        }
        if self.description:
            data["description"] = self.description
        if self.palette_ref:
            data["palette"] = self.palette_ref
        data["light"] = dict(self.light.tokens)
        data["dark"] = dict(self.dark.tokens)
        if self.target_maps:
            data["targetMaps"] = {k: dict(v) for k, v in self.target_maps.items()}
        return data


def _expand_semantic_map(
    raw_map: object,
    definitions: dict,
    expander: NestedListItemExpander,
    polarity: str,
) -> SemanticPalette:
    if not isinstance(raw_map, dict):
        raise ThemeError(f"maps.semantic_{polarity} must be a mapping")
    string_map = {str(k): str(v) for k, v in raw_map.items()}
    expanded = expander.expand(definitions, string_map)

    missing = [tok for tok in SEMANTIC_TOKENS if tok not in expanded]
    if missing:
        raise ThemeError(
            f"semantic_{polarity} missing required tokens: {', '.join(missing)}"
        )
    unknown = sorted(set(expanded) - SEMANTIC_TOKEN_SET)
    if unknown:
        raise ThemeError(
            f"semantic_{polarity} has unknown tokens: {', '.join(unknown)}"
        )

    normalized = {
        tok: _parse_hex(expanded[tok], f"semantic_{polarity}.{tok}")
        for tok in SEMANTIC_TOKENS
    }
    return SemanticPalette(polarity=polarity, tokens=normalized)


def _req_meta_str(meta: dict, key: str) -> str:
    val = meta.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ThemeError(f"metadata.{key} must be a non-empty string")
    return val.strip()


def load_theme(path: Path | str) -> SemanticTheme:
    """Load and expand a two-layer `.srgb.yaml` theme via user-conf-ymap."""
    src = Path(path)
    if not src.is_file():
        raise ThemeError(f"theme file not found: {src}")

    yq = YqResolver()
    yrgb = YqRgbHexThemeResolver()
    try:
        doc = yq.resolve(str(src), ".")
        definitions = yrgb.resolve(
            str(src),
            'first(.colors[]|select(type=="list" or type=="object"))',
        )
    except (
        ConfigError,
        ContextError,
        RunTimeError,
        subprocess.CalledProcessError,
        ValueError,
    ) as exc:
        raise ThemeError(f"failed to load theme {src}: {exc}") from exc

    if not isinstance(doc, dict):
        raise ThemeError(f"{src}: theme root must be a YAML mapping")

    meta = doc.get("metadata")
    if not isinstance(meta, dict):
        raise ThemeError(f"{src}: missing 'metadata' mapping")

    theme_id = _req_meta_str(meta, "id")
    name = _req_meta_str(meta, "name")
    version = str(meta.get("version") or "").strip()
    if not version:
        raise ThemeError("metadata.version must be a non-empty string")
    author = _req_meta_str(meta, "author")
    default_polarity = str(meta.get("defaultPolarity") or "dark").strip().lower()
    if default_polarity not in POLARITIES:
        raise ThemeError(
            f"metadata.defaultPolarity must be 'light' or 'dark', got {default_polarity!r}"
        )

    raw_desc = meta.get("description")
    description = raw_desc.strip() if isinstance(raw_desc, str) and raw_desc.strip() else None
    raw_pal = meta.get("palette")
    palette_ref = raw_pal.strip() if isinstance(raw_pal, str) and raw_pal.strip() else None

    maps = doc.get("maps")
    if not isinstance(maps, dict):
        raise ThemeError(f"{src}: missing 'maps' mapping")

    expander = NestedListItemExpander()
    light = _expand_semantic_map(maps.get("semantic_light"), definitions, expander, "light")
    dark = _expand_semantic_map(maps.get("semantic_dark"), definitions, expander, "dark")

    target_maps: dict[str, dict[str, str]] = {}
    for map_name, raw_map in maps.items():
        if map_name in ("semantic_light", "semantic_dark"):
            continue
        if isinstance(raw_map, dict) and all(
            not isinstance(v, (dict, list)) for v in raw_map.values()
        ):
            flat = {str(k): str(v) for k, v in raw_map.items()}
            target_maps[str(map_name)] = expander.expand(definitions, flat)

    return SemanticTheme(
        id=theme_id,
        name=name,
        version=version,
        author=author,
        description=description,
        default_polarity=default_polarity,
        palette_ref=palette_ref,
        light=light,
        dark=dark,
        source_path=src.resolve(),
        target_maps=target_maps,
    )


def validate_theme(
    theme: SemanticTheme,
    *,
    check_palette: bool = True,
    min_fg_contrast: float = 4.5,
) -> list[str]:
    """Return validation diagnostics for a SemanticTheme (empty list if valid)."""
    errors: list[str] = []

    if check_palette:
        pal_path = theme.resolved_palette_path()
        if pal_path is None:
            errors.append(f"{theme.id}: missing metadata.palette reference")
        elif not pal_path.is_file():
            errors.append(f"{theme.id}: referenced palette not found: {pal_path}")
        else:
            try:
                load_swatch_set(pal_path)
            except SwatchError as exc:
                errors.append(f"{theme.id}: invalid palette {pal_path}: {exc}")

    for polarity in POLARITIES:
        pal = theme.palette(polarity)
        paper_rgb = pal.rgb("paper")
        for tok in ("fg", "fg.strong"):
            ratio = contrast_ratio(pal.rgb(tok), paper_rgb)
            if ratio < min_fg_contrast:
                errors.append(
                    f"{theme.id} ({polarity}): {tok} ({pal.tokens[tok]}) vs paper "
                    f"({pal.tokens['paper']}) contrast {ratio:.2f} < {min_fg_contrast:.2f}"
                )

    return errors


def render_theme_summary(theme: SemanticTheme, *, polarity: str = "both") -> str:
    """Format a human-readable summary of a SemanticTheme."""
    lines = [
        f"id: {theme.id}",
        f"name: {theme.name}",
        f"version: {theme.version}",
        f"author: {theme.author}",
        f"default: {theme.default_polarity}",
    ]
    if theme.palette_ref:
        lines.append(f"palette: {theme.palette_ref}")

    polarities = POLARITIES if polarity == "both" else (polarity,)
    for pol in polarities:
        pal = theme.palette(pol)
        contrasts = pal.contrast_against_paper()
        lines.append("")
        lines.append(f"[{pol}]")
        for tok in SEMANTIC_TOKENS:
            hx = pal.tokens[tok]
            if tok in contrasts:
                info = contrasts[tok]
                lines.append(f"  {tok:<13} {hx}  ({info['ratio']:5.2f} {info['grade']})")
            else:
                lines.append(f"  {tok:<13} {hx}")
    return "\n".join(lines) + "\n"
