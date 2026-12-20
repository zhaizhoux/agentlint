"""Core data models for agentlint findings, discovered artifacts, and reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Severity(str, Enum):
    """Severity level of a lint finding."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    @property
    def rank(self) -> int:
        if self is Severity.ERROR:
            return 3
        if self is Severity.WARNING:
            return 2
        return 1


class FileKind(str, Enum):
    """Classification of discovered AI agent configuration files."""

    INSTRUCTION = "instruction"
    SKILL = "skill"
    MCP_CONFIG = "mcp_config"
    CI_WORKFLOW = "ci_workflow"


@dataclass(frozen=True)
class RuleSpec:
    """Metadata describing a built-in lint rule."""

    rule_id: str
    category: str
    severity: Severity
    title: str
    description: str


@dataclass(frozen=True)
class DiscoveredFile:
    """An AI agent configuration file discovered in the target repository."""

    path: Path
    rel_path: str
    kind: FileKind
    size_bytes: int
    estimated_tokens: int
    always_loaded: bool = False


@dataclass(frozen=True)
class Finding:
    """A single diagnostic produced by a rule check."""

    rule_id: str
    severity: Severity
    message: str
    path: str
    line: int = 1
    column: int = 1
    hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "path": self.path,
            "line": self.line,
            "column": self.column,
        }
        if self.hint:
            data["hint"] = self.hint
        return data


@dataclass
class ScanReport:
    """Aggregated result of scanning a directory or file."""

    root: Path
    files: list[DiscoveredFile] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    total_always_loaded_tokens: int = 0
    max_file_tokens: int = 4000
    max_total_tokens: int = 12000

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity is Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity is Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for f in self.findings if f.severity is Severity.INFO)

    def should_fail(self, fail_on: Severity = Severity.ERROR) -> bool:
        return any(f.severity.rank >= fail_on.rank for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "summary": {
                "files_scanned": len(self.files),
                "errors": self.error_count,
                "warnings": self.warning_count,
                "info": self.info_count,
                "always_loaded_tokens": self.total_always_loaded_tokens,
                "max_file_tokens": self.max_file_tokens,
                "max_total_tokens": self.max_total_tokens,
            },
            "files": [
                {
                    "path": item.rel_path,
                    "kind": item.kind.value,
                    "size_bytes": item.size_bytes,
                    "estimated_tokens": item.estimated_tokens,
                    "always_loaded": item.always_loaded,
                }
                for item in self.files
            ],
            "findings": [f.to_dict() for f in self.findings],
        }
