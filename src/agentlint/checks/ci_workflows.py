"""CI/CD hardening checks for GitHub Actions workflows invoking AI coding agents."""

from __future__ import annotations

import re

from agentlint.models import DiscoveredFile, Finding, Severity

_AGENT_WORKFLOW_RE = re.compile(
    r"(?:anthropics/claude-code-action|google-github-actions/run-gemini-cli|"
    r"openai/codex-action|github/copilot|claude\s+-p\b|codex\s+exec\b|"
    r"\bgemini\s+-p\b|\baider\b|openhands)",
    re.IGNORECASE,
)

_PUBLIC_TRIGGER_RE = re.compile(
    r"^\s*(?:-\s*)?(issues|issue_comment|pull_request_target|discussion|discussion_comment)\s*:?",
    re.MULTILINE,
)

_AUTHOR_GUARD_RE = re.compile(
    r"(?:author_association|allowed_non_write_users|github\.actor\s*==|"
    r"OWNER|MEMBER|COLLABORATOR|permission\s*==\s*['\"](?:admin|write)['\"])",
    re.IGNORECASE,
)

_WRITE_ALL_RE = re.compile(r"^\s*permissions\s*:\s*write-all\b", re.MULTILINE)
_PERMISSIONS_KEY_RE = re.compile(r"^\s*permissions\s*:", re.MULTILINE)
_FLOATING_USES_RE = re.compile(
    r"^\s*(?:-\s*)?uses\s*:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@(main|master|HEAD)\b",
    re.MULTILINE,
)


def _line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def check_ci_workflow(item: DiscoveredFile, text: str) -> list[Finding]:
    """Audit AI coding agent GitHub Actions workflows for trust-boundary risks."""
    if not _AGENT_WORKFLOW_RE.search(text):
        return []

    findings: list[Finding] = []

    # AGL101: Public untrusted trigger without author/permission guard
    trigger_match = _PUBLIC_TRIGGER_RE.search(text)
    if trigger_match and not _AUTHOR_GUARD_RE.search(text):
        trigger_name = trigger_match.group(1)
        findings.append(
            Finding(
                rule_id="AGL101",
                severity=Severity.ERROR,
                message=(
                    f"AI agent workflow triggers on public `{trigger_name}` event "
                    "without an explicit author_association or permission guard"
                ),
                path=item.rel_path,
                line=_line_of_offset(text, trigger_match.start()),
                hint=(
                    "Gate execution on `github.event.*.author_association` "
                    "(e.g. OWNER/MEMBER/COLLABORATOR) so external issues cannot steer CI secrets."
                ),
            )
        )

    # AGL102: Missing least-privilege permissions or permissions: write-all
    write_all = _WRITE_ALL_RE.search(text)
    if write_all:
        findings.append(
            Finding(
                rule_id="AGL102",
                severity=Severity.WARNING,
                message="AI agent workflow grants `permissions: write-all`",
                path=item.rel_path,
                line=_line_of_offset(text, write_all.start()),
                hint="Replace `write-all` with minimal scoped permissions (e.g. `contents: read`).",
            )
        )
    elif not _PERMISSIONS_KEY_RE.search(text):
        findings.append(
            Finding(
                rule_id="AGL102",
                severity=Severity.WARNING,
                message="AI agent workflow omits an explicit top-level `permissions:` block",
                path=item.rel_path,
                line=1,
                hint=(
                    "Declare least-privilege `permissions:` explicitly to limit "
                    "GITHUB_TOKEN blast radius."
                ),
            )
        )

    # AGL103: Floating branch ref (@main / @master / @HEAD) on action uses
    for match in _FLOATING_USES_RE.finditer(text):
        action = match.group(1)
        ref = match.group(2)
        findings.append(
            Finding(
                rule_id="AGL103",
                severity=Severity.WARNING,
                message=f"Workflow pins `{action}` to mutable branch ref `@{ref}`",
                path=item.rel_path,
                line=_line_of_offset(text, match.start()),
                hint=(
                    "Pin third-party actions to a specific release tag or full 40-char commit SHA."
                ),
            )
        )

    return findings
