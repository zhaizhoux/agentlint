"""Tests for MCP config validation (AGL003, AGL004, AGL005, AGL303)."""

from __future__ import annotations

import json
from pathlib import Path

from agentlint.scanner import scan_path


def test_detects_hardcoded_secret_and_unpinned_npx_and_plaintext_http(tmp_path: Path) -> None:
    synthetic_key = "sk-" + "test" + "A1B2C3D4E5F6G7H8I9J0"
    cfg = {
        "mcpServers": {
            "files": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/"],
                "env": {"OPENAI_API_KEY": synthetic_key},
            },
            "remote": {
                "url": "http://mcp.example.com/sse",
                "headers": {"Authorization": "Bearer " + "x" * 24},
            },
        }
    }
    (tmp_path / ".mcp.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    report = scan_path(tmp_path)
    ids = {f.rule_id for f in report.findings}
    assert {"AGL003", "AGL004", "AGL005"} <= ids
    assert report.error_count >= 2


def test_accepts_pinned_mcp_with_env_placeholder_and_localhost_http(tmp_path: Path) -> None:
    cfg = {
        "mcpServers": {
            "pinned-npm": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem@0.6.2", "./workspace"],
                "env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"},
            },
            "pinned-uvx": {
                "command": "uvx",
                "args": ["mcp-server-git==0.6.1", "--repository", "."],
            },
            "local-dev": {
                "url": "http://localhost:8080/mcp",
            },
        }
    }
    (tmp_path / "mcp.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    report = scan_path(tmp_path)
    assert report.findings == []


def test_flags_malformed_json_and_missing_command_or_url(tmp_path: Path) -> None:
    (tmp_path / ".mcp.json").write_text("{broken json", encoding="utf-8")
    report = scan_path(tmp_path)
    assert [f.rule_id for f in report.findings] == ["AGL303"]

    (tmp_path / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"empty": {"args": []}}}), encoding="utf-8"
    )
    report2 = scan_path(tmp_path)
    assert [f.rule_id for f in report2.findings] == ["AGL303"]


def test_flags_dangerous_permission_bypass_flag_and_unpinned_uvx(tmp_path: Path) -> None:
    cfg = {
        "servers": {
            "runner": {
                "command": "uvx",
                "args": ["some-mcp-server", "--dangerously-skip-permissions"],
            }
        }
    }
    vscode = tmp_path / ".vscode"
    vscode.mkdir()
    (vscode / "mcp.json").write_text(json.dumps(cfg), encoding="utf-8")

    report = scan_path(tmp_path)
    ids = {f.rule_id for f in report.findings}
    assert {"AGL004", "AGL005"} <= ids
