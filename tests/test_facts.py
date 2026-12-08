from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from plumb import (
    ParseError,
    Period,
    facts_from_company_concept,
    facts_from_company_facts,
    group_by_period,
)

from .conftest import fact


def test_every_reported_instance_is_kept(apple_assets: dict[str, Any]) -> None:
    """Collapsing duplicates is the step that would hide a restatement."""
    facts = facts_from_company_concept(apple_assets)
    assert len(facts) == 3
    assert [f.value for f in facts] == [39_572_000_000.0, 39_572_000_000.0, 36_171_000_000.0]
    assert len({f.accession for f in facts}) == 3


def test_a_fact_carries_its_filing(apple_assets: dict[str, Any]) -> None:
    last = facts_from_company_concept(apple_assets)[-1]
    assert last.form == "10-K/A"
    assert last.amended
    assert last.filed == date(2010, 1, 25)
    assert last.period == Period(end=date(2008, 9, 27))
    assert last.period.is_instant


def test_a_duration_and_an_instant_ending_the_same_day_are_different_periods() -> None:
    instant = Period(end=date(2020, 12, 31))
    year = Period(end=date(2020, 12, 31), start=date(2020, 1, 1))
    assert instant != year
    assert str(instant) == "2020-12-31"
    assert str(year) == "2020-01-01..2020-12-31"


def test_grouping_puts_the_same_claim_together_oldest_first() -> None:
    late = fact(2.0, accession="b", filed="2022-02-01")
    early = fact(1.0, accession="a", filed="2021-02-01")
    other = fact(9.0, concept="Liabilities", accession="a")
    groups = group_by_period([late, early, other])
    assert len(groups) == 2
    same = groups[("Assets", "USD", early.period)]
    assert [f.value for f in same] == [1.0, 2.0]


def test_units_are_never_mixed() -> None:
    groups = group_by_period([fact(1.0, unit="USD"), fact(1.0, unit="shares")])
    assert len(groups) == 2


def test_company_facts_parses_one_taxonomy() -> None:
    payload = {
        "facts": {
            "us-gaap": {
                "Assets": {
                    "units": {
                        "USD": [
                            {
                                "end": "2020-12-31",
                                "val": 5,
                                "accn": "a",
                                "form": "10-K",
                                "filed": "2021-02-01",
                            }
                        ]
                    }
                },
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "start": "2020-01-01",
                                "end": "2020-12-31",
                                "val": 7,
                                "accn": "a",
                                "form": "10-K",
                                "filed": "2021-02-01",
                            }
                        ]
                    }
                },
            },
            "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": []}}},
        }
    }
    facts = facts_from_company_facts(payload)
    assert {f.concept for f in facts} == {"Assets", "Revenues"}
    revenue = next(f for f in facts if f.concept == "Revenues")
    assert not revenue.period.is_instant


def test_a_missing_taxonomy_is_empty_not_an_error() -> None:
    assert facts_from_company_facts({"facts": {"dei": {}}}) == []


@pytest.mark.parametrize(
    "payload, message",
    [
        ({}, "no 'units'"),
        ({"units": {}}, "no 'tag'"),
        ({"tag": "Assets", "units": {"USD": {}}}, "not a list"),
        ({"tag": "Assets", "units": {"USD": [{"end": "2020-12-31"}]}}, "missing 'val'"),
        (
            {
                "tag": "Assets",
                "units": {
                    "USD": [
                        {
                            "end": "not-a-date",
                            "val": 1,
                            "accn": "a",
                            "form": "10-K",
                            "filed": "2021-02-01",
                        }
                    ]
                },
            },
            "not an ISO date",
        ),
        (
            {
                "tag": "Assets",
                "units": {
                    "USD": [
                        {
                            "end": "2020-12-31",
                            "val": "1",
                            "accn": "a",
                            "form": "10-K",
                            "filed": "2021-02-01",
                        }
                    ]
                },
            },
            "must be a number",
        ),
        (
            {
                "tag": "Assets",
                "units": {
                    "USD": [
                        {
                            "end": "2020-12-31",
                            "val": True,
                            "accn": "a",
                            "form": "10-K",
                            "filed": "2021-02-01",
                        }
                    ]
                },
            },
            "must be a number",
        ),
    ],
)
def test_a_malformed_payload_is_refused_not_skipped(payload: dict[str, Any], message: str) -> None:
    """A filing that cannot be read must not be reported as clean."""
    with pytest.raises(ParseError, match=message):
        facts_from_company_concept(payload)


def test_company_facts_refuses_the_wrong_shape() -> None:
    with pytest.raises(ParseError, match="no 'facts'"):
        facts_from_company_facts({"units": {}})
