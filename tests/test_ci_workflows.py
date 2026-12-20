"""Tests for CI/CD AI agent workflow hardening rules (AGL101, AGL102, AGL103)."""

from __future__ import annotations

from pathlib import Path

from agentlint.scanner import scan_path


def test_flags_unguarded_public_agent_workflow_and_floating_ref(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "claude-triage.yml").write_text(
        "name: AI Issue Triage\n"
        "on:\n"
        "  issues:\n"
        "    types: [opened]\n"
        "permissions: write-all\n"
        "jobs:\n"
        "  triage:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: anthropics/claude-code-action@main\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    ids = {f.rule_id for f in report.findings}
    assert ids == {"AGL101", "AGL102", "AGL103"}


def test_accepts_hardened_agent_workflow(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "agent.yml").write_text(
        "name: Hardened Agent\n"
        "on:\n"
        "  issue_comment:\n"
        "    types: [created]\n"
        "permissions:\n"
        "  contents: read\n"
        "  issues: write\n"
        "jobs:\n"
        "  assist:\n"
        "    if: github.event.comment.author_association == 'MEMBER'\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: anthropics/claude-code-action@v1.0.296\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    assert report.findings == []


def test_ignores_standard_non_agent_workflows(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "ci.yml").write_text(
        "name: CI\non:\n  issues:\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@main\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    assert report.findings == []
