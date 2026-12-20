"""Output formatters for terminal text, token budget tables, JSON, and SARIF 2.1.0."""

from __future__ import annotations

import json
from typing import Any

from agentlint.models import ScanReport, Severity
from agentlint.rules import RULES

_ANSI_RESET = "\033[0m"
_ANSI_BOLD = "\033[1m"
_ANSI_DIM = "\033[2m"
_ANSI_RED = "\033[31m"
_ANSI_YELLOW = "\033[33m"
_ANSI_CYAN = "\033[36m"
_ANSI_GREEN = "\033[32m"


def _style(text: str, code: str, *, color: bool) -> str:
    return f"{code}{text}{_ANSI_RESET}" if color else text


def _severity_badge(severity: Severity, *, color: bool) -> str:
    if severity is Severity.ERROR:
        return _style("ERROR", _ANSI_RED + _ANSI_BOLD, color=color)
    if severity is Severity.WARNING:
        return _style("WARN ", _ANSI_YELLOW + _ANSI_BOLD, color=color)
    return _style("INFO ", _ANSI_CYAN, color=color)


def format_text(report: ScanReport, *, color: bool = False) -> str:
    """Format scan findings and summary for human-readable terminal display."""
    lines: list[str] = []
    if not report.files:
        lines.append(
            _style("No AI coding agent configuration files discovered.", _ANSI_DIM, color=color)
        )
        return "\n".join(lines)

    if not report.findings:
        lines.append(
            _style(
                f"PASS: {len(report.files)} file(s) scanned, 0 issues found "
                f"(~{report.total_always_loaded_tokens:,} always-loaded tokens).",
                _ANSI_GREEN + _ANSI_BOLD,
                color=color,
            )
        )
        return "\n".join(lines)

    for finding in report.findings:
        badge = _severity_badge(finding.severity, color=color)
        loc = _style(f"{finding.path}:{finding.line}:{finding.column}", _ANSI_BOLD, color=color)
        rule = _style(f"[{finding.rule_id}]", _ANSI_CYAN, color=color)
        lines.append(f"{badge} {loc} {rule} {finding.message}")
        if finding.hint:
            lines.append(f"      {_style('hint:', _ANSI_DIM, color=color)} {finding.hint}")

    lines.append("")
    summary = (
        f"Summary: {len(report.files)} file(s) scanned | "
        f"{report.error_count} error(s), {report.warning_count} warning(s), "
        f"{report.info_count} info | "
        f"~{report.total_always_loaded_tokens:,} / {report.max_total_tokens:,} always-loaded tokens"
    )
    summary_code = _ANSI_RED + _ANSI_BOLD if report.error_count else _ANSI_YELLOW + _ANSI_BOLD
    lines.append(_style(summary, summary_code, color=color))
    return "\n".join(lines)


def format_budget(report: ScanReport, *, color: bool = False) -> str:
    """Render a token-budget breakdown table across discovered agent files."""
    if not report.files:
        return "No AI coding agent configuration files discovered."

    sorted_files = sorted(report.files, key=lambda f: (-f.estimated_tokens, f.rel_path))
    path_width = max(len("FILE"), *(len(f.rel_path) for f in sorted_files))
    kind_width = max(len("KIND"), *(len(f.kind.value) for f in sorted_files))

    header = (
        f"{'FILE':<{path_width}}  {'KIND':<{kind_width}}  {'SCOPE':<13}  "
        f"{'BYTES':>8}  {'~TOKENS':>8}"
    )
    lines = [_style(header, _ANSI_BOLD, color=color), "-" * len(header)]

    for item in sorted_files:
        scope = "always-loaded" if item.always_loaded else "on-demand"
        over = item.always_loaded and item.estimated_tokens > report.max_file_tokens
        tok_str = f"{item.estimated_tokens:,}"
        if over:
            tok_str = _style(f"{tok_str}!", _ANSI_RED + _ANSI_BOLD, color=color)
        lines.append(
            f"{item.rel_path:<{path_width}}  {item.kind.value:<{kind_width}}  "
            f"{scope:<13}  {item.size_bytes:>8,}  {tok_str:>8}"
        )

    lines.append("-" * len(header))
    pct = (
        (report.total_always_loaded_tokens / report.max_total_tokens * 100.0)
        if report.max_total_tokens > 0
        else 0.0
    )
    lines.append(
        f"Always-loaded total: ~{report.total_always_loaded_tokens:,} / "
        f"{report.max_total_tokens:,} tokens ({pct:.1f}%)"
    )
    return "\n".join(lines)


def format_json(report: ScanReport) -> str:
    """Serialize ScanReport as formatted JSON."""
    return json.dumps(report.to_dict(), indent=2)


def _sarif_level(severity: Severity) -> str:
    if severity is Severity.ERROR:
        return "error"
    if severity is Severity.WARNING:
        return "warning"
    return "note"


def format_sarif(report: ScanReport, *, version: str = "0.1.0") -> str:
    """Serialize ScanReport as a SARIF 2.1.0 document for GitHub Code Scanning."""
    rules_list: list[dict[str, Any]] = [
        {
            "id": spec.rule_id,
            "name": spec.title,
            "shortDescription": {"text": spec.title},
            "fullDescription": {"text": spec.description},
            "defaultConfiguration": {"level": _sarif_level(spec.severity)},
            "properties": {"tags": ["ai-agents", spec.category]},
        }
        for spec in RULES.values()
    ]

    results: list[dict[str, Any]] = []
    for finding in report.findings:
        msg = finding.message if not finding.hint else f"{finding.message} ({finding.hint})"
        results.append(
            {
                "ruleId": finding.rule_id,
                "level": _sarif_level(finding.severity),
                "message": {"text": msg},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": finding.path},
                            "region": {
                                "startLine": finding.line,
                                "startColumn": finding.column,
                            },
                        }
                    }
                ],
            }
        )

    sarif: dict[str, Any] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "agentlint",
                        "version": version,
                        "informationUri": "https://github.com/zhaizhoux/agentlint",
                        "rules": rules_list,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)


def format_rules() -> str:
    """Render all built-in rules in a concise table."""
    lines = ["RULE    SEVERITY  CATEGORY   TITLE", "-" * 72]
    for spec in RULES.values():
        lines.append(f"{spec.rule_id:<7} {spec.severity.value:<9} {spec.category:<10} {spec.title}")
    return "\n".join(lines)
