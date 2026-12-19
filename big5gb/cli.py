"""Command-line interface for the Big5 <-> GB2312 converter."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .codec import BIG5_TO_GB, GB_TO_BIG5
from .fsops import ConvertStats, Logger, convert_tree
from .tables import ConversionTables, TableError

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_ERROR = 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="convert.py",
        description="Convert Chinese text between Big5 and GB2312 encodings "
                    "using the Firebird BBS mapping tables.",
        epilog=(
            "examples:\n"
            "  convert.py -d big5-to-gb ./big5_dir ./gb_dir\n"
            "  convert.py -d gb-to-big5 -t ./etc input.txt output.txt\n"
            "  BIG5GB_TABLE_DIR=/path/to/etc convert.py src dst\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-d", "--direction",
        choices=(BIG5_TO_GB, GB_TO_BIG5),
        default=BIG5_TO_GB,
        help="conversion direction (default: %(default)s)",
    )
    parser.add_argument(
        "-t", "--table-dir",
        metavar="DIR",
        help="directory containing b2g_table and g2b_table",
    )
    parser.add_argument(
        "-l", "--log",
        default="convert.log",
        metavar="FILE",
        help="log file path (default: %(default)s)",
    )
    parser.add_argument(
        "--convert-binary",
        action="store_true",
        help="also convert files detected as binary (default: copy unchanged)",
    )
    parser.add_argument(
        "-f", "--force",
        action="store_true",
        help="overwrite destination files (default: refuse for single files)",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="do not echo log lines to the console",
    )
    parser.add_argument(
        "-V", "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument("source", help="source file or directory")
    parser.add_argument("destination", help="destination file or directory")
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        tables = ConversionTables.load(args.table_dir)
    except TableError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    stats = ConvertStats()
    try:
        with Logger(args.log, quiet=args.quiet) as logger:
            logger.log(f"Starting conversion: {args.source} -> {args.destination} "
                       f"[{args.direction}]")
            try:
                convert_tree(
                    args.source,
                    args.destination,
                    tables,
                    args.direction,
                    logger,
                    stats,
                    convert_binary=args.convert_binary,
                    overwrite=args.force,
                )
            except (OSError, ValueError) as exc:
                logger.log(f"[ERROR] {exc}")
                stats.errors += 1
            logger.log(
                f"Finished: {stats.files_converted} converted, "
                f"{stats.files_copied} copied, {stats.files_skipped} skipped, "
                f"{stats.errors} errors"
            )
    except OSError as exc:
        print(f"error: cannot write log file {args.log}: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if not args.quiet:
        print(f"Log written to {Path(args.log).resolve()}")
    return EXIT_ERROR if stats.errors else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Console entry point; safe to call from Python code."""
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
