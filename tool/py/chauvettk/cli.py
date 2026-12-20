"""Single definition for command-line parsing entry point(s)."""
from __future__ import annotations

import argparse
import json
import logging
import re
import subprocess
import sys
from pathlib import Path

from . import __version__
from .audit import (
    audit_swatch_set,
    build_ramp_swatch_set,
    parse_hex_rgb,
    render_audit_table,
    resolve_background,
)
from .chart import CHART_METRICS, rasterize_svg_to_png, render_svg_chart
from .desktop import (
    DESKTOP_TARGETS,
    export_desktop_bundle,
    export_desktop_dual_bundle,
    render_desktop_target,
)
from .export import render_css_theme_bundle, render_web_manifest_json
from .rgbtxt import SWATCH_FORMATS, dump_swatch_set, load_swatch_set
from .swatch import SwatchError, render_summary
from .theme import (
    POLARITIES,
    load_theme,
    render_theme_summary,
    validate_theme,
)
from .wallpaper import (
    WALLPAPER_PROFILES,
    WALLPAPER_STYLES,
    WALLPAPER_TINTS,
    grade_wallpaper_image,
    parse_size,
    render_wallpaper_svg,
)

__appname__ = "chauvet-tk"
__description__ = "Chauvet color theme toolkit"
__usage_epilog__ = (
    "JSON is a machine copy. Edit rgb.txt or a Chauvet .rgb.tsv file."
)

_HEX_SEED_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")


