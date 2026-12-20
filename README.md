# agentlint

**Zero-dependency static security scanner, spec linter, and context-budget profiler for AI coding agent configs.**

[中文文档](README_CN.md)

Modern repositories ship a growing surface of AI agent instructions and automation: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/*`, `SKILL.md`, `.mcp.json`, and AI agent GitHub Actions workflows. `agentlint` audits all of them in milliseconds using only the Python 3.10+ standard library—no LLM calls, no third-party runtime packages, and native SARIF 2.1.0 output for GitHub Code Scanning.

## Core Features

- **Prompt-Injection & Unicode Defense (`AGL001`–`AGL002`)** — Flags invisible zero-width/bidi/tag characters, hidden HTML comment directives, instruction-override phrases, and secret-exfiltration shell patterns.
- **MCP Supply-Chain & Credential Audit (`AGL003`–`AGL005`, `AGL303`)** — Catches hardcoded tokens in `.mcp.json` / `mcp.json` / `claude_desktop_config.json`, unpinned `npx -y` or `uvx` runners, plaintext remote HTTP URLs, root filesystem mounts, and permission-bypassing flags.
- **AI Agent CI Workflow Hardening (`AGL101`–`AGL103`)** — Detects unguarded public triggers (`issues`, `issue_comment`, `pull_request_target`) on AI coding agent GitHub Actions, overly broad `permissions`, and mutable `@main`/`@master` action refs.
- **Agent Skill & Reference Integrity (`AGL201`–`AGL203`, `AGL301`–`AGL302`)** — Validates `SKILL.md` YAML frontmatter, naming conventions, broken local file links, and cross-harness root instruction drift (`AGENTS.md` vs. `CLAUDE.md`).
- **Context-Window Token Budget Profiling (`AGL401`–`AGL402`)** — Measures per-file and combined always-loaded token footprint deterministically so repo instructions do not silently starve agent context windows.

## Quick Start

Run directly with [`uvx`](https://docs.astral.sh/uv/) (zero setup):

```bash
uvx --from git+https://github.com/zhaizhoux/agentlint.git agentlint .
```

Or install with `pip`:

```bash
pip install git+https://github.com/zhaizhoux/agentlint.git
agentlint check .
agentlint budget .
agentlint rules
```

## Real CLI Output

Scanning a repository containing common misconfigurations:

```text
$ agentlint check --no-color .
ERROR .claude/skills/deploy-helper/SKILL.md:2:1 [AGL202] Skill name 'wrong-skill-name' does not match parent directory 'deploy-helper'
      hint: Rename either the frontmatter `name` or directory so both are 'wrong-skill-name'.
ERROR .github/workflows/claude-triage.yml:3:1 [AGL101] AI agent workflow triggers on public `issue_comment` event without an explicit author_association or permission guard
      hint: Gate execution on `github.event.*.author_association` (e.g. OWNER/MEMBER/COLLABORATOR) so external issues cannot steer CI secrets.
ERROR .mcp.json:14:1 [AGL003] MCP server 'internal-api' embeds a hardcoded literal Bearer credential in 'Authorization'
      hint: Reference an environment variable (e.g. `${MY_API_KEY}`) instead of a literal secret.
ERROR AGENTS.md:3:37 [AGL001] Hidden Unicode character U+200B (ZERO WIDTH SPACE) detected
      hint: Strip invisible zero-width, bidi override, and tag characters.
WARN  .claude/skills/deploy-helper/SKILL.md:2:1 [AGL203] Skill 'wrong-skill-name' description is very short (7 chars)
      hint: Describe both what the skill does and when agents should activate it.
WARN  .github/workflows/claude-triage.yml:5:1 [AGL102] AI agent workflow grants `permissions: write-all`
      hint: Replace `write-all` with minimal scoped permissions (e.g. `contents: read`).
WARN  .github/workflows/claude-triage.yml:10:1 [AGL103] Workflow pins `anthropics/claude-code-action` to mutable branch ref `@main`
      hint: Pin third-party actions to a specific release tag or full 40-char commit SHA.
WARN  .mcp.json:3:1 [AGL004] MCP server 'filesystem' runs unpinned npm package '@modelcontextprotocol/server-filesystem' via npx
      hint: Pin an explicit version (e.g. `@modelcontextprotocol/server-filesystem@1.2.3`) to prevent supply-chain drift.
WARN  .mcp.json:3:1 [AGL005] MCP server 'filesystem' exposes filesystem root '/'
      hint: Restrict filesystem MCP servers to a specific workspace directory.
WARN  .mcp.json:12:1 [AGL005] MCP server 'internal-api' connects to remote host 'mcp.internal.example.com' over plaintext HTTP
      hint: Use `https://` for non-localhost MCP endpoints to protect tokens and tool payloads.
WARN  AGENTS.md:4:20 [AGL301] Broken relative reference `docs/missing-arch.md` (file not found)
      hint: Update or remove the broken path so agents do not chase stale files.
INFO  AGENTS.md:1:1 [AGL302] Multiple independent root instruction files detected (AGENTS.md, CLAUDE.md)
      hint: Keep one canonical file (e.g. `AGENTS.md`) and symlink or reference it from secondary harness files to prevent rule drift.

Summary: 5 file(s) scanned | 4 error(s), 7 warning(s), 1 info | ~52 / 12,000 always-loaded tokens
```

Context budget breakdown:

```text
$ agentlint budget --no-color .
FILE                                   KIND         SCOPE             BYTES   ~TOKENS
-------------------------------------------------------------------------------------
.mcp.json                              mcp_config   on-demand           355       102
.github/workflows/claude-triage.yml    ci_workflow  on-demand           188        54
AGENTS.md                              instruction  always-loaded       127        36
.claude/skills/deploy-helper/SKILL.md  skill        on-demand            96        32
CLAUDE.md                              instruction  always-loaded        62        16
-------------------------------------------------------------------------------------
Always-loaded total: ~52 / 12,000 tokens (0.4%)
```

## Supported Files

| Artifact Type | Discovered Paths |
| --- | --- |
| Agent instructions | `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.github/copilot-instructions.md`, `.cursor/rules/*.{md,mdc}`, `.github/instructions/*.instructions.md` |
| Agent skills | `**/SKILL.md` |
| MCP configs | `.mcp.json`, `mcp.json`, `claude_desktop_config.json` (root or `.cursor/`, `.vscode/`, `.claude/`, `.gemini/`) |
| Agent CI workflows | `.github/workflows/*.{yml,yaml}` |

## Built-in Rules

| Rule | Severity | Category | Summary |
| --- | --- | --- | --- |
| `AGL001` | `error` | security | Hidden zero-width, tag, or bidi Unicode characters |
| `AGL002` | `error` | security | Prompt-injection overrides, covert HTML directives, or secret exfiltration |
| `AGL003` | `error` | security | Hardcoded secret or credential in MCP config |
| `AGL004` | `warning` | security | Unpinned `npx` / `uvx` package runner in MCP config |
| `AGL005` | `warning` | security | Plaintext remote HTTP MCP URL, root mount (`/`), or permission-bypass flags |
| `AGL101` | `error` | ci | Unguarded public trigger (`issues`/`issue_comment`/`pull_request_target`) on AI agent workflow |
| `AGL102` | `warning` | ci | Missing or overly broad `permissions:` in AI agent workflow |
| `AGL103` | `warning` | ci | Floating `@main` / `@master` branch ref on AI agent GitHub Action |
| `AGL201` | `error` | skill | Missing or malformed `SKILL.md` YAML frontmatter |
| `AGL202` | `error` | skill | Invalid `SKILL.md` `name`/`description` or directory mismatch |
| `AGL203` | `warning` | skill | `SKILL.md` description too short or overly verbose |
| `AGL301` | `warning` | reference | Broken relative Markdown file link in instructions or skills |
| `AGL302` | `info` | reference | Multiple independent root instruction files (cross-harness drift risk) |
| `AGL303` | `error` | reference | Malformed MCP JSON or server missing both `command` and `url` |
| `AGL401` | `warning` | budget | Always-loaded instruction file exceeds per-file token budget (default: `4000`) |
| `AGL402` | `warning` | budget | Combined always-loaded instructions exceed total token budget (default: `12000`) |

## Configuration

Configure via `.agentlint.json` or `[tool.agentlint]` in `pyproject.toml`:

```toml
[tool.agentlint]
ignore = ["AGL302"]
exclude = ["vendor", "third_party"]
max_file_tokens = 3000
max_total_tokens = 10000
```

CLI flags (`--fail-on warning`, `--ignore AGL302`, `--max-file-tokens`, `--format json|sarif`) override config files.

## GitHub Actions & Code Scanning (SARIF)

```yaml
name: Agent Config Audit
on: [push, pull_request]
permissions:
  contents: read
  security-events: write

jobs:
  agentlint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/zhaizhoux/agentlint.git
      - run: agentlint check --format sarif . > agentlint.sarif
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: agentlint.sarif
```

## Architecture & Comparison

```text
discover_files() -> [security | mcp_config | ci_workflows | skills | references | budget] -> text / json / sarif
```

| Capability | General Markdown / Secret Linters | LLM-as-a-Judge Scanners | `agentlint` |
| --- | --- | --- | --- |
| Zero runtime dependencies & offline execution | Varies | No (API key + latency) | Yes (Python stdlib only) |
| Agent-specific checks (`SKILL.md`, `.mcp.json`, AI CI) | No | Partial | Yes (16 focused rules) |
| Deterministic CI exit codes & SARIF 2.1.0 | Partial | Non-deterministic | Yes |
| Always-loaded context-window budget table | No | No | Yes |

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
mypy src
pytest -v
```

## License

[MIT](LICENSE)
