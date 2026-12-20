# agentlint

**面向 AI 编程 Agent 配置文件的零依赖静态安全扫描器、规范 Linter 与上下文 Token 预算分析器。**

[English Documentation](README.md)

现代代码仓库包含越来越多 AI Agent 配置与自动化文件：`AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.cursor/rules/*`、`SKILL.md`、`.mcp.json` 以及 AI Agent GitHub Actions 工作流。`agentlint` 仅依赖 Python 3.10+ 标准库，在毫秒级内完成离线审计，并原生支持 JSON 与 GitHub Code Scanning SARIF 2.1.0 输出。

## 核心特性

- **Prompt 注入与隐藏字符检测（`AGL001`–`AGL002`）**：识别零宽字符、Unicode 标签/双向控制字符、HTML 注释隐蔽指令、越权提示词覆盖以及环境变量外泄命令。
- **MCP 供应链与凭证审计（`AGL003`–`AGL005`、`AGL303`）**：检查 `.mcp.json` / `mcp.json` / `claude_desktop_config.json` 中的明文密钥、未锁定版本的 `npx -y` / `uvx` 命令、非本机明文 HTTP 端点、根目录挂载以及权限绕过参数。
- **AI Agent CI 工作流加固（`AGL101`–`AGL103`）**：捕获面向公开事件（`issues`、`issue_comment`、`pull_request_target`）且缺乏权限门禁的 AI Agent 工作流、`permissions: write-all` 过宽权限以及 `@main`/`@master` 浮动分支引用。
- **Skill 规范与引用完整性检查（`AGL201`–`AGL203`、`AGL301`–`AGL302`）**：校验 `SKILL.md` YAML Frontmatter、目录命名一致性、失效的相对路径链接，以及 `AGENTS.md` 与 `CLAUDE.md` 多份根指令文件漂移风险。
- **上下文窗口 Token 预算剖析（`AGL401`–`AGL402`）**：确定性估算常驻加载（always-loaded）文件的单文件与总 Token 开销，防止指令膨胀侵占 Agent 上下文窗口。

## 快速开始

使用 [`uvx`](https://docs.astral.sh/uv/) 一行命令直接运行：

```bash
uvx --from git+https://github.com/zhaizhoux/agentlint.git agentlint .
```

或通过 `pip` 安装：

```bash
pip install git+https://github.com/zhaizhoux/agentlint.git
agentlint check .
agentlint budget .
agentlint rules
```

## 真实 CLI 运行示例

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
...
Summary: 5 file(s) scanned | 4 error(s), 7 warning(s), 1 info | ~52 / 12,000 always-loaded tokens
```

Token 预算分布表：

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

## 配置与 CI 集成

支持在 `.agentlint.json` 或 `pyproject.toml` 的 `[tool.agentlint]` 中自定义忽略规则、排除目录及 Token 阈值：

```toml
[tool.agentlint]
ignore = ["AGL302"]
exclude = ["vendor", "third_party"]
max_file_tokens = 3000
max_total_tokens = 10000
```

在 GitHub Actions 中导出 SARIF 接入 Code Scanning：

```bash
agentlint check --format sarif . > agentlint.sarif
```

## 架构概览

```text
discover_files() -> [security | mcp_config | ci_workflows | skills | references | budget] -> text / json / sarif
```

所有规则详情与英文完整文档请参阅 [README.md](README.md)。

## 许可证

[MIT](LICENSE)
