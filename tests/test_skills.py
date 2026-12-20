"""Tests for Agent Skills (SKILL.md) validation rules (AGL201, AGL202, AGL203)."""

from __future__ import annotations

from pathlib import Path

from agentlint.scanner import scan_path


def test_valid_skill_with_multiline_description_passes(tmp_path: Path) -> None:
    skill_dir = tmp_path / ".agents" / "skills" / "release-check"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        "name: release-check\n"
        "description: >\n"
        "  Verify version tags, changelog entries, and build artifacts before publishing.\n"
        "---\n\n"
        "# Release Check\nRun `pytest` before tagging.\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    assert report.findings == []


def test_missing_frontmatter_triggers_agl201(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skills" / "broken"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("# No frontmatter here\n", encoding="utf-8")

    report = scan_path(tmp_path)
    assert [f.rule_id for f in report.findings] == ["AGL201"]


def test_mismatched_name_and_short_description_trigger_agl202_and_agl203(tmp_path: Path) -> None:
    skill_dir = tmp_path / ".claude" / "skills" / "deploy-prod"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: other-name\ndescription: too short\n---\n\nBody.\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    ids = {f.rule_id for f in report.findings}
    assert ids == {"AGL202", "AGL203"}


def test_invalid_name_characters_and_oversized_description(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skills" / "Bad Name"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: Bad Name!\ndescription: " + ("x" * 1100) + "\n---\n",
        encoding="utf-8",
    )

    report = scan_path(tmp_path)
    ids = {f.rule_id for f in report.findings}
    assert ids == {"AGL202", "AGL203"}
