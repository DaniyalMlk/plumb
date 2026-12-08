from __future__ import annotations

import pytest

from plumb import (
    find_balance_breaks,
    find_restatements,
    format_amount,
    render_balance_breaks,
    render_restatements,
)

from .conftest import fact


@pytest.mark.parametrize(
    "value, expected",
    [
        (3_401_000_000.0, "3.4bn"),
        (-3_401_000_000.0, "-3.4bn"),
        (39_572_000_000.0, "39.6bn"),
        (1_500_000.0, "1.5m"),
        (2_300_000_000_000.0, "2.3tn"),
        (12_000.0, "12k"),
        (950.0, "950"),
        (0.0, "0"),
    ],
)
def test_amounts_are_shown_at_the_scale_a_reader_thinks_in(value: float, expected: str) -> None:
    assert format_amount(value) == expected


def test_an_unannounced_revision_says_so() -> None:
    found = find_restatements(
        [fact(100e6, accession="a"), fact(150e6, accession="b", filed="2022-02-01")]
    )
    text = render_restatements(found)
    assert "later filing, unannounced" in text
    assert "+50.0%" in text


def test_a_limit_says_how_many_were_left_out() -> None:
    facts = []
    for year in range(2015, 2020):
        facts.append(
            fact(100e6, accession=f"a{year}", end=f"{year}-12-31", filed=f"{year + 1}-02-01")
        )
        facts.append(
            fact(200e6, accession=f"b{year}", end=f"{year}-12-31", filed=f"{year + 2}-02-01")
        )
    text = render_restatements(find_restatements(facts), limit=2)
    assert "5 material restatement(s)" in text
    assert "... and 3 more" in text


def test_a_revision_from_zero_does_not_print_infinity() -> None:
    found = find_restatements(
        [fact(0.0, accession="a"), fact(5e6, accession="b", filed="2022-02-01")]
    )
    text = render_restatements(found)
    assert "inf" not in text
    assert "n/a" in text


def test_a_balance_break_shows_both_sides_and_the_gap() -> None:
    breaks = find_balance_breaks(
        [fact(500e6), fact(480e6, concept="LiabilitiesAndStockholdersEquity")]
    )
    text = render_balance_breaks(breaks)
    assert "assets 500m vs liabilities+equity 480m" in text
    assert "difference 20m (+4.17%)" in text


def test_empty_results_say_so_plainly() -> None:
    assert render_restatements([]) == "No material restatements found."
    assert render_balance_breaks([]) == "No balance-sheet breaks found."
