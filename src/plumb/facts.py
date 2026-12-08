"""Facts as the SEC reports them, with the filing each one came from.

The unit of this library is not "a company's total assets for 2023". It is
"total assets for 2023, **as stated in this filing**". The distinction is the
whole point: the same period is reported many times, by many filings, and the
numbers do not always agree.

A fact therefore carries its accession number, its form type and its filing
date, and is never collapsed with another fact for the same period. Collapsing
them — taking the latest, or the first, or the one the API happens to list
first — is exactly the step that hides a restatement.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from .exceptions import ParseError

__all__ = [
    "Fact",
    "Period",
    "facts_from_company_concept",
    "facts_from_company_facts",
    "group_by_period",
]


@dataclass(frozen=True, order=True)
class Period:
    """What a fact is about: an instant, or a span of time.

    Balance-sheet concepts are instants (``start`` is ``None``); income and
    cash-flow concepts are durations. A duration and an instant that share an
    end date are different periods and are never compared, because "assets on
    31 December" and "revenue for the year ending 31 December" are different
    claims that happen to end on the same day.
    """

    end: date
    start: date | None = None

    @property
    def is_instant(self) -> bool:
        return self.start is None

    def __str__(self) -> str:
        return str(self.end) if self.start is None else f"{self.start}..{self.end}"


@dataclass(frozen=True)
class Fact:
    """One reported number, and the filing that reported it."""

    concept: str
    unit: str
    period: Period
    value: float
    accession: str
    form: str
    filed: date

    @property
    def amended(self) -> bool:
        """Whether the filing was itself an amendment."""
        return self.form.endswith("/A")


def _as_date(raw: object, field: str) -> date:
    if not isinstance(raw, str):
        raise ParseError(f"{field} must be a string, got {type(raw).__name__}")
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise ParseError(f"{field} is not an ISO date: {raw!r}") from error


def _entry_to_fact(concept: str, unit: str, entry: dict[str, Any]) -> Fact:
    for required in ("end", "val", "accn", "form", "filed"):
        if required not in entry:
            raise ParseError(f"{concept}: entry is missing {required!r}")
    value = entry["val"]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ParseError(f"{concept}: val must be a number, got {value!r}")
    start = entry.get("start")
    return Fact(
        concept=concept,
        unit=unit,
        period=Period(
            end=_as_date(entry["end"], "end"),
            start=_as_date(start, "start") if start is not None else None,
        ),
        value=float(value),
        accession=str(entry["accn"]),
        form=str(entry["form"]),
        filed=_as_date(entry["filed"], "filed"),
    )


def facts_from_company_concept(payload: dict[str, Any]) -> list[Fact]:
    """Parse one ``/api/xbrl/companyconcept`` response.

    Every unit is kept. A company that reports a concept in both USD and shares
    yields facts in both, and the checks never compare across units.
    """
    if "units" not in payload:
        raise ParseError("payload has no 'units' key; is this a companyconcept response?")
    tag = payload.get("tag")
    if not isinstance(tag, str):
        raise ParseError("payload has no 'tag'")
    facts: list[Fact] = []
    for unit, entries in payload["units"].items():
        if not isinstance(entries, list):
            raise ParseError(f"{tag}: units.{unit} is not a list")
        facts.extend(_entry_to_fact(tag, unit, entry) for entry in entries)
    return facts


def facts_from_company_facts(payload: dict[str, Any], taxonomy: str = "us-gaap") -> list[Fact]:
    """Parse one ``/api/xbrl/companyfacts`` response, for a single taxonomy.

    A missing taxonomy is not an error: plenty of filers use only ``dei``, and
    a caller asking for ``us-gaap`` should get an empty list rather than an
    exception it has to special-case.
    """
    if "facts" not in payload:
        raise ParseError("payload has no 'facts' key; is this a companyfacts response?")
    concepts = payload["facts"].get(taxonomy, {})
    facts: list[Fact] = []
    for concept, body in concepts.items():
        units = body.get("units", {})
        for unit, entries in units.items():
            facts.extend(_entry_to_fact(concept, unit, entry) for entry in entries)
    return facts


def group_by_period(facts: list[Fact]) -> dict[tuple[str, str, Period], list[Fact]]:
    """Group facts that make the same claim, so disagreements become visible.

    The key is (concept, unit, period) — everything that must agree. What is
    deliberately *not* in the key is the filing, because facts from different
    filings about the same period are precisely what needs comparing.
    """
    grouped: dict[tuple[str, str, Period], list[Fact]] = {}
    for fact in facts:
        grouped.setdefault((fact.concept, fact.unit, fact.period), []).append(fact)
    for group in grouped.values():
        group.sort(key=lambda f: (f.filed, f.accession))
    return grouped
