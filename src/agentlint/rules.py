"""Registry of all built-in agentlint rules."""

from __future__ import annotations

from agentlint.models import RuleSpec, Severity

RULES: dict[str, RuleSpec] = {
    "AGL001": RuleSpec(
        rule_id="AGL001",
        category="security",
        severity=Severity.ERROR,
        title="Hidden or bidi Unicode characters",
        description=(
            "Detects invisible zero-width, Unicode tag, or bidirectional override characters "
            "commonly used for Trojan Source or concealed prompt-injection payloads."
        ),
    ),
    "AGL002": RuleSpec(
        rule_id="AGL002",
        category="security",
        severity=Severity.ERROR,
        title="Suspicious prompt-injection or exfiltration directive",
        description=(
            "Detects instruction-override phrases, covert HTML comment directives, or shell "
            "patterns that exfiltrate secrets/environment variables to remote hosts."
        ),
    ),
    "AGL003": RuleSpec(
        rule_id="AGL003",
        category="security",
        severity=Severity.ERROR,
        title="Hardcoded secret or credential in MCP config",
        description=(
            "Detects literal API keys, tokens, or Bearer credentials in MCP configuration "
            "instead of environment variable placeholders."
        ),
    ),
    "AGL004": RuleSpec(
        rule_id="AGL004",
        category="security",
        severity=Severity.WARNING,
        title="Unpinned MCP package runner command",
        description=(
            "Flags `npx -y` or `uvx` MCP server definitions that execute unpinned packages "
            "without an explicit version specifier."
        ),
    ),
    "AGL005": RuleSpec(
        rule_id="AGL005",
        category="security",
        severity=Severity.WARNING,
        title="Insecure MCP transport or overly broad privileges",
        description=(
            "Flags plaintext non-localhost HTTP MCP URLs, root filesystem mounts, or "
            "permission-bypassing flags such as `--dangerously-skip-permissions`."
        ),
    ),
    "AGL101": RuleSpec(
        rule_id="AGL101",
        category="ci",
        severity=Severity.ERROR,
        title="Unguarded public trigger on AI coding agent workflow",
        description=(
            "Flags GitHub Actions workflows invoking AI coding agents on public triggers "
            "(`issues`, `issue_comment`, `pull_request_target`) without an author permission gate."
        ),
    ),
    "AGL102": RuleSpec(
        rule_id="AGL102",
        category="ci",
        severity=Severity.WARNING,
        title="Overly broad or missing permissions in AI agent workflow",
        description=(
            "Flags AI agent GitHub Actions workflows with `permissions: write-all` or no "
            "explicit least-privilege `permissions:` block."
        ),
    ),
    "AGL103": RuleSpec(
        rule_id="AGL103",
        category="ci",
        severity=Severity.WARNING,
        title="Floating branch ref on AI agent GitHub Action",
        description=(
            "Flags AI agent workflow `uses:` entries pinned to mutable branch refs like "
            "`@main` or `@master` instead of a release tag or full commit SHA."
        ),
    ),
    "AGL201": RuleSpec(
        rule_id="AGL201",
        category="skill",
        severity=Severity.ERROR,
        title="Missing or malformed SKILL.md YAML frontmatter",
        description=(
            "Validates that every SKILL.md starts with a well-formed YAML frontmatter block "
            "delimited by `---`."
        ),
    ),
    "AGL202": RuleSpec(
        rule_id="AGL202",
        category="skill",
        severity=Severity.ERROR,
        title="Invalid SKILL.md metadata fields",
        description=(
            "Validates required `name` and `description` fields in SKILL.md frontmatter, "
            "naming conventions, and directory-name consistency."
        ),
    ),
    "AGL203": RuleSpec(
        rule_id="AGL203",
        category="skill",
        severity=Severity.WARNING,
        title="SKILL.md description is empty, too short, or excessively verbose",
        description=(
            "Ensures skill descriptions are informative for agent routing without bloating "
            "the always-loaded skill catalog."
        ),
    ),
    "AGL301": RuleSpec(
        rule_id="AGL301",
        category="reference",
        severity=Severity.WARNING,
        title="Broken relative file reference in agent instructions",
        description=(
            "Detects Markdown links pointing to local repository files that do not exist."
        ),
    ),
    "AGL302": RuleSpec(
        rule_id="AGL302",
        category="reference",
        severity=Severity.INFO,
        title="Cross-harness instruction drift risk",
        description=(
            "Flags repositories with multiple independent root instruction files "
            "(e.g., both AGENTS.md and CLAUDE.md) where neither references nor symlinks the other."
        ),
    ),
    "AGL303": RuleSpec(
        rule_id="AGL303",
        category="reference",
        severity=Severity.ERROR,
        title="Malformed MCP configuration JSON",
        description=(
            "Flags invalid JSON syntax or MCP server entries missing both `command` and `url`."
        ),
    ),
    "AGL401": RuleSpec(
        rule_id="AGL401",
        category="budget",
        severity=Severity.WARNING,
        title="Always-loaded instruction file exceeds token budget",
        description=(
            "Flags individual always-loaded agent instruction files that exceed the configured "
            "per-file token threshold."
        ),
    ),
    "AGL402": RuleSpec(
        rule_id="AGL402",
        category="budget",
        severity=Severity.WARNING,
        title="Combined agent instructions exceed total token budget",
        description=(
            "Flags repositories whose combined always-loaded agent instruction files exceed "
            "the configured total context budget."
        ),
    ),
}
