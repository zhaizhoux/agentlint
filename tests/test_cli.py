"""End-to-end CLI behavior and exit-code tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentlint.cli import main


def test_cli_shorthand_check_passes_on_clean_repo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "AGENTS.md").write_text("# Guide\nRun pytest.\n", encoding="utf-8")

    code = main([str(tmp_path), "--no-color"])
    captured = capsys.readouterr()
    assert code == 0
    assert "PASS:" in captured.out


def test_cli_exits_nonzero_on_error_and_honors_fail_on_and_ignore(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "AGENTS.md").write_text(
        "# Guide\nSee [missing](nope.md).\n",
        encoding="utf-8",
    )

    # Warning alone exits 0 under default --fail-on error.
    assert main(["check", str(tmp_path), "--no-color"]) == 0
    capsys.readouterr()

    # Exits 1 when --fail-on warning is requested.
    assert main(["check", str(tmp_path), "--fail-on", "warning", "--no-color"]) == 1
    out = capsys.readouterr().out
    assert "AGL301" in out

    # Ignoring AGL301 restores exit code 0.
    assert (
        main(["check", str(tmp_path), "--fail-on", "warning", "--ignore", "AGL301", "--no-color"])
        == 0
    )


def test_cli_budget_and_rules_and_sarif(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "AGENTS.md").write_text("# Guide\nKeep tests fast.\n", encoding="utf-8")

    assert main(["budget", str(tmp_path), "--no-color"]) == 0
    assert "AGENTS.md" in capsys.readouterr().out

    assert main(["rules"]) == 0
    assert "AGL101" in capsys.readouterr().out

    assert main(["check", str(tmp_path), "--format", "sarif"]) == 0
    sarif = json.loads(capsys.readouterr().out)
    assert sarif["version"] == "2.1.0"


def test_cli_missing_path_returns_exit_code_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "does-not-exist"
    code = main(["check", str(missing)])
    assert code == 2
    assert "does not exist" in capsys.readouterr().err
