"""The same checks across many companies, and a ranking of what comes back.

One company answers a question about that company. A sweep answers the one
this tool exists for: across a few hundred filers, which have figures that
changed without an amendment announcing it?

Two decisions shape it.

**A company that cannot be read is not a company that came back clean.** One
bad payload must not end a run of five hundred, so a failure is caught — and
then kept, as its own outcome, counted and listed. Dropping it would shrink the
denominator and make the clean share look better than it is.

**Unannounced revisions rank first.** An amended filing is a company restating
on purpose and saying so. The same figure differing inside an ordinary later
filing is the case nothing announces, so it leads, and within each group the
larger relative change leads.
"""

from __future__ import annotations

import json
import math
import urllib.error
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from .balance import BalanceBreak, find_balance_breaks
from .exceptions import ParseError, ValidationError
from .facts import facts_from_company_concept, facts_from_company_facts
from .report import format_amount
from .restatement import MIN_ABSOLUTE, MIN_RELATIVE, Restatement, find_restatements

__all__ = [
    "CompanyResult",
    "RankedRestatement",
    "SweepReport",
    "check_payload",
    "rank_restatements",
    "render_sweep",
    "sweep",
]

#: What may go wrong with one company without ending the sweep: its payload
#: could not be fetched, or could not be parsed. Deliberately not every
#: ``PlumbError``. A ``ValidationError`` is the caller's mistake, and catching
#: it here reported one bad argument as every company in the run being
#: unreadable. Anything else is a bug and should surface.
RECOVERABLE = (ParseError, OSError, json.JSONDecodeError, urllib.error.URLError)


@dataclass(frozen=True)
class CompanyResult:
    """What one company came back as: findings, clean, or unreadable."""

    label: str
    restatements: tuple[Restatement, ...] = ()
    balance_breaks: tuple[BalanceBreak, ...] = ()
    error: str | None = None

    @property
    def readable(self) -> bool:
        return self.error is None

    @property
    def clean(self) -> bool:
        return self.readable and not self.restatements and not self.balance_breaks


@dataclass(frozen=True)
class RankedRestatement:
    label: str
    restatement: Restatement


@dataclass(frozen=True)
class SweepReport:
    results: tuple[CompanyResult, ...] = field(default_factory=tuple)

    @property
    def read(self) -> int:
        return sum(1 for r in self.results if r.readable)

    @property
    def clean(self) -> int:
        return sum(1 for r in self.results if r.clean)

    @property
    def with_findings(self) -> int:
        return self.read - self.clean

    @property
    def unreadable(self) -> tuple[CompanyResult, ...]:
        return tuple(r for r in self.results if not r.readable)


def check_payload(
    label: str,
    payload: dict[str, Any],
    *,
    min_absolute: float = MIN_ABSOLUTE,
    min_relative: float = MIN_RELATIVE,
) -> CompanyResult:
    """Run both checks on one payload, of either endpoint's shape."""
    facts = (
        facts_from_company_facts(payload)
        if "facts" in payload
        else facts_from_company_concept(payload)
    )
    name = payload.get("entityName")
    return CompanyResult(
        label=f"{name} ({label})" if isinstance(name, str) and name else label,
        restatements=tuple(
            find_restatements(facts, min_absolute=min_absolute, min_relative=min_relative)
        ),
        balance_breaks=tuple(find_balance_breaks(facts)),
    )


def sweep(
    sources: Iterable[tuple[str, Callable[[], dict[str, Any]]]],
    *,
    min_absolute: float = MIN_ABSOLUTE,
    min_relative: float = MIN_RELATIVE,
) -> SweepReport:
    """Check every source, keeping the ones that could not be read.

    Each source is a label and a loader, called here so that a failure to load
    belongs to that company's result rather than to the caller.
    """
    if min_absolute < 0.0 or min_relative < 0.0:
        raise ValidationError("materiality floors must be non-negative")
    results: list[CompanyResult] = []
    for label, load in sources:
        try:
            results.append(
                check_payload(label, load(), min_absolute=min_absolute, min_relative=min_relative)
            )
        except RECOVERABLE as error:
            results.append(CompanyResult(label=label, error=f"{type(error).__name__}: {error}"))
    return SweepReport(results=tuple(results))


def rank_restatements(report: SweepReport) -> list[RankedRestatement]:
    """Every restatement in the sweep, the ones nothing announced first.

    A revision from zero has no finite relative change; it sorts as the
    largest, since a figure appearing where none was reported is not a small
    move.
    """
    ranked = [
        RankedRestatement(label=result.label, restatement=r)
        for result in report.results
        for r in result.restatements
    ]
    ranked.sort(
        key=lambda item: (
            item.restatement.by_amendment,
            -abs(item.restatement.relative_change),
            item.label,
            item.restatement.concept,
            str(item.restatement.period),
        )
    )
    return ranked


def render_sweep(report: SweepReport, *, limit: int | None = None) -> str:
    total = len(report.results)
    lines = [
        f"{total} companies: {report.clean} clean, {report.with_findings} with findings, "
        f"{len(report.unreadable)} unreadable",
    ]
    ranked = rank_restatements(report)
    if ranked:
        shown = ranked if limit is None else ranked[:limit]
        lines += ["", f"{len(ranked)} restatement(s), unannounced first:", ""]
        for item in shown:
            r = item.restatement
            pct = "n/a" if math.isinf(r.relative_change) else f"{r.relative_change:+.1%}"
            route = "amended" if r.by_amendment else "UNANNOUNCED"
            lines.append(
                f"  {route:<11} {pct:>8}  {format_amount(r.original.value):>8} -> "
                f"{format_amount(r.revised.value):<8}  {r.concept} {r.period}  {item.label}"
            )
        if limit is not None and len(ranked) > limit:
            lines.append(f"  ... and {len(ranked) - limit} more")
    breaks = [(result.label, b) for result in report.results for b in result.balance_breaks]
    if breaks:
        lines += ["", f"{len(breaks)} balance-sheet break(s):", ""]
        for label, b in breaks:
            lines.append(
                f"  {format_amount(b.difference):>8}  period {b.period}  {b.form}  {label}"
            )
    if report.unreadable:
        lines += ["", "Could not be read, and so not counted as clean:", ""]
        lines += [f"  {r.label}: {r.error}" for r in report.unreadable]
    return "\n".join(lines)
