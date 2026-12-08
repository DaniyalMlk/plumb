from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from plumb import (
    CompanyResult,
    SweepReport,
    ValidationError,
    check_payload,
    find_restatements,
    rank_restatements,
    render_sweep,
    sweep,
)
from plumb.cli import main

from .conftest import fact

SWEEP = Path(__file__).parent / "fixtures" / "sweep"


def payload(name: str, *values: tuple[float, str, str, str]) -> dict[str, Any]:
    """A companyconcept payload: (value, accession, form, filed) per entry."""
    return {
        "entityName": name,
        "tag": "Assets",
        "units": {
            "USD": [
                {"end": "2019-12-31", "val": v, "accn": a, "form": f, "filed": d}
                for v, a, f, d in values
            ]
        },
    }


def loader(value: dict[str, Any]) -> Any:
    return lambda: value


def test_a_sweep_counts_each_outcome_once() -> None:
    def broken() -> dict[str, Any]:
        raise OSError("connection reset")

    report = sweep(
        [
            ("a", loader(payload("Clean", (5e8, "1", "10-K", "2020-02-01")))),
            (
                "b",
                loader(
                    payload(
                        "Moved",
                        (5e8, "1", "10-K", "2020-02-01"),
                        (4e8, "2", "10-K", "2021-02-01"),
                    )
                ),
            ),
            ("c", broken),
        ]
    )
    assert len(report.results) == 3
    assert (report.read, report.clean, report.with_findings) == (2, 1, 1)
    assert [r.label for r in report.unreadable] == ["c"]
    assert report.unreadable[0].error == "OSError: connection reset"


def test_an_unreadable_company_is_not_a_clean_one() -> None:
    """Dropping it would shrink the denominator and flatter the clean share."""
    failed = CompanyResult(label="x", error="boom")
    assert not failed.readable
    assert not failed.clean
    assert SweepReport(results=(failed,)).clean == 0


def test_one_bad_payload_does_not_end_the_run() -> None:
    report = sweep(
        [
            ("bad", loader({"neither": "shape"})),
            ("good", loader(payload("Fine", (5e8, "1", "10-K", "2020-02-01")))),
        ]
    )
    assert [r.readable for r in report.results] == [False, True]
    assert "ParseError" in (report.results[0].error or "")


def test_a_bug_is_not_recorded_as_an_unreadable_company() -> None:
    """Only load failures are recoverable; anything else should surface."""

    def buggy() -> dict[str, Any]:
        raise ZeroDivisionError

    with pytest.raises(ZeroDivisionError):
        sweep([("x", buggy)])


def test_the_entity_name_is_used_when_the_payload_has_one() -> None:
    named = check_payload("cik-1", payload("Acme Corp", (5e8, "1", "10-K", "2020-02-01")))
    assert named.label == "Acme Corp (cik-1)"
    bare = payload("", (5e8, "1", "10-K", "2020-02-01"))
    assert check_payload("cik-1", bare).label == "cik-1"


class TestRanking:
    def report(self) -> SweepReport:
        return sweep(
            [
                (
                    "amended-big",
                    loader(
                        payload(
                            "A",
                            (100e6, "1", "10-K", "2020-02-01"),
                            (10e6, "2", "10-K/A", "2020-06-01"),
                        )
                    ),
                ),
                (
                    "quiet-small",
                    loader(
                        payload(
                            "B",
                            (100e6, "1", "10-K", "2020-02-01"),
                            (95e6, "2", "10-K", "2021-02-01"),
                        )
                    ),
                ),
                (
                    "quiet-big",
                    loader(
                        payload(
                            "C",
                            (100e6, "1", "10-K", "2020-02-01"),
                            (50e6, "2", "10-K", "2021-02-01"),
                        )
                    ),
                ),
            ]
        )

    def test_unannounced_leads_even_when_the_amended_change_is_larger(self) -> None:
        order = [item.label for item in rank_restatements(self.report())]
        assert order == ["C (quiet-big)", "B (quiet-small)", "A (amended-big)"]

    def test_within_a_group_the_larger_relative_change_leads(self) -> None:
        quiet = [i for i in rank_restatements(self.report()) if not i.restatement.by_amendment]
        sizes = [abs(i.restatement.relative_change) for i in quiet]
        assert sizes == sorted(sizes, reverse=True)

    def test_a_revision_from_zero_sorts_as_the_largest(self) -> None:
        report = sweep(
            [
                (
                    "z",
                    loader(
                        payload(
                            "Z", (0, "1", "10-K", "2020-02-01"), (5e6, "2", "10-K", "2021-02-01")
                        )
                    ),
                ),
                (
                    "h",
                    loader(
                        payload(
                            "H",
                            (100e6, "1", "10-K", "2020-02-01"),
                            (1e6, "2", "10-K", "2021-02-01"),
                        )
                    ),
                ),
            ]
        )
        assert rank_restatements(report)[0].label == "Z (z)"
        assert "inf" not in render_sweep(report)


