"""Does the balance sheet balance?

Assets must equal liabilities plus equity. US GAAP filers tag the right-hand
side as a single concept, ``LiabilitiesAndStockholdersEquity``, so the check is
a comparison of two reported numbers rather than a reconstruction.

**The comparison is made inside one filing.** Taking assets from the latest
filing that mentions the period and the other side from whichever filing
happens to be first in the list would compare across a restatement, and report
a break that no filing ever contained. Each accession is checked against
itself, which is the only form of the question a filer could have got wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

from .exceptions import ValidationError
from .facts import Fact, Period

__all__ = [
    "ASSETS",
    "EQUITIES_AND_LIABILITIES",
    "TOLERANCE",
    "BalanceBreak",
    "find_balance_breaks",
]

ASSETS = "Assets"
EQUITIES_AND_LIABILITIES = "LiabilitiesAndStockholdersEquity"

#: Relative tolerance on the identity. XBRL values are reported in whole units
#: and the two sides are compared as reported, with no arithmetic between them,
#: so there is no rounding to forgive: this exists only to absorb
#: floating-point noise. At 1e-12 it is under one dollar on any balance sheet
#: below a trillion, so a one-dollar break is still a break. A looser value
#: silently forgives real ones: 1e-9 lets $300 through on a $300bn total.
TOLERANCE = 1e-12


@dataclass(frozen=True)
class BalanceBreak:
    """One filing in which the two sides of the balance sheet disagree."""

    period: Period
    accession: str
    form: str
    assets: float
    equities_and_liabilities: float
    unit: str

    @property
    def difference(self) -> float:
        return self.assets - self.equities_and_liabilities

    @property
    def relative_difference(self) -> float:
        if self.equities_and_liabilities == 0.0:
            return float("inf") if self.difference != 0.0 else 0.0
        return self.difference / abs(self.equities_and_liabilities)


def find_balance_breaks(facts: list[Fact], *, tolerance: float = TOLERANCE) -> list[BalanceBreak]:
    """Every (filing, period) where assets do not equal liabilities plus equity.

    Periods the filing reports only one side of are skipped rather than
    reported: a filer is not required to tag both, and a missing counterpart is
    an absence of evidence, not a break.
    """
    if tolerance < 0.0:
        raise ValidationError("tolerance must be non-negative")

    sides: dict[tuple[str, str, Period], dict[str, Fact]] = {}
    for fact in facts:
        if fact.concept not in (ASSETS, EQUITIES_AND_LIABILITIES):
            continue
        if not fact.period.is_instant:
            continue
        key = (fact.accession, fact.unit, fact.period)
        sides.setdefault(key, {})[fact.concept] = fact

    breaks: list[BalanceBreak] = []
    for (accession, unit, period), pair in sides.items():
        left = pair.get(ASSETS)
        right = pair.get(EQUITIES_AND_LIABILITIES)
        if left is None or right is None:
            continue
        scale = max(abs(left.value), abs(right.value))
        if abs(left.value - right.value) <= tolerance * max(scale, 1.0):
            continue
        breaks.append(
            BalanceBreak(
                period=period,
                accession=accession,
                form=left.form,
                assets=left.value,
                equities_and_liabilities=right.value,
                unit=unit,
            )
        )
    breaks.sort(key=lambda b: (str(b.period), b.accession))
    return breaks
