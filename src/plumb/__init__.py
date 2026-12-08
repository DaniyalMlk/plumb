"""Check whether a company's reported numbers agree with each other.

A plumb line tests whether something is true. This tests whether a filing is:
whether the balance sheet balances inside each filing, and whether a figure the
company reported once has quietly become a different figure since.

Both questions are answered from the SEC's own XBRL data, which keeps every
reported instance of every fact along with the filing it came from. Nothing
here is inferred from prose.
"""

from __future__ import annotations

from .balance import (
    ASSETS,
    EQUITIES_AND_LIABILITIES,
    TOLERANCE,
    BalanceBreak,
    find_balance_breaks,
)
from .client import COMPANY_CONCEPT, COMPANY_FACTS, SecClient
from .exceptions import ParseError, PlumbError, ValidationError
from .facts import (
    Fact,
    Period,
    facts_from_company_concept,
    facts_from_company_facts,
    group_by_period,
)
from .report import format_amount, render_balance_breaks, render_restatements
from .restatement import (
    MIN_ABSOLUTE,
    MIN_RELATIVE,
    Restatement,
    find_restatements,
    is_material,
)
from .sweep import (
    CompanyResult,
    RankedRestatement,
    SweepReport,
    check_payload,
    rank_restatements,
    render_sweep,
    sweep,
)

__version__ = "0.1.0"

__all__ = [
    "ASSETS",
    "COMPANY_CONCEPT",
    "COMPANY_FACTS",
    "EQUITIES_AND_LIABILITIES",
    "MIN_ABSOLUTE",
    "MIN_RELATIVE",
    "TOLERANCE",
    "BalanceBreak",
    "CompanyResult",
    "Fact",
    "ParseError",
    "Period",
    "PlumbError",
    "RankedRestatement",
    "Restatement",
    "SecClient",
    "SweepReport",
    "ValidationError",
    "__version__",
    "check_payload",
    "facts_from_company_concept",
    "facts_from_company_facts",
    "find_balance_breaks",
    "find_restatements",
    "format_amount",
    "group_by_period",
    "is_material",
    "rank_restatements",
    "render_balance_breaks",
    "render_restatements",
    "render_sweep",
    "sweep",
]
