# Agent Guidelines

`agentlint` is a zero-runtime-dependency Python 3.10+ CLI that audits AI coding agent
configuration files (`AGENTS.md`, `CLAUDE.md`, `SKILL.md`, `mcp.json`, and agent CI workflows).

## Commands

- Run tests: `pytest`
- Lint and format: `ruff check src tests` and `ruff format --check src tests`
- Type check: `mypy src`
- Self-check: `agentlint check --fail-on warning .`

## Conventions

- Keep runtime dependencies empty in [pyproject.toml](pyproject.toml) (Python standard library only).
- Register every new rule in [rules.py](src/agentlint/rules.py) and add unit tests under `tests/`.
- Keep rule checks deterministic and offline so CI runs stay fast and reproducible.
