from __future__ import annotations

from typing import Any

import pytest

from plumb import (
    MIN_ABSOLUTE,
    MIN_RELATIVE,
    ValidationError,
    facts_from_company_concept,
    find_restatements,
    is_material,
)

from .conftest import fact


def test_apples_total_assets_were_restated_by_3_4_billion(apple_assets: dict[str, Any]) -> None:
    """The real thing: one balance-sheet date, two totals, an amended 10-K between them."""
    found = find_restatements(facts_from_company_concept(apple_assets))
    assert len(found) == 1
    only = found[0]
    assert only.original.value == 39_572_000_000.0
    assert only.revised.value == 36_171_000_000.0
    assert only.change == -3_401_000_000.0
    assert only.relative_change == pytest.approx(-3_401 / 39_572, rel=1e-12)
    assert only.direction == "down"
    assert only.by_amendment


def test_the_same_figure_repeated_is_not_a_restatement(apple_assets: dict[str, Any]) -> None:
    """The 10-Q and the 10-K agree, and agreeing is the normal case."""
    agreeing = facts_from_company_concept(apple_assets)[:2]
    assert find_restatements(agreeing) == []


def test_a_single_report_cannot_disagree_with_itself() -> None:
    assert find_restatements([fact(100e6)]) == []


def test_an_unannounced_revision_is_told_apart_from_an_amendment() -> None:
    quiet = find_restatements(
        [
            fact(100e6, accession="a", filed="2021-02-01"),
            fact(150e6, accession="b", filed="2022-02-01", form="10-K"),
        ]
    )
    assert len(quiet) == 1
    assert not quiet[0].by_amendment
    assert quiet[0].direction == "up"


def test_every_revision_is_measured_from_the_original() -> None:
    """100 -> 50 -> 100 is one departure and a return, not two large moves."""
    found = find_restatements(
        [
            fact(100e6, accession="a", filed="2021-02-01"),
            fact(50e6, accession="b", filed="2022-02-01"),
            fact(100e6, accession="c", filed="2023-02-01"),
        ]
    )
    assert [r.revised.value for r in found] == [50e6]


def test_different_periods_are_never_compared() -> None:
    assert (
        find_restatements(
            [
                fact(100e6, accession="a", end="2019-12-31"),
                fact(500e6, accession="b", end="2020-12-31"),
            ]
        )
        == []
    )


def test_an_instant_is_not_compared_with_a_duration_ending_the_same_day() -> None:
    assert (
        find_restatements(
            [
                fact(100e6, accession="a"),
                fact(500e6, accession="b", start="2020-01-01"),
            ]
        )
        == []
    )


class TestMateriality:
    def test_both_floors_have_to_be_cleared(self) -> None:
        # Large in relative terms, trivial in absolute: $40 on $1,000.
        assert not is_material(1_000.0, 1_040.0)
        # Large in absolute terms, trivial in relative: $2m on $900bn.
        assert not is_material(900e9, 900e9 + 2e6)
        # Both.
        assert is_material(100e6, 110e6)

    def test_the_absolute_floor_is_inclusive_at_its_edge(self) -> None:
        assert is_material(10e6, 10e6 + MIN_ABSOLUTE)
        assert not is_material(10e6, 10e6 + MIN_ABSOLUTE - 1.0)

    def test_the_relative_floor_is_inclusive_at_its_edge(self) -> None:
        # Built by addition, not as base * (1 + floor): (1 + x) - 1 is not x
        # in floating point, and the product lands a hair under the floor.
        base = 1e12
        assert is_material(base, base + MIN_RELATIVE * base)
        assert not is_material(base, base + MIN_RELATIVE * base / 2)

    def test_a_revision_from_zero_needs_only_the_absolute_floor(self) -> None:
        assert is_material(0.0, 5e6)
        assert not is_material(0.0, 5.0)

    def test_the_sign_of_the_change_does_not_matter(self) -> None:
        assert is_material(100e6, 90e6) is is_material(100e6, 110e6)

    def test_negative_figures_are_handled(self) -> None:
        assert is_material(-100e6, -150e6)
        assert not is_material(-100e6, -100e6)

    def test_negative_floors_are_refused(self) -> None:
        with pytest.raises(ValidationError):
            is_material(1.0, 2.0, min_absolute=-1.0)
        with pytest.raises(ValidationError):
            is_material(1.0, 2.0, min_relative=-0.1)

    def test_the_floors_are_the_callers_to_move(self) -> None:
        small = [fact(1_000.0, accession="a"), fact(1_500.0, accession="b", filed="2022-02-01")]
        assert find_restatements(small) == []
        assert len(find_restatements(small, min_absolute=100.0)) == 1


def test_results_come_back_oldest_revision_first() -> None:
    found = find_restatements(
        [
            fact(100e6, concept="B", accession="a", filed="2021-02-01"),
            fact(200e6, concept="B", accession="c", filed="2023-02-01"),
            fact(100e6, concept="A", accession="a", filed="2021-02-01"),
            fact(200e6, concept="A", accession="b", filed="2022-02-01"),
        ]
    )
    assert [r.concept for r in found] == ["A", "B"]


def test_relative_change_from_zero_is_infinite_not_an_exception() -> None:
    found = find_restatements(
        [fact(0.0, accession="a"), fact(5e6, accession="b", filed="2022-02-01")]
    )
    assert found[0].relative_change == float("inf")
