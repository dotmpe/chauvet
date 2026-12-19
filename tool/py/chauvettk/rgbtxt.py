from __future__ import annotations

import re
import sys
from io import StringIO
from pathlib import Path

from .swatch import (
    COMMENT_FIELDS,
    RGBSwatch,
    SwatchError,
    SwatchSet,
    render_summary,
)


CHAUVET_RGBTXT_COLS = [
    'rgb_24bit', 'x11_name', 'rgb_hex', 'xterm', 'urwid', 'tags'
]


wsc_rex = re.compile(r'\W+')

lcc = '!', ';', '#'


def rgbtxt_autofill():
    pass


def read_rgbtxt_datalines_fl(datain, keep_comments=False):
    """
    Read using plain Python, returns row-tuples.
    """
    palette = []
    ln = 0
    for line in datain.readlines():
        ln += 1
        if not len(line.strip()) or line[0] in lcc:
            if line[0] in lcc and keep_comments:
                palette.append(line.strip())
            continue
        cols = line.rstrip().split('\t')
        if len(cols) > 2 and not cols[1]:
            del cols[1]
        # XXX: skipping 'empty' colors, ie. rgb '- - -' as well.
        if line[0] == '-' or not len(cols[0]):
            rgb = None
        else:
            rgb_spec = wsc_rex.sub(' ', cols[0].strip())
            try:
                rgb = tuple(map(int, rgb_spec.split(' ')))
            except ValueError as e:
                print(f"Error on line {ln}, value '{rgb_spec}'", file=sys.stderr)
                raise e
        palette.append((rgb,)+tuple(cols[1:]))
    return palette


def read_rgbtxt_tsv_dict_fl(datain):
    """
    Read using csv package, returns row-dicts using CHAUVET_RGBTXT_COLS for
    key names.
    """
    import csv
    palette = []
    reader = csv.DictReader(datain, fieldnames=CHAUVET_RGBTXT_COLS,
                            delimiter='\t', skipinitialspace=True)
    for row in reader:
        if len(row['rgb_24bit']) and row['rgb_24bit'][0] in lcc:
            continue
        rgb_spec = row['rgb_24bit']
        if rgb_spec[0] == '-':
            row['rgb_24bit'] = None
        else:
            rgb_spec = wsc_rex.sub(' ', rgb_spec.strip())
            try:
                row['rgb_24bit'] = tuple(map(int, rgb_spec.split(' ')))
            except ValueError as e:
                raise e
        palette.append(row)
    return palette


SWATCH_FORMATS = ('json', 'rgbtxt', 'rgbtsv')

_META_RE = re.compile(r'^[#;!]+\s*@([A-Za-z0-9_]+):\s*(.*?)\s*$')
_HEX_COL_RE = re.compile(r'[0-9A-Fa-f]{6}')
_INDEX_COL_RE = re.compile(r'-?\d+')
_COMMENT_ATTR = {key: attr for key, attr in COMMENT_FIELDS}


def detect_swatch_format(path: str | Path | None) -> str | None:
    """Return json, rgbtxt, or rgbtsv from a filename. None when the name does not say."""
    if path is None:
        return None
    name = Path(str(path)).name.lower()
    if name in {'', '-'}:
        return None
    if name.endswith('.json'):
        return 'json'
    if name.endswith('.rgb.tsv') or name.endswith('.rgb.txt'):
        return 'rgbtsv'
    if name == 'rgb.txt':
        return 'rgbtxt'
    return None


def load_swatch_set(source, fmt: str | None = None, *, origin: str | None = None) -> SwatchSet:
    """Load a SwatchSet from a path, '-' (stdin), or a text stream.

    A known filename suffix wins over ``fmt``. Classic rgb.txt has no envelope,
    so a set loaded from that profile uses the filename stem, version ``0``,
    and author ``-``. Those placeholders are not written back to classic rgb.txt.
    """
    text, origin = _read_source(source, origin)
    resolved = _resolve_input_format(origin, text, fmt)
    if resolved == 'json':
        return SwatchSet.from_json(text)
    return _load_table(text, resolved, origin)


def dump_swatch_set(document: SwatchSet, dest, fmt: str | None = None) -> None:
    """Write ``document`` to a path, '-' (stdout), or a text stream.

    A known destination suffix wins over ``fmt``. ``fmt`` of None writes the
    text summary when the destination is '-' or a stream. Classic rgb.txt
    writes ``R G B``, a blank column, and the name. Chauvet rows are
    ``R G B``, name, hex, and the note when the swatch has one.
    """
    if not isinstance(document, SwatchSet):
        raise SwatchError('can only write a SwatchSet')
    resolved = _resolve_output_format(dest, fmt)
    text = _render(document, resolved)
    if isinstance(dest, (str, Path)):
        path = str(dest)
        if path == '-':
            sys.stdout.write(text)
            return
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        return
    dest.write(text)


def _read_source(source, origin: str | None) -> tuple[str, str | None]:
    if isinstance(source, (str, Path)):
        path = str(source)
        if origin is None:
            origin = path
        if path == '-':
            return sys.stdin.read(), origin
        try:
            with open(path, encoding='utf-8') as handle:
                return handle.read(), origin
        except UnicodeDecodeError as exc:
            raise SwatchError(f'{path} is not a text file') from exc
    return source.read(), origin


def _check_format(fmt: str) -> str:
    if fmt not in SWATCH_FORMATS:
        raise SwatchError(f'unknown format {fmt}')
    return fmt


def _resolve_input_format(origin: str | None, text: str, fmt: str | None) -> str:
    if origin and origin != '-':
        detected = detect_swatch_format(origin)
        if detected:
            return detected
    if fmt:
        return _check_format(fmt)
    return _sniff_format(text)


