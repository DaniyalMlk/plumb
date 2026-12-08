"""Rendering findings for a reader who has to decide whether to look further.

Amounts are rendered in the unit's own scale, because a restatement of
$3,401,000,000 is read instantly as "3.4 billion" and slowly as a row of
digits. The exact figure is kept alongside, since a reader checking the filing
needs the number the filing contains.
"""

from __future__ import annotations

from .balance import BalanceBreak
from .restatement import Restatement

__all__ = ["format_amount", "render_balance_breaks", "render_restatements"]

_SCALES = ((1e12, "tn"), (1e9, "bn"), (1e6, "m"), (1e3, "k"))


def format_amount(value: float) -> str:
    """A signed amount at human scale, to three significant figures."""
    magnitude = abs(value)
    for size, suffix in _SCALES:
        if magnitude >= size:
            return f"{value / size:,.3g}{suffix}"
    return f"{value:,.0f}"


def render_restatements(restatements: list[Restatement], *, limit: int | None = None) -> str:
    if not restatements:
        return "No material restatements found."
    shown = restatements if limit is None else restatements[:limit]
    lines = [f"{len(restatements)} material restatement(s):", ""]
    for item in shown:
        pct = (
            "n/a"
            if item.relative_change in (float("inf"), float("-inf"))
            else f"{item.relative_change:+.1%}"
        )
        route = "amended filing" if item.by_amendment else "later filing, unannounced"
        lines.append(f"  {item.concept} — period {item.period} [{item.unit}]")
        lines.append(
            f"    {format_amount(item.original.value)} "
            f"({item.original.form}, filed {item.original.filed})"
            f"  ->  {format_amount(item.revised.value)} "
            f"({item.revised.form}, filed {item.revised.filed})"
        )
        lines.append(f"    change {format_amount(item.change)} ({pct}, {item.direction}) — {route}")
        lines.append("")
    if limit is not None and len(restatements) > limit:
        lines.append(f"  ... and {len(restatements) - limit} more")
    return "\n".join(lines).rstrip()


def render_balance_breaks(breaks: list[BalanceBreak], *, limit: int | None = None) -> str:
    if not breaks:
        return "No balance-sheet breaks found."
    shown = breaks if limit is None else breaks[:limit]
    lines = [f"{len(breaks)} filing(s) where the balance sheet does not balance:", ""]
    for item in shown:
        lines.append(f"  period {item.period} [{item.unit}] — {item.form} {item.accession}")
        lines.append(
            f"    assets {format_amount(item.assets)} vs "
            f"liabilities+equity {format_amount(item.equities_and_liabilities)}"
        )
        lines.append(
            f"    difference {format_amount(item.difference)} ({item.relative_difference:+.2%})"
        )
        lines.append("")
    if limit is not None and len(breaks) > limit:
        lines.append(f"  ... and {len(breaks) - limit} more")
    return "\n".join(lines).rstrip()
