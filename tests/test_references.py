"""Tests for reference integrity (AGL301) and cross-harness drift (AGL302)."""

from __future__ import annotations

from pathlib import Path

from agentlint.scanner import scan_path


def test_flags_broken_relative_links_and_ignores_valid_and_fenced_links(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text("# Guide\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(
        "# Rules\n"
        "See [guide](docs/guide.md#intro) and [remote](https://example.com/x).\n"
        "Broken link: [missing](docs/does-not-exist.md).\n"
        "```markdown\n"
        "[ignored inside fence](docs/also-missing.md)\n"
        "```\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    agl301 = [f for f in report.findings if f.rule_id == "AGL301"]
    assert len(agl301) == 1
    assert "docs/does-not-exist.md" in agl301[0].message
    assert agl301[0].line == 3


def test_detects_cross_harness_drift_when_root_files_are_independent(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Agents\nUse pytest.\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("# Claude\nUse unittest.\n", encoding="utf-8")

    report = scan_path(tmp_path)
    assert [f.rule_id for f in report.findings] == ["AGL302"]


def test_allows_synchronized_root_files_via_reference_or_symlink(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Agents\nCanonical rules.\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("Read @AGENTS.md first.\n", encoding="utf-8")

    report = scan_path(tmp_path)
    assert report.findings == []
