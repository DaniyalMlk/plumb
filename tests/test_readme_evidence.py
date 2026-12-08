"""Every figure in the README is recomputed, and the document is held to it."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from plumb.cli import main

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
APPLE = str(ROOT / "tests" / "fixtures" / "apple_assets_2008.json")

#: Anchored to the sentence that states it, so another count of anything
#: written above the line cannot be read in its place.
SUITE_SIZE = re.compile(r"Behind them: ([\d,]+) tests")


def evidence() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evidence", ROOT / "examples" / "evidence.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_evidence_script_agrees_with_itself() -> None:
    module = evidence()
    assert module.measure() == module.EXPECTED
    assert module.main() == 0


@pytest.mark.parametrize("label", sorted(evidence().EXPECTED))
def test_each_measured_figure_is_on_the_page(label: str) -> None:
    value = evidence().EXPECTED[label]
    if label == "reported instances":
        assert f"from {value} reported instances" in README
    elif label == "exact change in dollars":
        assert f"A change of {value} dollars" in README
    else:
        assert value in README, f"{label}: {value!r} is not in the README"


def test_the_output_block_is_what_the_command_prints(capsys: pytest.CaptureFixture[str]) -> None:
    """The fenced block is a transcript, so it is compared as one string."""
    assert main(["restatements", "--file", APPLE]) == 1
    printed = capsys.readouterr().out.strip()
    assert printed in README


def test_the_table_quotes_the_fixture_exactly() -> None:
    for row in (
        "| 2009-07-22 | 10-Q | $39,572,000,000 |",
        "| 2009-10-27 | 10-K | $39,572,000,000 |",
        "| 2010-01-25 | 10-K/A | $36,171,000,000 |",
    ):
        assert row in README


def test_the_suite_size_is_not_wildly_stale() -> None:
    claimed = SUITE_SIZE.search(README)
    assert claimed is not None, "the README no longer states a suite size"
    stated = int(claimed.group(1).replace(",", ""))
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    found = re.search(r"(\d+) tests collected", collected.stdout)
    assert found is not None, collected.stdout[-400:]
    actual = int(found.group(1))
    assert 0.75 * actual <= stated <= 1.25 * actual, f"README says {stated}, there are {actual}"


def test_the_sweep_block_is_what_the_command_prints(capsys: pytest.CaptureFixture[str]) -> None:
    """Compared up to the unreadable section, whose wording belongs to the JSON parser."""
    assert main(["sweep", "--dir", str(ROOT / "tests" / "fixtures" / "sweep")]) == 1
    printed = capsys.readouterr().out
    transcript = printed.split("\n\nCould not be read")[0].strip()
    assert transcript.count("\n") >= 5
    assert transcript in README
