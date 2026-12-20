"""Core scanning orchestrator combining discovery, checks, and configuration."""

from __future__ import annotations

from pathlib import Path

from agentlint.checks.budget import check_budget
from agentlint.checks.ci_workflows import check_ci_workflow
from agentlint.checks.mcp_config import check_mcp_config
from agentlint.checks.references import check_cross_harness_drift, check_references
from agentlint.checks.security import check_security
from agentlint.checks.skills import check_skill
from agentlint.config import LintConfig, load_config
from agentlint.discovery import discover_files
from agentlint.models import FileKind, Finding, ScanReport


def scan_path(
    target: Path | str,
    *,
    config: LintConfig | None = None,
    ignore: set[str] | None = None,
    max_file_tokens: int | None = None,
    max_total_tokens: int | None = None,
) -> ScanReport:
    """Scan a repository directory or single config file and return a ScanReport."""
    root = Path(target).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Target path does not exist: {target}")

    effective = config if config is not None else load_config(root)
    ignored = set(effective.ignore)
    if ignore:
        ignored.update(r.upper() for r in ignore)

    file_budget = max_file_tokens if max_file_tokens is not None else effective.max_file_tokens
    total_budget = max_total_tokens if max_total_tokens is not None else effective.max_total_tokens

    files = discover_files(root, effective.exclude)
    repo_root = root if root.is_dir() else root.parent

    texts: dict[str, str] = {}
    raw_findings: list[Finding] = []

    for item in files:
        try:
            text = item.path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        texts[item.rel_path] = text

        raw_findings.extend(check_security(item, text))

        if item.kind is FileKind.SKILL:
            raw_findings.extend(check_skill(item, text))
            raw_findings.extend(check_references(item, text, repo_root))
        elif item.kind is FileKind.INSTRUCTION:
            raw_findings.extend(check_references(item, text, repo_root))
        elif item.kind is FileKind.MCP_CONFIG:
            raw_findings.extend(check_mcp_config(item, text))
        elif item.kind is FileKind.CI_WORKFLOW:
            raw_findings.extend(check_ci_workflow(item, text))

    raw_findings.extend(check_cross_harness_drift(files, texts))
    budget_findings, total_always_loaded = check_budget(files, file_budget, total_budget)
    raw_findings.extend(budget_findings)

    filtered = [f for f in raw_findings if f.rule_id.upper() not in ignored]
    filtered.sort(key=lambda f: (-f.severity.rank, f.path, f.line, f.column, f.rule_id))

    return ScanReport(
        root=root,
        files=files,
        findings=filtered,
        total_always_loaded_tokens=total_always_loaded,
        max_file_tokens=file_budget,
        max_total_tokens=total_budget,
    )
