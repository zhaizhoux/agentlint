"""Tests for context-window token budget rules (AGL401, AGL402) and config overrides."""

from __future__ import annotations

import json
from pathlib import Path

from agentlint.scanner import scan_path


def test_flags_per_file_and_total_token_budget_overruns(tmp_path: Path) -> None:
    big_text = "# Instructions\n" + ("Follow strict typing and write clean tests. " * 250)
    (tmp_path / "AGENTS.md").write_text(big_text, encoding="utf-8")

    report = scan_path(tmp_path, max_file_tokens=500, max_total_tokens=800)
    ids = {f.rule_id for f in report.findings}
    assert ids == {"AGL401", "AGL402"}
    assert report.total_always_loaded_tokens > 800


def test_on_demand_skills_do_not_count_against_always_loaded_budget(tmp_path: Path) -> None:
    skill_dir = tmp_path / ".agents" / "skills" / "large-playbook"
    skill_dir.mkdir(parents=True)
    body = "Detailed step-by-step instructions. " * 300
    (skill_dir / "SKILL.md").write_text(
        "---\nname: large-playbook\n"
        "description: Detailed deployment playbook for production.\n---\n\n" + body,
        encoding="utf-8",
    )

    report = scan_path(tmp_path, max_file_tokens=200, max_total_tokens=200)
    assert report.total_always_loaded_tokens == 0
    assert report.findings == []


def test_loads_agentlint_json_config_for_ignore_and_budgets(tmp_path: Path) -> None:
    (tmp_path / ".agentlint.json").write_text(
        json.dumps({"ignore": ["AGL302"], "max_file_tokens": 5000}),
        encoding="utf-8",
    )
    (tmp_path / "AGENTS.md").write_text("# Agents\nRule A.\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("# Claude\nRule B.\n", encoding="utf-8")

    report = scan_path(tmp_path)
    assert report.findings == []
    assert report.max_file_tokens == 5000