def _resolve_output_format(dest, fmt: str | None) -> str | None:
    """A format name, or None for the text summary."""
    if isinstance(dest, (str, Path)):
        path = str(dest)
        if path != '-':
            detected = detect_swatch_format(path)
            if detected:
                return detected
            if fmt:
                return _check_format(fmt)
            raise SwatchError(f'cannot tell the format of {path}; pass --format')
    if fmt:
        return _check_format(fmt)
    return None


def _sniff_format(text: str) -> str:
    stripped = text.lstrip('\ufeff \t\r\n')
    if stripped.startswith('{') or stripped.startswith('['):
        return 'json'
    for line in text.splitlines():
        raw = line.strip()
        if not raw:
            continue
        if raw[0] in lcc and _META_RE.match(raw):
            return 'rgbtsv'
        if re.match(r'\d+\s+\d+\s+\d+\b', raw):
            return 'rgbtxt'
    raise SwatchError('cannot tell the color set format; pass --format')


def _load_table(text: str, fmt: str, origin: str | None) -> SwatchSet:
    try:
        rows = read_rgbtxt_datalines_fl(StringIO(text), keep_comments=True)
    except ValueError as exc:
        raise SwatchError(str(exc)) from exc
    meta = {}
    extra = {}
    swatches = []
    for row in rows:
        if isinstance(row, str):
            _take_comment(row, meta, extra)
            continue
        if row[0] is None and not any(str(col).strip() for col in row[1:]):
            continue
        swatches.append(_swatch_from_row(row))
    kwargs = _kwargs_from_header(fmt, meta, extra, origin)
    return SwatchSet(swatches=swatches, **kwargs)


def _take_comment(line: str, meta: dict, extra: dict) -> None:
    match = _META_RE.match(line.strip())
    if not match:
        return
    key, value = match.group(1), match.group(2).strip()
    if key in _COMMENT_ATTR:
        meta[key] = value
    else:
        extra[key] = value


def _kwargs_from_header(fmt: str, meta: dict, extra: dict, origin: str | None) -> dict:
    values = {_COMMENT_ATTR[key]: meta[key] for key in meta}
    if fmt == 'rgbtsv':
        missing = [
            label
            for attr, label in (
                ('name', 'a name'),
                ('version', 'a version'),
                ('author', 'an author'),
            )
            if not values.get(attr)
        ]
        if missing:
            raise SwatchError('color set is missing ' + ', '.join(missing))
    else:
        values.setdefault('name', _default_set_name(origin))
        values.setdefault('version', '0')
        values.setdefault('author', '-')
    values['extra'] = extra
    return values


def _default_set_name(origin: str | None) -> str:
    if not origin or origin == '-':
        return 'untitled'
    stem = Path(origin).stem
    return stem or 'untitled'


def _swatch_from_row(row: tuple) -> RGBSwatch:
    rgb = row[0]
    if rgb is None:
        raise SwatchError('color row has no RGB value')
    if len(row) < 2 or not str(row[1]).strip():
        raise SwatchError('color row has no name')
    name = str(row[1]).strip()
    provisional = RGBSwatch(name, rgb=tuple(rgb))
    note = _note_from_tail(provisional.hex, row[2:], name)
    if note is None:
        return provisional
    return RGBSwatch(name, rgb=provisional.rgb, note=note)


def _note_from_tail(expected_hex: str, tail: tuple, name: str) -> str | None:
    # After the name: optional hex, then xterm/urwid indexes, then a note.
    # All-digit columns after the hex are indexes. They are not stored.
    seen_hex = False
    notes = []
    for field in tail:
        text = str(field).strip()
        if not text:
            continue
        if not seen_hex and _HEX_COL_RE.fullmatch(text):
            if text.upper() != expected_hex:
                raise SwatchError(
                    f'{name} hex {expected_hex} does not match column {text}'
                )
            seen_hex = True
            continue
        if seen_hex and not notes and _INDEX_COL_RE.fullmatch(text):
            continue
        notes.append(text)
    if not notes:
        return None
    return ' '.join(notes)


def _render(document: SwatchSet, fmt: str | None) -> str:
    if fmt is None:
        return render_summary(document)
    if fmt == 'json':
        return document.to_json()
    if fmt == 'rgbtxt':
        return _render_classic(document)
    if fmt == 'rgbtsv':
        return _render_chauvet(document)
    raise SwatchError(f'unknown format {fmt}')


def _render_classic(document: SwatchSet) -> str:
    lines = []
    for swatch in document.swatches:
        red, green, blue = swatch.rgb
        lines.append(f'{red} {green} {blue}\t\t{swatch.name}')
    if not lines:
        return ''
    return '\n'.join(lines) + '\n'


def _render_chauvet(document: SwatchSet) -> str:
    attrs = {
        'version': document.version,
        'author': document.author,
        'name': document.name,
        'description': document.description,
        'base_color': document.base_color,
        'color_space_name': document.color_space_name,
        'id': document.id,
    }
    lines = []
    for key, attr in COMMENT_FIELDS:
        value = attrs[attr]
        if value:
            lines.append(f'; @{key}: {value}')
    for key in sorted(document.extra):
        lines.append(f'; @{key}: {document.extra[key]}')
    lines.append('')
    for swatch in document.swatches:
        red, green, blue = swatch.rgb
        row = f'{red} {green} {blue}\t{swatch.name}\t{swatch.hex}'
        if swatch.note:
            row = f'{row}\t{swatch.note}'
        lines.append(row)
    return '\n'.join(lines) + '\n'
