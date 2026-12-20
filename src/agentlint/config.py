"""Configuration loading for agentlint (.agentlint.json and pyproject.toml)."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_MAX_FILE_TOKENS = 4000
DEFAULT_MAX_TOTAL_TOKENS = 12000
DEFAULT_EXCLUDES: tuple[str, ...] = (
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "target",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
)


@dataclass
class LintConfig:
    """Effective runtime configuration for a scan."""

    ignore: set[str] = field(default_factory=set)
    exclude: set[str] = field(default_factory=lambda: set(DEFAULT_EXCLUDES))
    max_file_tokens: int = DEFAULT_MAX_FILE_TOKENS
    max_total_tokens: int = DEFAULT_MAX_TOTAL_TOKENS


def _load_toml_tool_section(pyproject: Path) -> dict[str, Any]:
    if sys.version_info >= (3, 11):
        import tomllib

        try:
            raw = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        tool = raw.get("tool")
        if not isinstance(tool, dict):
            return {}
        section = tool.get("agentlint")
        return section if isinstance(section, dict) else {}
    return {}


def _apply_raw_config(cfg: LintConfig, data: dict[str, Any]) -> None:
    ignore = data.get("ignore")
    if isinstance(ignore, list):
        cfg.ignore.update(str(item).upper() for item in ignore if isinstance(item, str))

    exclude = data.get("exclude")
    if isinstance(exclude, list):
        cfg.exclude.update(str(item) for item in exclude if isinstance(item, str))

    max_file = data.get("max_file_tokens")
    if isinstance(max_file, int) and max_file > 0:
        cfg.max_file_tokens = max_file

    max_total = data.get("max_total_tokens")
    if isinstance(max_total, int) and max_total > 0:
        cfg.max_total_tokens = max_total


def load_config(root: Path) -> LintConfig:
    """Load configuration from `.agentlint.json` or `[tool.agentlint]` in `pyproject.toml`."""
    cfg = LintConfig()
    search_dir = root if root.is_dir() else root.parent

    pyproject = search_dir / "pyproject.toml"
    if pyproject.is_file():
        _apply_raw_config(cfg, _load_toml_tool_section(pyproject))

    json_cfg = search_dir / ".agentlint.json"
    if json_cfg.is_file():
        try:
            parsed = json.loads(json_cfg.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            parsed = None
        if isinstance(parsed, dict):
            _apply_raw_config(cfg, parsed)

    return cfg
