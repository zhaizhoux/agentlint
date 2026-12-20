"""Checks for MCP configuration files (mcp.json, .mcp.json, claude_desktop_config.json)."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from agentlint.models import DiscoveredFile, Finding, Severity

_SECRET_VALUE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}\b"), "API secret key (`sk-...`)"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "GitHub fine-grained PAT"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key ID"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "Google API key"),
    (re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{16,}\b"), "Slack token"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"), "literal Bearer credential"),
)

_SENSITIVE_KEY_RE = re.compile(
    r"(?:API_KEY|SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE_KEY|AUTH)", re.IGNORECASE
)
_ENV_PLACEHOLDER_RE = re.compile(
    r"^\s*(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|<[^>]+>|YOUR_[A-Z0-9_]+|REPLACE_ME|changeme)\s*$",
    re.IGNORECASE,
)

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "0.0.0.0"})
_DANGEROUS_FLAGS = frozenset(
    {
        "--dangerously-skip-permissions",
        "--allow-all",
        "--no-sandbox",
        "--disable-auth",
    }
)


def _find_line(text: str, needle: str) -> int:
    if not needle:
        return 1
    idx = text.find(needle)
    if idx < 0:
        return 1
    return text.count("\n", 0, idx) + 1


def _is_pinned_npm_pkg(spec: str) -> bool:
    # Scoped: @scope/pkg@1.2.3 ; Unscoped: pkg@1.2.3
    if spec.startswith("@"):
        parts = spec.split("@")
        return len(parts) >= 3 and bool(parts[-1]) and parts[-1] not in {"latest", "next"}
    if "@" in spec:
        ver = spec.rsplit("@", 1)[-1]
        return bool(ver) and ver not in {"latest", "next"}
    return False


def _is_pinned_python_pkg(spec: str) -> bool:
    return "==" in spec or "@" in spec


def _check_secret_value(
    item: DiscoveredFile,
    text: str,
    server_name: str,
    key: str,
    value: str,
) -> Finding | None:
    if not value or _ENV_PLACEHOLDER_RE.match(value):
        return None
    for pat, label in _SECRET_VALUE_PATTERNS:
        if pat.search(value):
            return Finding(
                rule_id="AGL003",
                severity=Severity.ERROR,
                message=f"MCP server '{server_name}' embeds a hardcoded {label} in '{key}'",
                path=item.rel_path,
                line=_find_line(text, f'"{key}"'),
                hint=(
                    "Reference an environment variable (e.g. `${MY_API_KEY}`) "
                    "instead of a literal secret."
                ),
            )
    if (
        _SENSITIVE_KEY_RE.search(key)
        and len(value) >= 16
        and "${" not in value
        and "$" not in value
    ):
        return Finding(
            rule_id="AGL003",
            severity=Severity.ERROR,
            message=f"MCP server '{server_name}' sets a literal secret-like value for '{key}'",
            path=item.rel_path,
            line=_find_line(text, f'"{key}"'),
            hint=(
                f"Use an environment variable placeholder like `${{{key}}}` "
                "rather than committing secrets."
            ),
        )
    return None


def _extract_servers(data: dict[str, Any]) -> dict[str, Any] | None:
    for container_key in ("mcpServers", "servers"):
        servers = data.get(container_key)
        if isinstance(servers, dict):
            return servers
    return None


def check_mcp_config(item: DiscoveredFile, text: str) -> list[Finding]:
    """Validate MCP JSON configs for syntax, hardcoded secrets, unpinned runners, and security."""
    findings: list[Finding] = []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        return [
            Finding(
                rule_id="AGL303",
                severity=Severity.ERROR,
                message=f"Invalid JSON in MCP config: {exc.msg}",
                path=item.rel_path,
                line=exc.lineno,
                column=exc.colno,
                hint="Fix the JSON syntax error so MCP clients can load this configuration.",
            )
        ]

    if not isinstance(parsed, dict):
        return [
            Finding(
                rule_id="AGL303",
                severity=Severity.ERROR,
                message="MCP config root must be a JSON object",
                path=item.rel_path,
                line=1,
            )
        ]

    servers = _extract_servers(parsed)
    if servers is None:
        return []

    for server_name, raw_cfg in servers.items():
        if not isinstance(raw_cfg, dict):
            findings.append(
                Finding(
                    rule_id="AGL303",
                    severity=Severity.ERROR,
                    message=f"MCP server '{server_name}' entry must be a JSON object",
                    path=item.rel_path,
                    line=_find_line(text, f'"{server_name}"'),
                )
            )
            continue

        command = raw_cfg.get("command")
        url = raw_cfg.get("url")
        args = raw_cfg.get("args", [])

        if not command and not url:
            findings.append(
                Finding(
                    rule_id="AGL303",
                    severity=Severity.ERROR,
                    message=f"MCP server '{server_name}' defines neither `command` nor `url`",
                    path=item.rel_path,
                    line=_find_line(text, f'"{server_name}"'),
                    hint="Provide a stdio `command` or a remote `url`.",
                )
            )

        # AGL003: Hardcoded secrets in env & headers
        for mapping_key in ("env", "headers"):
            mapping = raw_cfg.get(mapping_key)
            if isinstance(mapping, dict):
                for k, v in mapping.items():
                    if isinstance(v, str):
                        finding = _check_secret_value(item, text, server_name, str(k), v)
                        if finding:
                            findings.append(finding)

        # AGL004: Unpinned npx -y / uvx packages
        if isinstance(command, str) and isinstance(args, list):
            cmd_base = command.rsplit("/", 1)[-1].lower()
            str_args = [str(a) for a in args]
            if cmd_base in {"npx", "npx.cmd"}:
                pkg = next((a for a in str_args if not a.startswith("-")), "")
                if pkg and not _is_pinned_npm_pkg(pkg):
                    findings.append(
                        Finding(
                            rule_id="AGL004",
                            severity=Severity.WARNING,
                            message=(
                                f"MCP server '{server_name}' runs unpinned npm "
                                f"package '{pkg}' via npx"
                            ),
                            path=item.rel_path,
                            line=_find_line(text, f'"{server_name}"'),
                            hint=(
                                f"Pin an explicit version (e.g. `{pkg}@1.2.3`) "
                                "to prevent supply-chain drift."
                            ),
                        )
                    )
            elif cmd_base in {"uvx", "uvx.exe"}:
                pkg = next((a for a in str_args if not a.startswith("-")), "")
                if pkg and not _is_pinned_python_pkg(pkg):
                    findings.append(
                        Finding(
                            rule_id="AGL004",
                            severity=Severity.WARNING,
                            message=(
                                f"MCP server '{server_name}' runs unpinned Python "
                                f"package '{pkg}' via uvx"
                            ),
                            path=item.rel_path,
                            line=_find_line(text, f'"{server_name}"'),
                            hint=f"Pin an explicit version (e.g. `{pkg}==1.2.3`).",
                        )
                    )

            # AGL005: Overly broad args (root mount or permission bypass flags)
            for arg in str_args:
                if arg in _DANGEROUS_FLAGS:
                    findings.append(
                        Finding(
                            rule_id="AGL005",
                            severity=Severity.WARNING,
                            message=f"MCP server '{server_name}' passes dangerous flag '{arg}'",
                            path=item.rel_path,
                            line=_find_line(text, arg),
                            hint=(
                                "Remove permission-bypassing flags and scope tool "
                                "permissions explicitly."
                            ),
                        )
                    )
                elif arg in {"/", "C:\\"}:
                    findings.append(
                        Finding(
                            rule_id="AGL005",
                            severity=Severity.WARNING,
                            message=f"MCP server '{server_name}' exposes filesystem root '{arg}'",
                            path=item.rel_path,
                            line=_find_line(text, f'"{server_name}"'),
                            hint=(
                                "Restrict filesystem MCP servers to a specific workspace directory."
                            ),
                        )
                    )

        # AGL005: Plaintext non-localhost HTTP MCP URL
        if isinstance(url, str) and url.startswith("http://"):
            host = (urlparse(url).hostname or "").lower()
            if host and host not in _LOCAL_HOSTS:
                findings.append(
                    Finding(
                        rule_id="AGL005",
                        severity=Severity.WARNING,
                        message=(
                            f"MCP server '{server_name}' connects to remote host "
                            f"'{host}' over plaintext HTTP"
                        ),
                        path=item.rel_path,
                        line=_find_line(text, url),
                        hint=(
                            "Use `https://` for non-localhost MCP endpoints to protect "
                            "tokens and tool payloads."
                        ),
                    )
                )

    return findings
