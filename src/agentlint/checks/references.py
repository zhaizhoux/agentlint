"""Reference integrity and cross-harness instruction drift checks."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

from agentlint.models import DiscoveredFile, FileKind, Finding, Severity

_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
_EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "tel:", "file://", "data:", "vscode://")
_ROOT_HARNESS_FILES = frozenset(
    {
        "AGENTS.md",
        "CLAUDE.md",
        "GEMINI.md",
        ".github/copilot-instructions.md",
        ".cursorrules",
        ".windsurfrules",
    }
)


def _strip_anchor_and_query(target: str) -> str:
    target = target.strip().strip("<>")
    for sep in ("#", "?"):
        if sep in target:
            target = target.split(sep, 1)[0]
    return unquote(target)


def check_references(item: DiscoveredFile, text: str, root: Path) -> list[Finding]:
    """Check Markdown relative file links inside agent instructions and skills (AGL301)."""
    findings: list[Finding] = []
    in_fence = False
    base_dir = item.path.parent

    for line_no, line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        for match in _MD_LINK_RE.finditer(line):
            raw_target = match.group(1)
            if raw_target.startswith("#") or raw_target.lower().startswith(_EXTERNAL_SCHEMES):
                continue

            cleaned = _strip_anchor_and_query(raw_target)
            if not cleaned or cleaned.startswith("/") or "{" in cleaned or "*" in cleaned:
                continue

            rel_candidate = (base_dir / cleaned).resolve()
            root_candidate = (root / cleaned).resolve()
            if not rel_candidate.exists() and not root_candidate.exists():
                findings.append(
                    Finding(
                        rule_id="AGL301",
                        severity=Severity.WARNING,
                        message=f"Broken relative reference `{raw_target}` (file not found)",
                        path=item.rel_path,
                        line=line_no,
                        column=match.start(1) + 1,
                        hint="Update or remove the broken path so agents do not chase stale files.",
                    )
                )

    return findings


def check_cross_harness_drift(
    files: list[DiscoveredFile],
    texts: dict[str, str],
) -> list[Finding]:
    """Detect multiple independent root instruction files that risk diverging (AGL302)."""
    root_docs = [
        f for f in files if f.kind is FileKind.INSTRUCTION and f.rel_path in _ROOT_HARNESS_FILES
    ]
    if len(root_docs) < 2:
        return []

    # If any file is a symlink to another or explicitly imports/links another canonical file,
    # treat the setup as intentionally synchronized.
    real_paths = {f.path.resolve() for f in root_docs}
    if len(real_paths) == 1:
        return []

    doc_names = [f.path.name for f in root_docs]
    referenced_count = 0
    for doc in root_docs:
        content = texts.get(doc.rel_path, "")
        other_names = [name for name in doc_names if name != doc.path.name]
        if any(name in content for name in other_names):
            referenced_count += 1

    if referenced_count >= len(root_docs) - 1:
        return []

    joined = ", ".join(f.rel_path for f in root_docs)
    primary = root_docs[0]
    return [
        Finding(
            rule_id="AGL302",
            severity=Severity.INFO,
            message=f"Multiple independent root instruction files detected ({joined})",
            path=primary.rel_path,
            line=1,
            hint=(
                "Keep one canonical file (e.g. `AGENTS.md`) and symlink or reference it "
                "from secondary harness files to prevent rule drift."
            ),
        )
    ]
