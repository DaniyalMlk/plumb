"""The ``plumb`` command.

Two ways in: a CIK, fetched from the SEC, or a file already on disk. The file
route exists so that the checks can be run, tested and demonstrated without a
network, and so that a result can be reproduced from a saved payload long after
the filing it describes has been amended again.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .balance import find_balance_breaks
from .client import SecClient
from .exceptions import ParseError, PlumbError
from .facts import Fact, facts_from_company_concept, facts_from_company_facts
from .report import render_balance_breaks, render_restatements
from .restatement import MIN_ABSOLUTE, MIN_RELATIVE, find_restatements
from .sweep import rank_restatements, render_sweep, sweep

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="plumb",
        description="Check whether a company's reported numbers agree with each other.",
    )
    parser.add_argument("--version", action="version", version=f"plumb {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    for name, summary in (
        ("restatements", "figures reported one way and later another"),
        ("balance", "filings where assets do not equal liabilities plus equity"),
        ("check", "both checks"),
    ):
        cmd = sub.add_parser(name, help=summary, description=summary.capitalize() + ".")
        source = cmd.add_mutually_exclusive_group(required=True)
        source.add_argument("--cik", type=int, help="SEC central index key, fetched live")
        source.add_argument("--file", type=Path, help="a saved companyfacts or companyconcept JSON")
        cmd.add_argument(
            "--user-agent",
            default=os.environ.get("PLUMB_USER_AGENT"),
            help="contact string the SEC requires; defaults to $PLUMB_USER_AGENT",
        )
        cmd.add_argument("--limit", type=int, default=None, help="show at most this many findings")
        cmd.add_argument("--json", action="store_true", help="machine-readable output")
        if name != "balance":
            cmd.add_argument(
                "--min-absolute",
                type=float,
                default=MIN_ABSOLUTE,
                help="smallest absolute change to report (default: %(default)s)",
            )
            cmd.add_argument(
                "--min-relative",
                type=float,
                default=MIN_RELATIVE,
                help="smallest change as a fraction of the original (default: %(default)s)",
            )
    summary = "both checks across many companies, ranked"
    many = sub.add_parser("sweep", help=summary, description=summary.capitalize() + ".")
    source = many.add_mutually_exclusive_group(required=True)
    source.add_argument("--dir", type=Path, help="a directory of saved JSON payloads")
    source.add_argument("--ciks", type=Path, help="a file of CIKs to fetch, one per line")
    many.add_argument(
        "--user-agent",
        default=os.environ.get("PLUMB_USER_AGENT"),
        help="contact string the SEC requires; defaults to $PLUMB_USER_AGENT",
    )
    many.add_argument("--limit", type=int, default=None, help="show at most this many findings")
    many.add_argument("--json", action="store_true", help="machine-readable output")
    many.add_argument("--min-absolute", type=float, default=MIN_ABSOLUTE)
    many.add_argument("--min-relative", type=float, default=MIN_RELATIVE)
    return parser


def _sources(args: argparse.Namespace) -> list[tuple[str, Callable[[], dict[str, Any]]]]:
    """A label and a loader per company; loading happens inside the sweep."""
    if args.dir is not None:
        if not args.dir.is_dir():
            raise PlumbError(f"{args.dir} is not a directory")
        paths = sorted(args.dir.glob("*.json"))
        if not paths:
            raise PlumbError(f"{args.dir} holds no .json payloads")

        def from_file(path: Path) -> Callable[[], dict[str, Any]]:
            def load() -> dict[str, Any]:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(payload, dict):
                    raise ParseError("payload is not a JSON object")
                return payload

            return load

        return [(path.stem, from_file(path)) for path in paths]

    if not args.user_agent:
        raise PlumbError(
            "fetching from the SEC needs --user-agent or $PLUMB_USER_AGENT, "
            "naming a contact address"
        )
    lines = [ln.strip() for ln in args.ciks.read_text(encoding="utf-8").splitlines()]
    wanted = [ln for ln in lines if ln and not ln.startswith("#")]
    if not wanted:
        raise PlumbError(f"{args.ciks} lists no CIKs")
    for entry in wanted:
        if not entry.isdigit():
            raise PlumbError(f"{args.ciks}: {entry!r} is not a CIK")
    client = SecClient(args.user_agent)

    def from_sec(cik: int) -> Callable[[], dict[str, Any]]:
        return lambda: client.company_facts(cik)

    return [(f"CIK {int(entry)}", from_sec(int(entry))) for entry in wanted]


def _sweep(args: argparse.Namespace) -> int:
    """0 when every company is clean, 1 on findings, 2 when any could not be read.

    Unreadable outranks clean but not findings: a run with findings has
    something to act on either way, while a run with no findings and an
    unreadable company has not established that anything is clean.
    """
    report = sweep(_sources(args), min_absolute=args.min_absolute, min_relative=args.min_relative)
    if args.json:
        ranked = rank_restatements(report)
        out = {
            "companies": len(report.results),
            "clean": report.clean,
            "with_findings": report.with_findings,
            "unreadable": [{"label": r.label, "error": r.error} for r in report.unreadable],
            "restatements": [
                {
                    "label": item.label,
                    "concept": item.restatement.concept,
                    "period": str(item.restatement.period),
                    "original": item.restatement.original.value,
                    "revised": item.restatement.revised.value,
                    "change": item.restatement.change,
                    "by_amendment": item.restatement.by_amendment,
                }
                for item in (ranked if args.limit is None else ranked[: args.limit])
            ],
        }
        print(json.dumps(out, indent=2, allow_nan=False))
    else:
        print(render_sweep(report, limit=args.limit))
    if report.with_findings:
        return 1
    return 2 if report.unreadable else 0


def _load(args: argparse.Namespace) -> list[Fact]:
    payload: dict[str, Any]
    if args.file is not None:
        payload = json.loads(args.file.read_text(encoding="utf-8"))
    else:
        if not args.user_agent:
            raise PlumbError(
                "fetching from the SEC needs --user-agent or $PLUMB_USER_AGENT, "
                "naming a contact address"
            )
        payload = SecClient(args.user_agent).company_facts(args.cik)
    if "facts" in payload:
        return facts_from_company_facts(payload)
    return facts_from_company_concept(payload)


def _restatements_json(facts: list[Fact], args: argparse.Namespace) -> list[dict[str, Any]]:
    found = find_restatements(facts, min_absolute=args.min_absolute, min_relative=args.min_relative)
    return [
        {
            "concept": r.concept,
            "unit": r.unit,
            "period": str(r.period),
            "original": r.original.value,
            "original_form": r.original.form,
            "original_filed": str(r.original.filed),
            "revised": r.revised.value,
            "revised_form": r.revised.form,
            "revised_filed": str(r.revised.filed),
            "change": r.change,
            "by_amendment": r.by_amendment,
        }
        for r in found
    ]


def _balance_json(facts: list[Fact]) -> list[dict[str, Any]]:
    return [
        {
            "period": str(b.period),
            "accession": b.accession,
            "form": b.form,
            "assets": b.assets,
            "equities_and_liabilities": b.equities_and_liabilities,
            "difference": b.difference,
        }
        for b in find_balance_breaks(facts)
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command. Returns 0 when clean, 1 on findings, 2 on an error."""
    args = build_parser().parse_args(argv)
    try:
        if args.command == "sweep":
            return _sweep(args)
        facts = _load(args)
        want_restatements = args.command in ("restatements", "check")
        want_balance = args.command in ("balance", "check")

        if args.json:
            out: dict[str, Any] = {}
            if want_restatements:
                out["restatements"] = _restatements_json(facts, args)
            if want_balance:
                out["balance_breaks"] = _balance_json(facts)
            print(json.dumps(out, indent=2, allow_nan=False))
            return 1 if any(out.values()) else 0

        findings = 0
        sections: list[str] = []
        if want_restatements:
            found = find_restatements(
                facts, min_absolute=args.min_absolute, min_relative=args.min_relative
            )
            findings += len(found)
            sections.append(render_restatements(found, limit=args.limit))
        if want_balance:
            breaks = find_balance_breaks(facts)
            findings += len(breaks)
            sections.append(render_balance_breaks(breaks, limit=args.limit))
        print("\n\n".join(sections))
        return 1 if findings else 0
    except (PlumbError, OSError, json.JSONDecodeError) as error:
        print(f"plumb: {error}", file=sys.stderr)
        return 2
