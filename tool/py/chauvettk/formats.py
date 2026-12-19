"""Foreign palette format readers and writers (.gpl, .gpa, .ase, X11 #define, CSS)."""

from __future__ import annotations

import re
import struct
from pathlib import Path

from .color import lab_to_rgb24
from .swatch import COMMENT_FIELDS, RGBSwatch, SwatchError, SwatchSet

_HEX6_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")
_GPL_ROW_RE = re.compile(r"^\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})(?:\s+(.*?))?\s*$")
_XDEF_DEFINE_RE = re.compile(
    r"^\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+#([0-9A-Fa-f]{6})\b(?:\s*!\s*(.*))?\s*$"
)
_XDEF_META_RE = re.compile(r"^!\s*@([A-Za-z0-9_]+):\s*(.*?)\s*$")
_CSS_META_RE = re.compile(r"^\s*(?:/\*\s*)?@([A-Za-z0-9_]+):\s*(.*?)(?:\s*\*/)?\s*$")
_CSS_VAR_RE = re.compile(r"--([A-Za-z0-9_-]+)\s*:\s*#([0-9A-Fa-f]{6})\b")

_COMMENT_ATTR = {key: attr for key, attr in COMMENT_FIELDS}


def _default_name(origin: str | None) -> str:
    if not origin or origin == "-":
        return "untitled"
    stem = Path(origin).stem
    return stem or "untitled"


def _dedupe_swatches(entries: list[tuple[str, tuple[int, int, int], str | None]]) -> list[RGBSwatch]:
    """Build RGBSwatch list, disambiguating duplicate names deterministically."""
    counts: dict[str, int] = {}
    out: list[RGBSwatch] = []
    for idx, (raw_name, rgb, note) in enumerate(entries, start=1):
        base = (raw_name or "").replace("\t", " ").strip() or f"Color{idx}"
        seen = counts.get(base, 0) + 1
        counts[base] = seen
        name = base if seen == 1 else f"{base}_{seen}"
        while name in counts and seen > 1:
            seen += 1
            counts[base] = seen
            name = f"{base}_{seen}"
        counts.setdefault(name, 1)
        out.append(RGBSwatch(name, rgb=rgb, note=note))
    return out


def _meta_kwargs(
    meta: dict[str, str],
    extra: dict[str, str],
    origin: str | None,
) -> dict:
    values = {_COMMENT_ATTR[k]: v for k, v in meta.items() if k in _COMMENT_ATTR}
    values.setdefault("name", _default_name(origin))
    values.setdefault("version", "0")
    values.setdefault("author", "-")
    values["extra"] = extra
    return values


def _take_meta_pair(key: str, value: str, meta: dict[str, str], extra: dict[str, str]) -> None:
    if key in _COMMENT_ATTR:
        meta[key] = value
    else:
        extra[key] = value


# ---------------------------------------------------------------------------
# GIMP Palette (.gpl)
# ---------------------------------------------------------------------------

