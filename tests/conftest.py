from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from plumb import Fact, Period

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def apple_assets() -> dict[str, Any]:
    """Three entries exactly as the SEC serves them for Apple's total assets."""
    payload: dict[str, Any] = json.loads((FIXTURES / "apple_assets_2008.json").read_text())
    return payload


def fact(
    value: float,
    *,
    concept: str = "Assets",
    accession: str = "0000000000-20-000001",
    form: str = "10-K",
    filed: str = "2021-02-01",
    end: str = "2020-12-31",
    start: str | None = None,
    unit: str = "USD",
) -> Fact:
    return Fact(
        concept=concept,
        unit=unit,
        period=Period(
            end=date.fromisoformat(end),
            start=date.fromisoformat(start) if start else None,
        ),
        value=value,
        accession=accession,
        form=form,
        filed=date.fromisoformat(filed),
    )
