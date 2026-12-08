"""The README's known-gaps list, one predicate per line.

Each predicate holds only while the gap is real, so closing a gap fails its
line and forces the claim off the page. Each one calls something or reads the
shape of a public type; none searches the source for a word.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Callable
from pathlib import Path

import pytest

import plumb
from plumb import Restatement, find_balance_breaks
from plumb.cli import build_parser, main

from .conftest import fact

README = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
SECTION = "## Known gaps"
NEXT_SECTION = "## Licence"


def segments_are_not_checked() -> None:
    assert not [name for name in plumb.__all__ if "segment" in name.lower()]
    with pytest.raises(SystemExit):
        build_parser().parse_args(["segments", "--cik", "1"])


def a_restatement_is_not_explained() -> None:
    fields = {f.name for f in dataclasses.fields(Restatement)}
    assert fields == {"concept", "unit", "period", "original", "revised"}


def only_us_gaap_concept_names() -> None:
    """An IFRS balance sheet that plainly does not balance goes unreported."""
    ifrs = [fact(500e6), fact(100e6, concept="EquityAndLiabilities")]
    assert find_balance_breaks(ifrs) == []


def a_sweep_takes_ciks_not_tickers(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Called through the command, so a ticker lookup arriving under any name fails this."""
    listing = tmp_path_factory.mktemp("gaps") / "ciks.txt"
    listing.write_text("AAPL\n")
    assert main(["sweep", "--ciks", str(listing), "--user-agent", "t (a@b.co)"]) == 2


GAPS: tuple[tuple[str, Callable[..., None]], ...] = (
    ("Segments are not checked.", segments_are_not_checked),
    ("A restatement is not explained.", a_restatement_is_not_explained),
    ("Only US GAAP concept names.", only_us_gaap_concept_names),
    ("A sweep takes CIKs, not tickers.", a_sweep_takes_ciks_not_tickers),
)


def rendered_bullets() -> list[str]:
    start = README.index(SECTION)
    end = README.index(NEXT_SECTION, start)
    return re.findall(r"^- \*\*(.+?)\*\*", README[start:end], re.M)


@pytest.mark.parametrize("line, predicate", GAPS, ids=[line for line, _ in GAPS])
def test_the_gap_is_still_real(
    line: str, predicate: Callable[..., None], tmp_path_factory: pytest.TempPathFactory
) -> None:
    if "tmp_path_factory" in predicate.__code__.co_varnames[: predicate.__code__.co_argcount]:
        predicate(tmp_path_factory)
    else:
        predicate()


def test_the_page_and_the_predicates_list_the_same_gaps() -> None:
    assert rendered_bullets() == [line for line, _ in GAPS]


def test_every_predicate_is_distinct() -> None:
    assert len({predicate.__name__ for _, predicate in GAPS}) == len(GAPS)


def test_the_section_ends_at_the_heading_that_follows_it() -> None:
    """Asserting the terminator is absent from the slice it ends is a tautology."""
    headings = re.findall(r"^## .+$", README, re.M)
    assert headings[headings.index(SECTION) + 1] == NEXT_SECTION