def _format_version() -> str:
    if "dev" in __version__:
        repo_root = Path(__file__).resolve().parents[3]
        if (repo_root / ".git").exists() and (repo_root / "pyproject.toml").exists():
            try:
                proc = subprocess.run(
                    ["git", "-C", str(repo_root), "describe", "--tags", "--dirty", "--always"],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                desc = proc.stdout.strip()
                if desc:
                    return f"{__appname__} {__version__} ({desc})"
            except (OSError, subprocess.SubprocessError):
                pass
    return f"{__appname__} {__version__}"


class _VersionAction(argparse.Action):
    def __init__(self, option_strings, dest=argparse.SUPPRESS, default=argparse.SUPPRESS, help="show program's version number and exit"):
        super().__init__(option_strings=option_strings, dest=dest, default=default, nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        sys.stdout.write(_format_version() + "\n")
        parser.exit()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=__appname__,
        description=__description__,
        epilog=__usage_epilog__,
    )
    parser.add_argument("-V", "--version", action=_VersionAction)
    parser.add_argument(
        "-q", "--quiet", action="store_true",
        help="set output threshold warning and above",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="set output threshold info and above",
    )
    parser.add_argument(
        "-vv", "--debug", action="store_true",
        help="set output threshold to lowest level",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser("show", help="print the names and colors in a set")
    show.add_argument(
        "file",
        help="palette file (.rgb.tsv, rgb.txt, .json, .gpl, .gpa, .ase, .xdef, .css) or '-' for stdin",
    )
    _add_format(
        show,
        "How to read '-' or a filename without a known suffix. A known suffix wins.",
    )

    convert = sub.add_parser(
        "convert",
        help="read a color set and write it in another format",
    )
    convert.add_argument("infile")
    convert.add_argument("outfile", help="'-' writes to stdout")
    _add_format(
        convert,
        "How to write '-' or a filename without a known suffix. "
        "A known suffix wins. Without this flag, '-' prints the text summary.",
    )

    chart = sub.add_parser("chart", help="render a deterministic SVG swatch chart")
    chart.add_argument("infile", help="input palette file or '-'")
    chart.add_argument("outfile", help="output SVG path or '-' for stdout")
    chart.add_argument("--format", choices=SWATCH_FORMATS, help="input format override")
    chart.add_argument("--cols", type=int, help="number of swatch columns")
    chart.add_argument("--swatch-size", type=int, default=150, help="swatch tile size in px")
    chart.add_argument(
        "--metrics",
        default="rgbhex,oklch",
        help=f"comma-separated metrics ({', '.join(CHART_METRICS)})",
    )
    chart.add_argument("--title", help="override chart title")
    chart.add_argument("--png", help="optional PNG output path via rsvg-convert/inkscape/convert")

    audit = sub.add_parser("audit", help="audit swatches for Lab/OKLCH and WCAG contrast")
    audit.add_argument("infile", help="input palette file or '-'")
    _add_format(audit, "input format override")
    audit.add_argument(
        "--bg",
        action="append",
        dest="backgrounds",
        help="background hex (#1E2B2E) or swatch name in infile (repeatable)",
    )
    audit.add_argument("--json", action="store_true", help="emit JSON report")

    ramp = sub.add_parser("ramp", help="generate an OKLCH lightness ramp around a seed color")
    ramp.add_argument("seed", help="6-digit hex (#4BBC97) or palette file path")
    ramp.add_argument("--swatch", help="swatch name when seed is a palette file (default: first)")
    ramp.add_argument("--steps", type=int, default=9, help="number of ramp steps (default: 9)")
    ramp.add_argument("--lmin", type=float, default=0.14, help="minimum OKLCH lightness (default: 0.14)")
    ramp.add_argument("--lmax", type=float, default=0.96, help="maximum OKLCH lightness (default: 0.96)")
    ramp.add_argument("--chroma", type=float, default=1.0, help="chroma multiplier (default: 1.0)")
    ramp.add_argument("--name", help="output SwatchSet name")
    ramp.add_argument("-o", "--output", default="-", help="output path or '-' for stdout")
    _add_format(ramp, "output format (default: text summary on '-')")

    theme = sub.add_parser("theme", help="inspect, validate, or export two-layer semantic themes")
    theme_sub = theme.add_subparsers(dest="theme_command", required=True)

    t_show = theme_sub.add_parser("show", help="print semantic tokens and paper contrast")
    t_show.add_argument("file", help="path to theme-*.srgb.yaml")
    t_show.add_argument(
        "--polarity",
        choices=(*POLARITIES, "both"),
        default="both",
        help="polarity to display (default: both)",
    )
    t_show.add_argument("--json", action="store_true", help="emit JSON object")

    t_val = theme_sub.add_parser("validate", help="validate theme schema, palette link, and contrast")
    t_val.add_argument("files", nargs="+", help="one or more theme-*.srgb.yaml files")
    t_val.add_argument(
        "--min-contrast",
        type=float,
        default=4.5,
        help="minimum WCAG contrast ratio for fg and fg.strong vs paper (default: 4.5)",
    )
    t_val.add_argument(
        "--no-palette-check",
        action="store_true",
        help="skip checking metadata.palette file existence/load",
    )

    t_conv = theme_sub.add_parser("convert", help="export one theme polarity to a swatch format")
    t_conv.add_argument("infile", help="path to theme-*.srgb.yaml")
    t_conv.add_argument("outfile", help="output path or '-' for stdout")
    t_conv.add_argument("--polarity", choices=POLARITIES, required=True, help="polarity to export")
    _add_format(t_conv, "output format (default: text summary on '-')")

    export = sub.add_parser("export", help="export multi-theme bundles for web UIs")
    export_sub = export.add_subparsers(dest="export_command", required=True)

    e_css = export_sub.add_parser("css", help="generate [data-palette] CSS custom properties")
    e_css.add_argument("files", nargs="+", help="one or more theme-*.srgb.yaml files")
    e_css.add_argument("-o", "--output", default="-", help="output CSS path or '-' for stdout")

    e_json = export_sub.add_parser("json", help="generate web theme + realm-accent JSON manifest")
    e_json.add_argument("files", nargs="+", help="one or more theme-*.srgb.yaml files")
    e_json.add_argument("-o", "--output", default="-", help="output JSON path or '-' for stdout")

    e_desk = export_sub.add_parser(
        "desktop",
        help="generate desktop configs (Xresources, i3wm, dmenu, tmux, pywal, conky, shell, rofi, vim)",
    )
    e_desk.add_argument("file", help="path to theme-*.srgb.yaml")
    e_desk.add_argument(
        "-o",
        "--output",
        default="-",
        help="output directory (bundle) or file/'-' (with --target)",
    )
    e_desk.add_argument(
        "--polarity",
        choices=(*POLARITIES, "both"),
        help="override theme defaultPolarity, or 'both' to write dark/ + light/ + default symlink",
    )
    e_desk.add_argument(
        "--target",
        choices=DESKTOP_TARGETS,
        help="render a single target instead of writing the full bundle directory",
    )

    wallpaper = sub.add_parser(
        "wallpaper",
        help="render a deterministic smooth SVG wallpaper from a semantic theme",
    )
    wallpaper.add_argument("infile", help="path to theme-*.srgb.yaml")
    wallpaper.add_argument("outfile", help="output SVG path or '-' for stdout")
    wallpaper.add_argument(
        "--polarity",
        choices=POLARITIES,
        help="override theme defaultPolarity",
    )
    wallpaper.add_argument(
        "--style",
        choices=WALLPAPER_STYLES,
        default="waves",
        help=f"wallpaper style (default: waves; choices: {', '.join(WALLPAPER_STYLES)})",
    )
    wallpaper.add_argument(
        "--size",
        default="1920x1080",
        help="canvas dimensions WxH (default: 1920x1080)",
    )
    wallpaper.add_argument(
        "--png",
        help="optional PNG output path via rsvg-convert/inkscape/convert",
    )
    wallpaper.add_argument(
        "--image",
        help="local source photograph to grade into the theme OKLCH LUT (writes raster to outfile)",
    )
    wallpaper.add_argument(
        "--profile",
        choices=WALLPAPER_PROFILES,
        default="root",
        help=(
            "tonal grading profile for --image mode: 'root' (minimal filtering, full depth) "
            "or 'backdrop' (flattened for direct unshaded text); default: root"
        ),
    )
    wallpaper.add_argument(
        "--contrast",
        type=float,
        default=None,
        help="override tonal contrast range 0.1..1.0 for --image mode (defaults: 0.90 root, 0.65 backdrop)",
    )
    wallpaper.add_argument(
        "--tint",
        choices=WALLPAPER_TINTS,
        default="neutral",
        help="highlight/midtone tint for --image mode (default: neutral)",
    )
    wallpaper.add_argument(
        "--invert",
        action="store_true",
        help="reverse LUT luminance mapping in --image mode",
    )

    return parser.parse_args(argv)


def _add_format(parser: argparse.ArgumentParser, help_text: str) -> None:
    parser.add_argument("--format", choices=SWATCH_FORMATS, help=help_text)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    if args.debug:
        level = logging.DEBUG
    elif args.verbose:
        level = logging.INFO
    else:
        level = logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    try:
        _dispatch(args)
    except (SwatchError, ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from exc


def _resolve_ramp_seed(args: argparse.Namespace) -> tuple[str, tuple[int, int, int]]:
    seed_arg = args.seed.strip()
    if _HEX_SEED_RE.fullmatch(seed_arg):
        rgb = parse_hex_rgb(seed_arg)
        base_name = args.name or f"Color_{seed_arg.lstrip('#').upper()}"
        return base_name, rgb

    document = load_swatch_set(seed_arg)
    if not document.swatches:
        raise SwatchError(f"{seed_arg} has no swatches")
    if args.swatch:
        by_name = {sw.name: sw for sw in document.swatches}
        if args.swatch not in by_name:
            raise SwatchError(f"swatch {args.swatch!r} not found in {seed_arg}")
        sw = by_name[args.swatch]
    else:
        sw = document.swatches[0]
    return sw.name, sw.rgb


def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "show":
        # --format here is the reader override. show itself always prints text.
        document = load_swatch_set(args.file, fmt=args.format)
        sys.stdout.write(render_summary(document))
        return
    if args.command == "convert":
        # --format is the output format. Do not use it to parse the input.
        document = load_swatch_set(args.infile)
        dump_swatch_set(document, args.outfile, fmt=args.format)
        return
    if args.command == "chart":
        document = load_swatch_set(args.infile, fmt=args.format)
        metrics = tuple(m.strip() for m in args.metrics.split(",") if m.strip())
        svg = render_svg_chart(
            document,
            cols=args.cols,
            swatch_size=args.swatch_size,
            metrics=metrics,
            title=args.title,
        )
        if args.outfile == "-":
            if args.png:
                raise SwatchError("--png requires an SVG file path (cannot combine with '-')")
            sys.stdout.write(svg)
        else:
            svg_path = Path(args.outfile)
            svg_path.parent.mkdir(parents=True, exist_ok=True)
            svg_path.write_text(svg, encoding="utf-8")
            if args.png:
                png_path = Path(args.png)
                png_path.parent.mkdir(parents=True, exist_ok=True)
                rasterize_svg_to_png(svg_path, png_path)
        return
    if args.command == "audit":
        document = load_swatch_set(args.infile, fmt=args.format)
        bgs = None
        if args.backgrounds:
            bgs = [resolve_background(spec, document) for spec in args.backgrounds]
        report = audit_swatch_set(document, backgrounds=bgs)
        if args.json:
            sys.stdout.write(json.dumps(report, indent=2) + "\n")
        else:
            sys.stdout.write(render_audit_table(report))
        return
    if args.command == "ramp":
        seed_name, seed_rgb = _resolve_ramp_seed(args)
        ramp_doc = build_ramp_swatch_set(
            seed_rgb,
            seed_name=seed_name,
            steps=args.steps,
            l_min=args.lmin,
            l_max=args.lmax,
            chroma_scale=args.chroma,
            set_name=args.name,
        )
        dump_swatch_set(ramp_doc, args.output, fmt=args.format)
        return
    if args.command == "theme":
        _dispatch_theme(args)
        return
    if args.command == "export":
        _dispatch_export(args)
        return
    if args.command == "wallpaper":
        theme_obj = load_theme(args.infile)
        width, height = parse_size(args.size)
        if args.image:
            if args.outfile == "-":
                raise SwatchError(
                    "--image requires an output file path (cannot combine with '-')"
                )
            if args.png:
                raise SwatchError(
                    "--png cannot be combined with --image (pass the PNG path as outfile)"
                )
            grade_wallpaper_image(
                theme_obj,
                Path(args.image),
                Path(args.outfile),
                polarity=args.polarity,
                width=width,
                height=height,
                profile=args.profile,
                contrast=args.contrast,
                tint=args.tint,
                invert=args.invert,
            )
            return
        svg = render_wallpaper_svg(
            theme_obj,
            polarity=args.polarity,
            style=args.style,
            width=width,
            height=height,
        )
        if args.outfile == "-":
            if args.png:
                raise SwatchError("--png requires an SVG file path (cannot combine with '-')")
            sys.stdout.write(svg)
        else:
            svg_path = Path(args.outfile)
            svg_path.parent.mkdir(parents=True, exist_ok=True)
            svg_path.write_text(svg, encoding="utf-8", newline="\n")
            if args.png:
                png_path = Path(args.png)
                png_path.parent.mkdir(parents=True, exist_ok=True)
                rasterize_svg_to_png(svg_path, png_path)
        return
    raise SwatchError(f"unknown command {args.command}")


def _dispatch_theme(args: argparse.Namespace) -> None:
    if args.theme_command == "show":
        theme_obj = load_theme(args.file)
        if args.json:
            payload = theme_obj.to_dict()
            if args.polarity == "light":
                payload.pop("dark", None)
            elif args.polarity == "dark":
                payload.pop("light", None)
            sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        else:
            sys.stdout.write(render_theme_summary(theme_obj, polarity=args.polarity))
        return
    if args.theme_command == "validate":
        all_errors: list[str] = []
        for path in args.files:
            theme_obj = load_theme(path)
            errs = validate_theme(
                theme_obj,
                check_palette=not args.no_palette_check,
                min_fg_contrast=args.min_contrast,
            )
            if errs:
                all_errors.extend(errs)
            else:
                sys.stdout.write(f"OK: {path} ({theme_obj.id})\n")
        if all_errors:
            raise SwatchError("\n".join(all_errors))
        return
    if args.theme_command == "convert":
        theme_obj = load_theme(args.infile)
        pal = theme_obj.palette(args.polarity)
        swatches = pal.to_swatch_set(
            name=f"{theme_obj.name} ({args.polarity})",
            version=theme_obj.version,
            author=theme_obj.author,
            description=theme_obj.description,
        )
        dump_swatch_set(swatches, args.outfile, fmt=args.format)
        return
    raise SwatchError(f"unknown theme command {args.theme_command}")


def _dispatch_export(args: argparse.Namespace) -> None:
    if args.export_command == "desktop":
        theme_obj = load_theme(args.file)
        if args.polarity == "both":
            if args.target:
                raise SwatchError("--polarity both cannot be combined with --target")
            if args.output == "-":
                raise SwatchError("export desktop bundle requires -o <directory> (or pass --target)")
            written = export_desktop_dual_bundle(theme_obj, Path(args.output))
            for path in written:
                sys.stdout.write(f"{path}\n")
            return
        if args.target:
            payload = render_desktop_target(
                theme_obj,
                args.target,
                polarity=args.polarity,
            )
            if args.output == "-":
                sys.stdout.write(payload)
                return
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(payload, encoding="utf-8", newline="\n")
            return
        if args.output == "-":
            raise SwatchError("export desktop bundle requires -o <directory> (or pass --target)")
        written = export_desktop_bundle(
            theme_obj,
            Path(args.output),
            polarity=args.polarity,
        )
        for path in written:
            sys.stdout.write(f"{path}\n")
        return

    themes = [load_theme(path) for path in args.files]
    if args.export_command == "css":
        payload = render_css_theme_bundle(themes)
    elif args.export_command == "json":
        payload = render_web_manifest_json(themes)
    else:
        raise SwatchError(f"unknown export command {args.export_command}")

    if args.output == "-":
        sys.stdout.write(payload)
        return
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    main()
