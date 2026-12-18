"""Single definition for command-line parsing entry point(s):

- The setuptools command script wrapper points directly here, to cli.main()
- The .cli module has its own __main__ directing to main(), so the source can be
  used as executable script directly
- The python module __main__ entry also normally directs here to main()

All of those are invocations to start a program as set by sys.argv, but each
in a different apporach.

Neither of the three paths checks for the actual program name in any way, so the
command can be called anything. The actual cross-platform wrapper script is
managed by setuptools.
"""
from __future__ import annotations

import argparse
import logging
import sys

from .rgbtxt import SWATCH_FORMATS, dump_swatch_set, load_swatch_set
from .swatch import SwatchError, render_summary

__appname__ = "chauvet-tk"
__version__ = "0.0.0-dev"
__description__ = "Chauvet color theme toolkit"
__usage_epilog__ = (
    "JSON is a machine copy. Edit rgb.txt or a Chauvet .rgb.tsv file."
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=__appname__,
        description=__description__,
        epilog=__usage_epilog__,
    )
    parser.add_argument(
        "-V", "--version", action="version", version="%(prog)s " + __version__,
    )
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
        help="rgb.txt, Chauvet .rgb.tsv, .rgb.txt, or .json. '-' reads stdin",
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
    except SwatchError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from exc
    except OSError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from exc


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
    raise SwatchError(f"unknown command {args.command}")


if __name__ == "__main__":
    main()
