"""Native color swatches.

A swatch is a name plus one 8-bit sRGB color. A set is that list plus the
small metadata envelope stored in Chauvet rgb.txt comments. JSON is a machine
copy of the same objects.
"""

from __future__ import annotations

import json
import re

# Comment key, then SwatchSet attribute. UUID is the comment spelling of id.
COMMENT_FIELDS = (
    ("version", "version"),
    ("author", "author"),
    ("name", "name"),
    ("description", "description"),
    ("baseColor", "base_color"),
    ("colorSpaceName", "color_space_name"),
    ("UUID", "id"),
)

_RESERVED_EXTRA = frozenset(key for key, _attr in COMMENT_FIELDS)
_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6})$")
_EXTRA_KEY_RE = re.compile(r"[A-Za-z0-9_]+")


class SwatchError(ValueError):
    """A color set could not be built, read, or written."""


def _single_line(value, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise SwatchError(f"{label} must be a string")
    text = value.strip()
    if "\n" in text or "\r" in text:
        raise SwatchError(f"{label} must be a single line")
    return text or None


def _required_line(value, label: str) -> str:
    text = _single_line(value, label)
    if text is None:
        raise SwatchError(f"color set needs {label}")
    return text


def _swatch_name(value) -> str:
    text = _single_line(value, "swatch name")
    if text is None:
        raise SwatchError("swatch needs a name")
    if "\t" in text:
        raise SwatchError("swatch name cannot contain a tab")
    return text


def _swatch_note(value) -> str | None:
    text = _single_line(value, "swatch note")
    if text is not None and "\t" in text:
        raise SwatchError("swatch note cannot contain a tab")
    return text


def _channel(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SwatchError("RGB channel must be an int from 0 to 255")
    if value < 0 or value > 255:
        raise SwatchError("RGB channel must be an int from 0 to 255")
    return value


def _parse_hex(value) -> tuple[int, int, int]:
    if not isinstance(value, str):
        raise SwatchError("hex color must be six digits")
    match = _HEX_RE.fullmatch(value.strip())
    if not match:
        raise SwatchError("hex color must be six digits")
    digits = match.group(1)
    return tuple(int(digits[index:index + 2], 16) for index in (0, 2, 4))


def _parse_rgb(value) -> tuple[int, int, int]:
    if isinstance(value, str) or not isinstance(value, (tuple, list)):
        raise SwatchError("RGB color must be a tuple of three ints")
    if len(value) != 3:
        raise SwatchError("RGB color must be a tuple of three ints")
    return tuple(_channel(channel) for channel in value)


def _coerce_color(value) -> tuple[int, int, int]:
    if isinstance(value, str):
        return _parse_hex(value)
    return _parse_rgb(value)


def _resolve_rgb(name: str, color, hex_text, rgb) -> tuple[int, int, int]:
    found = []
    if color is not None:
        found.append(_coerce_color(color))
    if hex_text is not None:
        found.append(_parse_hex(hex_text))
    if rgb is not None:
        found.append(_parse_rgb(rgb))
    if not found:
        raise SwatchError(f"{name} needs a hex color or an RGB tuple")
    for other in found[1:]:
        if other != found[0]:
            raise SwatchError(f"{name} hex and RGB do not match")
    return found[0]


def _clean_extra(extra) -> dict[str, str]:
    if extra is None:
        return {}
    if not isinstance(extra, dict):
        raise SwatchError("extra must be an object")
    cleaned = {}
    for key, value in extra.items():
        key_text = _single_line(key, "extra field")
        if key_text is None:
            raise SwatchError("extra field needs a name")
        if key_text in _RESERVED_EXTRA:
            raise SwatchError(f"extra field {key_text} is reserved")
        if not _EXTRA_KEY_RE.fullmatch(key_text):
            raise SwatchError(f"extra field {key_text} must be a plain name")
        text = _single_line(value, key_text)
        if text is not None:
            cleaned[key_text] = text
    return cleaned


class RGBSwatch:
    """One named 8-bit sRGB color. The stored value is the RGB tuple."""

    def __init__(
        self,
        name: str,
        color: str | tuple | list | None = None,
        *,
        hex: str | None = None,
        rgb: tuple | list | None = None,
        note: str | None = None,
    ):
        self.name = _swatch_name(name)
        self.note = _swatch_note(note)
        self.rgb = _resolve_rgb(self.name, color, hex, rgb)

    @property
    def hex(self) -> str:
        return "".join(f"{channel:02X}" for channel in self.rgb)

    def to_dict(self) -> dict:
        data = {"name": self.name, "rgb": list(self.rgb)}
        if self.note:
            data["note"] = self.note
        return data

    @classmethod
    def from_dict(cls, data) -> RGBSwatch:
        if not isinstance(data, dict):
            raise SwatchError("swatch must be an object")
        unknown = set(data) - {"name", "rgb", "note"}
        if unknown:
            names = ", ".join(sorted(unknown))
            raise SwatchError(f"unknown swatch fields: {names}")
        if "name" not in data:
            raise SwatchError("swatch needs a name")
        if "rgb" not in data:
            raise SwatchError(f"{data['name']} needs an RGB tuple")
        return cls(data["name"], rgb=data["rgb"], note=data.get("note"))

    def __eq__(self, other) -> bool:
        if not isinstance(other, RGBSwatch):
            return False
        return (self.name, self.rgb, self.note) == (other.name, other.rgb, other.note)

    def __repr__(self) -> str:
        note = "" if self.note is None else f", note={self.note!r}"
        return f"RGBSwatch({self.name!r}, #{self.hex}{note})"


class SwatchSet:
    """Ordered named swatches plus the distribution envelope."""

    def __init__(
        self,
        name: str,
        version: str,
        author: str,
        *,
        description: str | None = None,
        color_space_name: str | None = None,
        base_color: str | None = None,
        id: str | None = None,
        swatches: list[RGBSwatch] | tuple[RGBSwatch, ...] | None = None,
        extra: dict | None = None,
    ):
        self.name = _required_line(name, "a name")
        self.version = _required_line(version, "a version")
        self.author = _required_line(author, "an author")
        self.description = _single_line(description, "description")
        if color_space_name is None or (
            isinstance(color_space_name, str) and not color_space_name.strip()
        ):
            color_space_name = "sRGB"
        self.color_space_name = _required_line(color_space_name, "a color space")
        self.base_color = _single_line(base_color, "base color")
        self.id = _single_line(id, "id")
        self.extra = _clean_extra(extra)
        self.swatches = _swatch_tuple(swatches)

    def to_dict(self) -> dict:
        data = {
            "name": self.name,
            "version": self.version,
            "author": self.author,
        }
        if self.description:
            data["description"] = self.description
        data["colorSpaceName"] = self.color_space_name
        if self.base_color:
            data["baseColor"] = self.base_color
        if self.id:
            data["id"] = self.id
        if self.extra:
            data["extra"] = dict(self.extra)
        data["swatches"] = [swatch.to_dict() for swatch in self.swatches]
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data) -> SwatchSet:
        if not isinstance(data, dict):
            raise SwatchError("JSON color set must be an object")
        known = {
            "name", "version", "author", "description", "colorSpaceName",
            "baseColor", "id", "extra", "swatches",
        }
        unknown = set(data) - known
        if unknown:
            names = ", ".join(sorted(unknown))
            raise SwatchError(f"unknown color set fields: {names}")
        for field in ("name", "version", "author", "swatches"):
            if field not in data:
                raise SwatchError(f"color set needs {field}")
        raw_swatches = data["swatches"]
        if not isinstance(raw_swatches, list):
            raise SwatchError("swatches must be a list")
        return cls(
            data["name"],
            data["version"],
            data["author"],
            description=data.get("description"),
            color_space_name=data.get("colorSpaceName") or "sRGB",
            base_color=data.get("baseColor"),
            id=data.get("id"),
            extra=data.get("extra"),
            swatches=tuple(RGBSwatch.from_dict(item) for item in raw_swatches),
        )

    @classmethod
    def from_json(cls, text: str) -> SwatchSet:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SwatchError(f"invalid JSON: {exc}") from exc
        return cls.from_dict(data)

    def __eq__(self, other) -> bool:
        if not isinstance(other, SwatchSet):
            return False
        return (
            self.name,
            self.version,
            self.author,
            self.description,
            self.color_space_name,
            self.base_color,
            self.id,
            self.extra,
            self.swatches,
        ) == (
            other.name,
            other.version,
            other.author,
            other.description,
            other.color_space_name,
            other.base_color,
            other.id,
            other.extra,
            other.swatches,
        )

    def __repr__(self) -> str:
        return f"SwatchSet({self.name!r}, n={len(self.swatches)})"


def _swatch_tuple(swatches) -> tuple[RGBSwatch, ...]:
    items = []
    seen = set()
    for swatch in swatches or ():
        if not isinstance(swatch, RGBSwatch):
            raise SwatchError("swatches must be RGBSwatch values")
        if swatch.name in seen:
            raise SwatchError(f"duplicate swatch name: {swatch.name}")
        seen.add(swatch.name)
        items.append(swatch)
    return tuple(items)


def render_summary(document: SwatchSet) -> str:
    """Text a person reads. This is not a file format."""
    lines = [
        f"name: {document.name}",
        f"version: {document.version}",
        f"count: {len(document.swatches)}",
    ]
    for swatch in document.swatches:
        lines.append(f"{swatch.name} #{swatch.hex}")
    return "\n".join(lines) + "\n"
