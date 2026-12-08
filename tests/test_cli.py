from __future__ import annotations

import json
from pathlib import Path

import pytest

from plumb.cli import build_parser, main

APPLE = str(Path(__file__).parent / "fixtures" / "apple_assets_2008.json")


def test_findings_exit_one_and_are_printed(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["restatements", "--file", APPLE]) == 1
    out = capsys.readouterr().out
    assert "1 material restatement(s)" in out
    assert "39.6bn" in out and "36.2bn" in out
    assert "amended filing" in out


def test_a_clean_result_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["balance", "--file", APPLE]) == 0
    assert "No balance-sheet breaks found." in capsys.readouterr().out


def test_check_runs_both(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", "--file", APPLE]) == 1
    out = capsys.readouterr().out
    assert "restatement" in out and "balance-sheet" in out


def test_json_output_carries_exact_figures(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["restatements", "--file", APPLE, "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    only = payload["restatements"][0]
    assert only["original"] == 39_572_000_000.0
    assert only["revised"] == 36_171_000_000.0
    assert only["change"] == -3_401_000_000.0
    assert only["by_amendment"] is True


def test_the_floors_can_be_raised_from_the_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["restatements", "--file", APPLE, "--min-absolute", "5e9"]) == 0
    assert "No material restatements found." in capsys.readouterr().out


def test_a_missing_file_is_an_error_not_a_traceback(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", "--file", "/no/such/file.json"]) == 2
    assert capsys.readouterr().err.startswith("plumb: ")


def test_a_malformed_file_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert main(["check", "--file", str(bad)]) == 2
    bad.write_text('{"neither": "shape"}')
    assert main(["check", "--file", str(bad)]) == 2
    assert "plumb: " in capsys.readouterr().err


def test_fetching_without_a_user_agent_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The SEC blocks anonymous clients, so this fails here and says why."""
    monkeypatch.delenv("PLUMB_USER_AGENT", raising=False)
    assert main(["check", "--cik", "320193"]) == 2
    assert "user-agent" in capsys.readouterr().err


def test_help_renders_for_every_command() -> None:
    """A stray per cent sign in a help string crashes argparse at render time."""
    parser = build_parser()
    for argv in (
        ["--help"],
        ["restatements", "--help"],
        ["balance", "--help"],
        ["check", "--help"],
    ):
        with pytest.raises(SystemExit) as exit_info:
            parser.parse_args(argv)
        assert exit_info.value.code == 0
