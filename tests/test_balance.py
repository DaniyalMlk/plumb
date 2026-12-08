from __future__ import annotations

import pytest

from plumb import ASSETS, EQUITIES_AND_LIABILITIES, ValidationError, find_balance_breaks

from .conftest import fact

L_AND_E = EQUITIES_AND_LIABILITIES


def test_a_balanced_filing_has_nothing_to_report() -> None:
    assert find_balance_breaks([fact(500e6), fact(500e6, concept=L_AND_E)]) == []


def test_a_filing_whose_sides_disagree_is_reported() -> None:
    breaks = find_balance_breaks([fact(500e6), fact(480e6, concept=L_AND_E)])
    assert len(breaks) == 1
    only = breaks[0]
    assert only.assets == 500e6
    assert only.equities_and_liabilities == 480e6
    assert only.difference == 20e6
    assert only.relative_difference == pytest.approx(20 / 480, rel=1e-12)


def test_the_comparison_is_made_inside_one_filing() -> None:
    """Two filings that each balance, at different totals, are a restatement and not a break.

    Comparing assets from one with liabilities-and-equity from the other would
    report a break that neither filing ever contained.
    """
    facts = [
        fact(500e6, accession="a"),
        fact(500e6, concept=L_AND_E, accession="a"),
        fact(450e6, accession="b", filed="2022-02-01"),
        fact(450e6, concept=L_AND_E, accession="b", filed="2022-02-01"),
    ]
    assert find_balance_breaks(facts) == []


def test_one_filing_can_break_while_another_balances() -> None:
    facts = [
        fact(500e6, accession="a"),
        fact(500e6, concept=L_AND_E, accession="a"),
        fact(450e6, accession="b", filed="2022-02-01"),
        fact(400e6, concept=L_AND_E, accession="b", filed="2022-02-01"),
    ]
    breaks = find_balance_breaks(facts)
    assert [b.accession for b in breaks] == ["b"]


def test_a_missing_side_is_not_a_break() -> None:
    """A filer need not tag both; absence of a counterpart is not evidence."""
    assert find_balance_breaks([fact(500e6)]) == []
    assert find_balance_breaks([fact(500e6, concept=L_AND_E)]) == []


def test_units_and_periods_are_matched_before_comparing() -> None:
    facts = [
        fact(500e6, unit="USD"),
        fact(1.0, concept=L_AND_E, unit="EUR"),
        fact(500e6, end="2019-12-31", accession="x"),
        fact(1.0, concept=L_AND_E, end="2020-12-31", accession="x"),
    ]
    assert find_balance_breaks(facts) == []


def test_other_concepts_are_ignored() -> None:
    assert (
        find_balance_breaks([fact(1.0, concept="Revenues"), fact(2.0, concept="Liabilities")]) == []
    )


def test_floating_point_noise_is_not_a_break() -> None:
    assert find_balance_breaks([fact(0.1 + 0.2), fact(0.3, concept=L_AND_E)]) == []


def test_a_one_dollar_break_on_a_large_balance_sheet_is_still_a_break() -> None:
    """The identity is exact in the filer's books, so there is no rounding to forgive."""
    breaks = find_balance_breaks([fact(300e9 + 1.0), fact(300e9, concept=L_AND_E)])
    assert len(breaks) == 1
    assert breaks[0].difference == 1.0


def test_a_looser_tolerance_is_the_callers_choice() -> None:
    facts = [fact(500e6), fact(499e6, concept=L_AND_E)]
    assert len(find_balance_breaks(facts)) == 1
    assert find_balance_breaks(facts, tolerance=0.01) == []


def test_a_negative_tolerance_is_refused() -> None:
    with pytest.raises(ValidationError):
        find_balance_breaks([], tolerance=-1.0)


def test_the_concept_names_are_the_ones_us_gaap_uses() -> None:
    assert ASSETS == "Assets"
    assert EQUITIES_AND_LIABILITIES == "LiabilitiesAndStockholdersEquity"
