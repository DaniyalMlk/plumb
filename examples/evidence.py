"""Every figure the README quotes, recomputed. Exits non-zero if one moves.

Run from the repository root:

    python examples/evidence.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from plumb import facts_from_company_concept, find_balance_breaks, find_restatements, format_amount

FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "apple_assets_2008.json"

#: What the README states, as the document renders it.
EXPECTED = {
    "reported instances": "3",
    "originally reported": "39.6bn",
    "restated to": "36.2bn",
    "change": "-3.4bn",
    "relative change": "-8.6%",
    "exact change in dollars": "-3,401,000,000",
    "route": "amended filing (10-K/A)",
}


def measure() -> dict[str, str]:
    facts = facts_from_company_concept(json.loads(FIXTURE.read_text(encoding="utf-8")))
    found = find_restatements(facts)
    if len(found) != 1:
        raise SystemExit(f"expected exactly one restatement, found {len(found)}")
    if find_balance_breaks(facts):
        raise SystemExit("the fixture carries one side only and cannot break")
    only = found[0]
    route = "amended filing" if only.by_amendment else "later filing"
    return {
        "reported instances": str(len(facts)),
        "originally reported": format_amount(only.original.value),
        "restated to": format_amount(only.revised.value),
        "change": format_amount(only.change),
        "relative change": f"{only.relative_change:+.1%}",
        "exact change in dollars": f"{only.change:,.0f}",
        "route": f"{route} ({only.revised.form})",
    }


def main() -> int:
    measured = measure()
    width = max(len(label) for label in EXPECTED)
    moved = 0
    for label, expected in EXPECTED.items():
        actual = measured[label]
        mark = "ok" if actual == expected else "MOVED"
        moved += actual != expected
        print(f"  {label:<{width}}  {actual:>24}  {mark}")
    return 1 if moved else 0


if __name__ == "__main__":
    sys.exit(main())
