"""Validation checks for Agent Skills (`SKILL.md`) frontmatter and metadata."""

from __future__ import annotations

import re

from agentlint.models import DiscoveredFile, Finding, Severity

_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_MIN_DESC_CHARS = 15
_MAX_DESC_CHARS = 1024


def _parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str | None]:
    """Parse minimal YAML frontmatter from SKILL.md without third-party YAML deps."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "SKILL.md must begin with a YAML frontmatter block delimited by `---`"

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return None, "Unterminated YAML frontmatter block (missing closing `---`)"

    meta: dict[str, str] = {}
    i = 1
    while i < end_idx:
        raw_line = lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" not in raw_line:
            return None, f"Malformed frontmatter line {i + 1}: expected `key: value`"

        key, rest = raw_line.split(":", 1)
        key = key.strip()
        val = rest.strip()

        if val in {"|", ">", "|-", ">-"}:
            # Collect indented multiline scalar block.
            block_lines: list[str] = []
            i += 1
            while i < end_idx and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block_lines.append(lines[i].strip())
                i += 1
            joiner = "\n" if val.startswith("|") else " "
            meta[key] = joiner.join(part for part in block_lines if part).strip()
            continue

        # Unquote matching single or double quotes.
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        meta[key] = val
        i += 1

    return meta, None


def check_skill(item: DiscoveredFile, text: str) -> list[Finding]:
    """Validate SKILL.md frontmatter presence, syntax, name, and description."""
    meta, error = _parse_frontmatter(text)
    if error is not None or meta is None:
        return [
            Finding(
                rule_id="AGL201",
                severity=Severity.ERROR,
                message=error or "Invalid SKILL.md frontmatter",
                path=item.rel_path,
                line=1,
                hint=(
                    "Start SKILL.md with `---`, `name: <skill-name>`, "
                    "`description: ...`, and `---`."
                ),
            )
        ]

    findings: list[Finding] = []
    name = meta.get("name", "").strip()
    description = meta.get("description", "").strip()

    if not name:
        findings.append(
            Finding(
                rule_id="AGL202",
                severity=Severity.ERROR,
                message="SKILL.md frontmatter is missing required `name` field",
                path=item.rel_path,
                line=2,
                hint="Add `name: <kebab-case-name>` matching the skill directory.",
            )
        )
    elif not _SKILL_NAME_RE.match(name):
        findings.append(
            Finding(
                rule_id="AGL202",
                severity=Severity.ERROR,
                message=f"Invalid skill name '{name}': must match ^[a-z0-9][a-z0-9._-]{{0,63}}$",
                path=item.rel_path,
                line=2,
                hint="Use lowercase letters, digits, hyphens, underscores, or dots.",
            )
        )
    else:
        parent_name = item.path.parent.name
        if parent_name and parent_name not in {"skills", ".skills"} and parent_name != name:
            findings.append(
                Finding(
                    rule_id="AGL202",
                    severity=Severity.ERROR,
                    message=(
                        f"Skill name '{name}' does not match parent directory '{parent_name}'"
                    ),
                    path=item.rel_path,
                    line=2,
                    hint=f"Rename either the frontmatter `name` or directory so both are '{name}'.",
                )
            )

    if not description:
        findings.append(
            Finding(
                rule_id="AGL202",
                severity=Severity.ERROR,
                message="SKILL.md frontmatter is missing required `description` field",
                path=item.rel_path,
                line=2,
                hint="Provide a concise description stating when agents should trigger this skill.",
            )
        )
    elif len(description) < _MIN_DESC_CHARS:
        findings.append(
            Finding(
                rule_id="AGL203",
                severity=Severity.WARNING,
                message=(
                    f"Skill '{name or item.rel_path}' description is very short "
                    f"({len(description)} chars)"
                ),
                path=item.rel_path,
                line=2,
                hint="Describe both what the skill does and when agents should activate it.",
            )
        )
    elif len(description) > _MAX_DESC_CHARS:
        findings.append(
            Finding(
                rule_id="AGL203",
                severity=Severity.WARNING,
                message=(
                    f"Skill '{name or item.rel_path}' description is {len(description)} chars "
                    f"(exceeds {_MAX_DESC_CHARS}-char catalog limit)"
                ),
                path=item.rel_path,
                line=2,
                hint=(
                    "Move detailed instructions into the SKILL.md body to avoid "
                    "always-loaded catalog bloat."
                ),
            )
        )

    return findings