def test_the_floors_reach_every_company() -> None:
    source = [
        (
            "s",
            loader(
                payload("S", (1_000, "1", "10-K", "2020-02-01"), (1_500, "2", "10-K", "2021-02-01"))
            ),
        )
    ]
    assert sweep(source).with_findings == 0
    assert sweep(source, min_absolute=100.0).with_findings == 1


def test_a_bad_argument_is_the_callers_error_not_an_unreadable_company() -> None:
    """A negative floor once came back as every company in the run being unreadable."""
    source = [("s", loader(payload("S", (5e8, "1", "10-K", "2020-02-01"))))]
    with pytest.raises(ValidationError):
        sweep(source, min_absolute=-1.0)
    with pytest.raises(ValidationError):
        sweep(source, min_relative=-0.1)
    with pytest.raises(ValidationError):
        sweep([], min_absolute=-1.0)


def test_the_summary_line_accounts_for_every_company() -> None:
    text = render_sweep(SweepReport(results=(CompanyResult(label="a"),)))
    assert text == "1 companies: 1 clean, 0 with findings, 0 unreadable"


def test_ranked_restatements_are_the_ones_the_single_company_check_finds() -> None:
    """The sweep adds ordering and nothing else."""
    facts = [fact(100e6, accession="a"), fact(150e6, accession="b", filed="2022-02-01")]
    assert len(find_restatements(facts)) == 1


class TestTheCommand:
    def test_the_directory_route(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["sweep", "--dir", str(SWEEP)]) == 1
        out = capsys.readouterr().out
        assert "4 companies: 1 clean, 2 with findings, 1 unreadable" in out
        assert out.index("UNANNOUNCED") < out.index("amended ")
        assert "Could not be read, and so not counted as clean:" in out
        assert "broken: JSONDecodeError" in out

    def test_json_names_the_unreadable(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["sweep", "--dir", str(SWEEP), "--json"]) == 1
        out = json.loads(capsys.readouterr().out)
        assert (out["companies"], out["clean"], out["with_findings"]) == (4, 1, 2)
        assert [u["label"] for u in out["unreadable"]] == ["broken"]
        assert out["restatements"][0]["by_amendment"] is False

    def test_clean_exits_zero(self, tmp_path: Path) -> None:
        (tmp_path / "a.json").write_text((SWEEP / "synthetic_clean.json").read_text())
        assert main(["sweep", "--dir", str(tmp_path)]) == 0

    def test_unreadable_with_no_findings_exits_two(self, tmp_path: Path) -> None:
        """Nothing was established as clean, so it must not look like success."""
        (tmp_path / "a.json").write_text((SWEEP / "synthetic_clean.json").read_text())
        (tmp_path / "b.json").write_text("{not json")
        assert main(["sweep", "--dir", str(tmp_path)]) == 2

    def test_an_empty_or_missing_directory_is_an_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["sweep", "--dir", str(tmp_path)]) == 2
        assert main(["sweep", "--dir", str(tmp_path / "nope")]) == 2
        assert "plumb: " in capsys.readouterr().err

    def test_a_cik_list_is_validated_before_anything_is_fetched(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        listing = tmp_path / "ciks.txt"
        listing.write_text("# comment\n320193\nAAPL\n")
        assert main(["sweep", "--ciks", str(listing), "--user-agent", "t (a@b.co)"]) == 2
        assert "'AAPL' is not a CIK" in capsys.readouterr().err
        listing.write_text("# only a comment\n")
        assert main(["sweep", "--ciks", str(listing), "--user-agent", "t (a@b.co)"]) == 2

    def test_fetching_a_list_needs_a_user_agent(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("PLUMB_USER_AGENT", raising=False)
        listing = tmp_path / "ciks.txt"
        listing.write_text("320193\n")
        assert main(["sweep", "--ciks", str(listing)]) == 2


def test_a_validation_error_raised_while_loading_surfaces() -> None:
    """The up-front check covers the floors; this covers every other caller mistake.

    Without it, widening the recoverable set back to every library error goes
    unnoticed, because the floors are validated before any company is touched.
    """

    def misconfigured() -> dict[str, Any]:
        raise ValidationError("the SEC requires a user agent naming a contact address")

    with pytest.raises(ValidationError):
        sweep([("x", misconfigured)])
