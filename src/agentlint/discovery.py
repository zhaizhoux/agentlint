"""Discovery of AI coding agent configuration artifacts and token estimation."""

from __future__ import annotations

import math
import os
import re
from pathlib import Path

from agentlint.models import DiscoveredFile, FileKind

INSTRUCTION_FILENAMES: frozenset[str] = frozenset(
    {
        "AGENTS.md",
        "AGENTS.override.md",
        "CLAUDE.md",
        "CLAUDE.local.md",
        "GEMINI.md",
        ".cursorrules",
        ".windsurfrules",
        ".clinerules",
        "copilot-instructions.md",
    }
)

MCP_FILENAMES: frozenset[str] = frozenset(
    {
        ".mcp.json",
        "mcp.json",
        "claude_desktop_config.json",
    }
)

_TOKEN_CHUNK_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]")


def estimate_tokens(text: str) -> int:
    """Estimate LLM token count deterministically without external tokenizer dependencies.

    Calibrated against BPE tokenizers (cl100k_base / o200k_base) on technical Markdown
    and code: blends regex subword chunks with character length.
    """
    if not text:
        return 0
    chunks = _TOKEN_CHUNK_RE.findall(text)
    chunk_est = sum(max(1, math.ceil(len(tok) / 4)) for tok in chunks)
    char_est = math.ceil(len(text) / 4)
    return max(1, round((chunk_est + char_est) / 2))


def classify_file(path: Path, rel_path: str) -> tuple[FileKind, bool] | None:
    """Classify a candidate file into (FileKind, always_loaded), or None if irrelevant."""
    name = path.name
    posix = rel_path.replace("\\", "/")
    parts = posix.split("/")

    if name == "SKILL.md":
        return (FileKind.SKILL, False)

    if name in INSTRUCTION_FILENAMES:
        # Root-level files and .github/copilot-instructions.md are always loaded into context.
        is_root_or_gh = len(parts) == 1 or (len(parts) == 2 and parts[0] == ".github")
        return (FileKind.INSTRUCTION, is_root_or_gh)

    if (
        len(parts) >= 3
        and parts[0] == ".cursor"
        and parts[1] == "rules"
        and path.suffix.lower() in {".md", ".mdc"}
    ):
        return (FileKind.INSTRUCTION, True)

    if (
        len(parts) >= 3
        and parts[0] == ".github"
        and parts[1] == "instructions"
        and name.endswith(".instructions.md")
    ):
        return (FileKind.INSTRUCTION, False)

    if name in MCP_FILENAMES and (
        len(parts) == 1 or parts[0] in {".cursor", ".vscode", ".claude", ".gemini"}
    ):
        return (FileKind.MCP_CONFIG, False)

    if (
        len(parts) == 3
        and parts[0] == ".github"
        and parts[1] == "workflows"
        and path.suffix.lower() in {".yml", ".yaml"}
    ):
        return (FileKind.CI_WORKFLOW, False)

    return None


def _build_discovered(path: Path, root: Path) -> DiscoveredFile | None:
    try:
        rel_path = path.relative_to(root).as_posix()
    except ValueError:
        rel_path = path.name

    classified = classify_file(path, rel_path)
    if classified is None:
        return None
    kind, always_loaded = classified

    try:
        raw_bytes = path.read_bytes()
    except OSError:
        return None

    text = raw_bytes.decode("utf-8", errors="replace")
    return DiscoveredFile(
        path=path,
        rel_path=rel_path,
        kind=kind,
        size_bytes=len(raw_bytes),
        estimated_tokens=estimate_tokens(text),
        always_loaded=always_loaded,
    )


def discover_files(target: Path, excludes: set[str]) -> list[DiscoveredFile]:
    """Walk target path and return all discovered AI coding agent config artifacts."""
    if target.is_file():
        item = _build_discovered(target, target.parent)
        return [item] if item is not None else []

    discovered: list[DiscoveredFile] = []
    for dirpath, dirnames, filenames in os.walk(target):
        # Prune excluded directories in-place while allowing dot-dirs used by agents
        # (.github, .cursor, .vscode, .agents, .claude, .gemini).
        dirnames[:] = sorted(d for d in dirnames if d not in excludes)
        current = Path(dirpath)
        for filename in sorted(filenames):
            full = current / filename
            if full.is_symlink() and not full.exists():
                continue
            item = _build_discovered(full, target)
            if item is not None:
                discovered.append(item)

    return discovered
