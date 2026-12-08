"""A number the company reported twice, differently.

The SEC's XBRL API keeps every instance of every fact, tagged with the filing
that reported it. So a restatement is not something to infer from prose: it is
two entries with the same concept, the same unit and the same period, carrying
different values.

Most such disagreements are noise — a rounding change, a reclassification of a
few thousand dollars. The materiality rule below exists to separate those from
the ones worth reading, and its two halves are deliberate:

* a **relative** floor alone would flag a $40 move on a $1,000 balance,
* an **absolute** floor alone would flag a $2m move on a $900bn balance sheet.

A disagreement has to clear both. The defaults are stated here rather than
buried, because they are a judgement and a caller may reasonably disagree.
"""

from __future__ import annotations

from dataclasses import dataclass

from .exceptions import ValidationError
from .facts import Fact, Period, group_by_period

__all__ = [
    "MIN_ABSOLUTE",
    "MIN_RELATIVE",
    "Restatement",
    "find_restatements",
    "is_material",
]

#: Smallest absolute change worth reporting, in the fact's own unit.
MIN_ABSOLUTE = 1_000_000.0

#: Smallest change as a fraction of the originally reported figure.
MIN_RELATIVE = 0.005


def is_material(
    original: float,
    revised: float,
    *,
    min_absolute: float = MIN_ABSOLUTE,
    min_relative: float = MIN_RELATIVE,
) -> bool:
    """Whether a revision clears both floors.

    A revision from exactly zero is material whenever it clears the absolute
    floor: there is no meaningful relative change from nothing, and treating
    the relative test as failed would silently drop every figure that appeared
    where none was reported before.
    """
    if min_absolute < 0.0 or min_relative < 0.0:
        raise ValidationError("materiality floors must be non-negative")
    absolute = abs(revised - original)
    if absolute < min_absolute:
        return False
    if original == 0.0:
        return True
    return absolute / abs(original) >= min_relative


@dataclass(frozen=True)
class Restatement:
    """One figure, reported one way and later another."""

    concept: str
    unit: str
    period: Period
    original: Fact
    revised: Fact

    @property
    def change(self) -> float:
        return self.revised.value - self.original.value

    @property
    def relative_change(self) -> float:
        """Signed change as a fraction of the original, or ``inf`` from zero."""
        if self.original.value == 0.0:
            return float("inf") if self.change != 0.0 else 0.0
        return self.change / abs(self.original.value)

    @property
    def direction(self) -> str:
        return "up" if self.change > 0.0 else "down"

    @property
    def by_amendment(self) -> bool:
        """Whether the revision arrived in an amended filing rather than a later one.

        An amendment is a company restating on purpose. The same figure quietly
        changing inside an ordinary subsequent filing is the more interesting
        case, because nothing announces it.
        """
        return self.revised.amended


def find_restatements(
    facts: list[Fact],
    *,
    min_absolute: float = MIN_ABSOLUTE,
    min_relative: float = MIN_RELATIVE,
) -> list[Restatement]:
    """Every material disagreement, oldest filing first.

    Each group is compared against its own earliest filing rather than
    pairwise, so a figure revised twice yields two restatements measured from
    where it started, not one from each neighbour. Chaining the comparisons
    would report a figure that went 100 to 50 to 100 as two large moves and
    leave the reader to notice it ended where it began.
    """
    found: list[Restatement] = []
    for (concept, unit, period), group in group_by_period(facts).items():
        if len(group) < 2:
            continue
        original = group[0]
        for later in group[1:]:
            if later.accession == original.accession:
                continue
            if not is_material(
                original.value,
                later.value,
                min_absolute=min_absolute,
                min_relative=min_relative,
            ):
                continue
            found.append(
                Restatement(
                    concept=concept,
                    unit=unit,
                    period=period,
                    original=original,
                    revised=later,
                )
            )
    found.sort(key=lambda r: (r.revised.filed, r.concept, str(r.period)))
    return found