def loads_gpl(text: str, *, origin: str | None = None) -> SwatchSet:
    """Parse a GIMP Palette (.gpl) text document into a SwatchSet."""
    lines = text.splitlines()
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx >= len(lines) or lines[idx].strip() != "GIMP Palette":
        raise SwatchError("not a GIMP Palette file (missing 'GIMP Palette' header)")
    idx += 1

    name: str | None = None
    entries: list[tuple[str, tuple[int, int, int], str | None]] = []
    for line in lines[idx:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("Name:"):
            val = stripped.split(":", 1)[1].strip()
            if val:
                name = val
            continue
        if stripped.startswith("Columns:"):
            continue
        m = _GPL_ROW_RE.match(line)
        if not m:
            raise SwatchError(f"invalid GIMP Palette row: {stripped}")
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            raise SwatchError(f"RGB out of 0..255 range in GIMP Palette: {stripped}")
        sw_name = (m.group(4) or "").strip() or f"Color{len(entries) + 1}"
        entries.append((sw_name, (r, g, b), None))

    return SwatchSet(
        name=name or _default_name(origin),
        version="0",
        author="-",
        swatches=_dedupe_swatches(entries),
    )


def dumps_gpl(document: SwatchSet) -> str:
    """Serialize a SwatchSet to GIMP Palette (.gpl) text."""
    lines = [
        "GIMP Palette",
        f"Name: {document.name}",
        "Columns: 0",
        "#",
    ]
    for sw in document.swatches:
        r, g, b = sw.rgb
        lines.append(f"{r:3d} {g:3d} {b:3d}\t{sw.name}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Gpick native binary (.gpa v0.2)
# ---------------------------------------------------------------------------

_GPA_MAGIC = b"GPA version 0.2\x00"


def _read_u32(data: bytes, pos: int) -> tuple[int, int]:
    if pos + 4 > len(data):
        raise SwatchError("unexpected end of GPA data")
    return struct.unpack_from("<I", data, pos)[0], pos + 4


def _read_u64(data: bytes, pos: int) -> tuple[int, int]:
    if pos + 8 > len(data):
        raise SwatchError("unexpected end of GPA data")
    return struct.unpack_from("<Q", data, pos)[0], pos + 8


def _gpa_chunk(name: bytes, payload: bytes) -> bytes:
    if len(name) > 16:
        raise ValueError("GPA chunk name exceeds 16 bytes")
    return name.ljust(16, b"\x00") + struct.pack("<Q", len(payload)) + payload


def loads_gpa(data: bytes, *, origin: str | None = None) -> SwatchSet:
    """Parse a Gpick native binary (.gpa v0.2) payload into a SwatchSet."""
    if not data.startswith(b"GPA version 0."):
        raise SwatchError("not a Gpick GPA file")
    pos = 28  # 16B magic + 12B format preamble
    chunks: dict[str, bytes] = {}
    while pos < len(data):
        if pos + 24 > len(data):
            raise SwatchError("truncated GPA chunk header")
        raw_name = data[pos : pos + 16]
        chunk_name = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        pos += 16
        chunk_size, pos = _read_u64(data, pos)
        if pos + chunk_size > len(data):
            raise SwatchError(f"truncated GPA chunk {chunk_name!r}")
        chunks[chunk_name] = data[pos : pos + chunk_size]
        pos += chunk_size

    if "handler_map" not in chunks or "color_list" not in chunks:
        raise SwatchError("GPA file missing handler_map or color_list")

    hdata = chunks["handler_map"]
    hcount, hp = _read_u32(hdata, 0)
    handlers: list[str] = []
    for _ in range(hcount):
        slen, hp = _read_u32(hdata, hp)
        if hp + slen > len(hdata):
            raise SwatchError("truncated GPA handler_map")
        handlers.append(hdata[hp : hp + slen].decode("utf-8", errors="replace"))
        hp += slen

    cdata = chunks["color_list"]
    cp = 0
    entries: list[tuple[str, tuple[int, int, int], str | None]] = []
    while cp < len(cdata):
        nfields, cp = _read_u32(cdata, cp)
        rec_color: tuple[int, int, int] | None = None
        rec_name = ""
        for _ in range(nfields):
            if cp >= len(cdata):
                raise SwatchError("truncated GPA color_list field")
            ftype_idx = cdata[cp]
            cp += 1
            if ftype_idx >= len(handlers):
                raise SwatchError(f"unknown GPA handler index {ftype_idx}")
            ftype = handlers[ftype_idx]
            klen, cp = _read_u32(cdata, cp)
            if cp + klen > len(cdata):
                raise SwatchError("truncated GPA key")
            key = cdata[cp : cp + klen].decode("utf-8", errors="replace")
            cp += klen
            vlen, cp = _read_u32(cdata, cp)
            if cp + vlen > len(cdata):
                raise SwatchError("truncated GPA value")
            val = cdata[cp : cp + vlen]
            cp += vlen
            if ftype == "color" and key == "color":
                if len(val) != 16:
                    raise SwatchError(f"expected 16-byte RGBA float tuple in GPA, got {len(val)}")
                r, g, b, _a = struct.unpack("<4f", val)
                rec_color = (
                    max(0, min(255, round(r * 255.0))),
                    max(0, min(255, round(g * 255.0))),
                    max(0, min(255, round(b * 255.0))),
                )
            elif ftype == "string" and key == "name":
                rec_name = val.decode("utf-8", errors="replace")
        if rec_color is not None:
            entries.append((rec_name or f"Color{len(entries) + 1}", rec_color, None))

    return SwatchSet(
        name=_default_name(origin),
        version="0",
        author="-",
        swatches=_dedupe_swatches(entries),
    )


def dumps_gpa(document: SwatchSet) -> bytes:
    """Serialize a SwatchSet to Gpick native binary (.gpa v0.2) bytes."""
    header = _GPA_MAGIC + struct.pack("<IIHH", 4, 0, 0, 1)

    hmap = bytearray(struct.pack("<I", 2))
    for hname in (b"color", b"string"):
        hmap.extend(struct.pack("<I", len(hname)))
        hmap.extend(hname)

    clist = bytearray()
    cpos = bytearray()
    for idx, sw in enumerate(document.swatches):
        r, g, b = sw.rgb
        name_bytes = sw.name.encode("utf-8")
        clist.extend(struct.pack("<I", 2))
        clist.append(0)  # color handler
        clist.extend(struct.pack("<I", 5) + b"color")
        clist.extend(struct.pack("<I4f", 16, r / 255.0, g / 255.0, b / 255.0, 1.0))
        clist.append(1)  # string handler
        clist.extend(struct.pack("<I", 4) + b"name")
        clist.extend(struct.pack("<I", len(name_bytes)) + name_bytes)
        cpos.extend(struct.pack("<I", idx))

    return (
        header
        + _gpa_chunk(b"handler_map", bytes(hmap))
        + _gpa_chunk(b"color_list", bytes(clist))
        + _gpa_chunk(b"color_positions", bytes(cpos))
    )


# ---------------------------------------------------------------------------
# Adobe Swatch Exchange (.ase v1.0)
# ---------------------------------------------------------------------------

def _ase_str(block: bytes, pos: int) -> tuple[str, int]:
    if pos + 2 > len(block):
        raise SwatchError("truncated ASE string length")
    nchars = struct.unpack_from(">H", block, pos)[0]
    pos += 2
    byte_len = nchars * 2
    if pos + byte_len > len(block):
        raise SwatchError("truncated ASE UTF-16 string")
    text = block[pos : pos + byte_len].decode("utf-16-be", errors="replace").rstrip("\x00")
    return text, pos + byte_len


def _ase_color_rgb(model: str, block: bytes, pos: int) -> tuple[int, int, int]:
    if model == "RGB ":
        if pos + 12 > len(block):
            raise SwatchError("truncated ASE RGB swatch")
        r, g, b = struct.unpack_from(">3f", block, pos)
        return (
            max(0, min(255, round(r * 255.0))),
            max(0, min(255, round(g * 255.0))),
            max(0, min(255, round(b * 255.0))),
        )
    if model == "GRAY":
        if pos + 4 > len(block):
            raise SwatchError("truncated ASE GRAY swatch")
        (gray,) = struct.unpack_from(">f", block, pos)
        v = max(0, min(255, round(gray * 255.0)))
        return (v, v, v)
    if model == "CMYK":
        if pos + 16 > len(block):
            raise SwatchError("truncated ASE CMYK swatch")
        c, m, y, k = struct.unpack_from(">4f", block, pos)
        r = (1.0 - c) * (1.0 - k)
        g = (1.0 - m) * (1.0 - k)
        b = (1.0 - y) * (1.0 - k)
        return (
            max(0, min(255, round(r * 255.0))),
            max(0, min(255, round(g * 255.0))),
            max(0, min(255, round(b * 255.0))),
        )
    if model == "LAB ":
        if pos + 12 > len(block):
            raise SwatchError("truncated ASE LAB swatch")
        l_norm, a_val, b_val = struct.unpack_from(">3f", block, pos)
        return lab_to_rgb24(l_norm * 100.0, a_val, b_val)
    raise SwatchError(f"unsupported ASE color model {model!r}")


def loads_ase(data: bytes, *, origin: str | None = None) -> SwatchSet:
    """Parse an Adobe Swatch Exchange (.ase) binary payload into a SwatchSet."""
    if len(data) < 12 or data[:4] != b"ASEF":
        raise SwatchError("not an Adobe Swatch Exchange (ASEF) file")
    _major, _minor, nblocks = struct.unpack_from(">HHI", data, 4)
    pos = 12
    group_name: str | None = None
    entries: list[tuple[str, tuple[int, int, int], str | None]] = []

    for _ in range(nblocks):
        if pos + 6 > len(data):
            raise SwatchError("truncated ASE block header")
        btype, blen = struct.unpack_from(">HI", data, pos)
        pos += 6
        if pos + blen > len(data):
            raise SwatchError("truncated ASE block body")
        block = data[pos : pos + blen]
        pos += blen

        if btype == 0xC001:
            gname, _ = _ase_str(block, 0)
            if gname and group_name is None:
                group_name = gname
        elif btype == 0x0001:
            sw_name, off = _ase_str(block, 0)
            if off + 4 > len(block):
                raise SwatchError("truncated ASE color model")
            model = block[off : off + 4].decode("ascii", errors="replace")
            rgb = _ase_color_rgb(model, block, off + 4)
            entries.append((sw_name or f"Color{len(entries) + 1}", rgb, None))

    return SwatchSet(
        name=group_name or _default_name(origin),
        version="0",
        author="-",
        swatches=_dedupe_swatches(entries),
    )


def dumps_ase(document: SwatchSet) -> bytes:
    """Serialize a SwatchSet to Adobe Swatch Exchange (.ase v1.0) bytes."""
    out = bytearray(b"ASEF")
    out.extend(struct.pack(">HHI", 1, 0, len(document.swatches)))
    for sw in document.swatches:
        name_u16 = (sw.name + "\x00").encode("utf-16-be")
        nchars = len(sw.name) + 1
        r, g, b = sw.rgb
        body = (
            struct.pack(">H", nchars)
            + name_u16
            + b"RGB "
            + struct.pack(">3fH", r / 255.0, g / 255.0, b / 255.0, 0)
        )
        out.extend(struct.pack(">HI", 0x0001, len(body)))
        out.extend(body)
    return bytes(out)


# ---------------------------------------------------------------------------
# X11 #define palette (xdef)
# ---------------------------------------------------------------------------

def _safe_xdef_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_")
    if not cleaned:
        return "Color"
    if cleaned[0].isdigit():
        return f"C_{cleaned}"
    return cleaned


def loads_xdef(text: str, *, origin: str | None = None) -> SwatchSet:
    """Parse X11 `#define Name #RRGGBB` palette definitions into a SwatchSet."""
    meta: dict[str, str] = {}
    extra: dict[str, str] = {}
    entries: list[tuple[str, tuple[int, int, int], str | None]] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        mm = _XDEF_META_RE.match(stripped)
        if mm:
            _take_meta_pair(mm.group(1), mm.group(2).strip(), meta, extra)
            continue
        md = _XDEF_DEFINE_RE.match(line)
        if md:
            name, hex_digits, comment = md.group(1), md.group(2), md.group(3)
            rgb = (int(hex_digits[0:2], 16), int(hex_digits[2:4], 16), int(hex_digits[4:6], 16))
            note = comment.strip() if comment and comment.strip() else None
            entries.append((name, rgb, note))

    if not entries:
        raise SwatchError("no '#define Name #RRGGBB' color entries found")

    kwargs = _meta_kwargs(meta, extra, origin)
    return SwatchSet(swatches=_dedupe_swatches(entries), **kwargs)


def dumps_xdef(document: SwatchSet) -> str:
    """Serialize a SwatchSet to X11 `#define` palette format."""
    lines = [
        f"! @name: {document.name}",
        f"! @version: {document.version}",
        f"! @author: {document.author}",
    ]
    if document.description:
        lines.append(f"! @description: {document.description}")
    lines.append("")

    seen_idents: dict[str, int] = {}
    for sw in document.swatches:
        base = _safe_xdef_ident(sw.name)
        count = seen_idents.get(base, 0) + 1
        seen_idents[base] = count
        ident = base if count == 1 else f"{base}_{count}"
        row = f"#define {ident:<22} #{sw.hex}"
        if sw.note:
            row = f"{row} ! {sw.note}"
        lines.append(row)

    lines.append("")
    lines.append("! ex:ft=xdefaults:")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CSS custom properties (css)
# ---------------------------------------------------------------------------

def _slug_css(name: str) -> str:
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name.strip())
    kebab = re.sub(r"[^A-Za-z0-9]+", "-", split).strip("-").lower()
    return kebab or "color"


def loads_css(text: str, *, origin: str | None = None) -> SwatchSet:
    """Parse CSS custom properties (`--name: #RRGGBB;`) into a SwatchSet."""
    meta: dict[str, str] = {}
    extra: dict[str, str] = {}
    entries: list[tuple[str, tuple[int, int, int], str | None]] = []

    for line in text.splitlines():
        mm = _CSS_META_RE.match(line)
        if mm:
            _take_meta_pair(mm.group(1), mm.group(2).strip(), meta, extra)
            continue
        for vm in _CSS_VAR_RE.finditer(line):
            var_name, hex_digits = vm.group(1), vm.group(2)
            rgb = (int(hex_digits[0:2], 16), int(hex_digits[2:4], 16), int(hex_digits[4:6], 16))
            entries.append((var_name, rgb, None))

    if not entries:
        raise SwatchError("no CSS '--name: #RRGGBB' color variables found")

    kwargs = _meta_kwargs(meta, extra, origin)
    return SwatchSet(swatches=_dedupe_swatches(entries), **kwargs)


def dumps_css(document: SwatchSet) -> str:
    """Serialize a SwatchSet to CSS `:root` custom properties."""
    lines = [
        f"/* @name: {document.name} */",
        f"/* @version: {document.version} */",
        f"/* @author: {document.author} */",
    ]
    if document.description:
        lines.append(f"/* @description: {document.description} */")
    lines.append(":root {")

    seen_slugs: dict[str, int] = {}
    for sw in document.swatches:
        base = _slug_css(sw.name)
        count = seen_slugs.get(base, 0) + 1
        seen_slugs[base] = count
        slug = base if count == 1 else f"{base}-{count}"
        lines.append(f"  --{slug}: #{sw.hex.lower()};")

    lines.append("}")
    return "\n".join(lines) + "\n"
