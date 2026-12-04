"""Command line: ``ukis fetch``, ``ukis run`` and ``ukis validate``.

Steps are wired in as their tasks land; until then ``run`` and ``validate`` say so and exit 2.
"""

from __future__ import annotations

import argparse
import sys

TIERS = ("open", "full")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ukis", description="UK industrial building stock model (open data)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="download one source into $UKIS_DATA_ROOT/raw")
    fetch.add_argument("source_id", help="a file name under config/sources/, without .toml")

    register = sub.add_parser("register", help="place a manual download into $UKIS_DATA_ROOT/raw")
    register.add_argument("source_id")
    register.add_argument("files", nargs="+")
    register.add_argument("--vintage", help="defaults to the source's vintage, or today")

    run = sub.add_parser("run", help="run one pipeline step for an area")
    run.add_argument("step", help="for example step02")
    run.add_argument("--area", default="pilot")
    run.add_argument("--tier", choices=TIERS, default="open")

    validate = sub.add_parser("validate", help="write the validation report for an area")
    validate.add_argument("--area", default="pilot")
    validate.add_argument("--tier", choices=TIERS, default="open")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "fetch":
        from ukis.manifest import ManualSource, fetch

        try:
            for path in fetch(args.source_id):
                print(path)
        except ManualSource as exc:
            print(exc, file=sys.stderr)
            return 3
        return 0
    if args.command == "register":
        from ukis.manifest import register

        for path in register(args.source_id, args.files, vintage=args.vintage):
            print(path)
        return 0
    print(f"ukis {args.command}: not implemented yet", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
