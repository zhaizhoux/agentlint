"""Command-line interface for agentlint."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from agentlint import __version__
from agentlint.models import Severity
from agentlint.reporters import (
    format_budget,
    format_json,
    format_rules,
    format_sarif,
    format_text,
)
from agentlint.scanner import scan_path

_KNOWN_SUBCOMMANDS = frozenset({"check", "budget", "rules"})


def _use_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _add_scan_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository directory or single config file to scan (default: .)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--fail-on",
        choices=("error", "warning", "info"),
        default="error",
        help="Minimum finding severity that exits non-zero (default: error)",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Rule ID to ignore (repeatable or comma-separated, e.g. --ignore AGL302)",
    )
    parser.add_argument(
        "--max-file-tokens",
        type=int,
        default=None,
        help="Override per-file always-loaded token budget",
    )
    parser.add_argument(
        "--max-total-tokens",
        type=int,
        default=None,
        help="Override combined always-loaded token budget",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color output",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="agentlint",
        description=(
            "Zero-dependency security scanner, spec linter, and context-budget profiler "
            "for AI coding agent configs (AGENTS.md, CLAUDE.md, SKILL.md, mcp.json, CI workflows)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"agentlint {__version__}")

    subparsers = parser.add_subparsers(dest="command")

    check_parser = subparsers.add_parser(
        "check",
        help="Scan a directory or file for security, spec, reference, and budget issues",
    )
    _add_scan_options(check_parser)

    budget_parser = subparsers.add_parser(
        "budget",
        help="Show estimated context-window token usage across discovered agent files",
    )
    _add_scan_options(budget_parser)

    subparsers.add_parser("rules", help="List all built-in lint rules")
    return parser


def _normalize_argv(argv: Sequence[str]) -> list[str]:
    """Allow shorthand `agentlint .` or `agentlint --format json .` as aliases for `check`."""
    args = list(argv)
    if not args:
        return ["check", "."]
    first = args[0]
    if first in _KNOWN_SUBCOMMANDS or first in {"-h", "--help", "--version"}:
        return args
    return ["check", *args]


def _parse_ignores(raw_ignores: list[str]) -> set[str]:
    ignored: set[str] = set()
    for entry in raw_ignores:
        for part in entry.split(","):
            cleaned = part.strip().upper()
            if cleaned:
                ignored.add(cleaned)
    return ignored


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning process exit code (0=clean, 1=findings, 2=usage/path error)."""
    parser = build_parser()
    normalized = _normalize_argv(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(normalized)

    if args.command == "rules":
        print(format_rules())
        return 0

    try:
        report = scan_path(
            args.path,
            ignore=_parse_ignores(args.ignore),
            max_file_tokens=args.max_file_tokens,
            max_total_tokens=args.max_total_tokens,
        )
    except FileNotFoundError as exc:
        print(f"agentlint: error: {exc}", file=sys.stderr)
        return 2

    color = _use_color(args.no_color)

    if args.command == "budget":
        if args.format == "json":
            print(format_json(report))
        else:
            print(format_budget(report, color=color))
        return 0

    if args.format == "json":
        print(format_json(report))
    elif args.format == "sarif":
        print(format_sarif(report, version=__version__))
    else:
        print(format_text(report, color=color))

    fail_level = Severity(args.fail_on)
    return 1 if report.should_fail(fail_level) else 0
