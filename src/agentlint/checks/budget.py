"""Context-window token budget checks for always-loaded agent instruction files."""

from __future__ import annotations

from agentlint.models import DiscoveredFile, Finding, Severity


def check_budget(
    files: list[DiscoveredFile],
    max_file_tokens: int,
    max_total_tokens: int,
) -> tuple[list[Finding], int]:
    """Validate per-file (AGL401) and total (AGL402) always-loaded token budgets."""
    findings: list[Finding] = []
    always_loaded = [f for f in files if f.always_loaded]
    total_tokens = sum(f.estimated_tokens for f in always_loaded)

    for item in always_loaded:
        if item.estimated_tokens > max_file_tokens:
            findings.append(
                Finding(
                    rule_id="AGL401",
                    severity=Severity.WARNING,
                    message=(
                        f"Always-loaded file uses ~{item.estimated_tokens:,} tokens "
                        f"(limit: {max_file_tokens:,})"
                    ),
                    path=item.rel_path,
                    line=1,
                    hint="Move detailed playbooks into on-demand SKILL.md files or linked docs.",
                )
            )

    if total_tokens > max_total_tokens and always_loaded:
        heaviest = max(always_loaded, key=lambda f: f.estimated_tokens)
        findings.append(
            Finding(
                rule_id="AGL402",
                severity=Severity.WARNING,
                message=(
                    f"Combined always-loaded agent instructions use ~{total_tokens:,} tokens "
                    f"(limit: {max_total_tokens:,})"
                ),
                path=heaviest.rel_path,
                line=1,
                hint=(
                    "Trim redundant rules across always-loaded files to preserve model context "
                    "window headroom."
                ),
            )
        )

    return findings, total_tokens
