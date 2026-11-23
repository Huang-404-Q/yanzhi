# 研值 YanZhi v0.1.0 第三轮打包复核

未发现仍有实际影响的 P0。剩余 3 项 P1，涉及安装说明、锁定启动及可选依赖、共享研报的 CLI 回退。

## 第二轮 P0/P1 逐项复核

| 第二轮复核项 | 状态 | 本轮证据 |
| --- | --- | --- |
| P0.1 Codex MCP 绑定与根变量 | FIXED | `mcpServers` 显式指向 `./.codex-plugin/mcp.json`。Codex 用 `${PLUGIN_ROOT}`，Claude 用 `${CLAUDE_PLUGIN_ROOT}`，项目路径各自占一个 `args` 元素。Codex 本地读取原清单发现一个 `yanzhi-data`，用不同服务名复测时只发现显式绑定文件里的服务。[Codex 清单](../.codex-plugin/plugin.json#L17) · [Codex MCP](../.codex-plugin/mcp.json#L5) · [Claude MCP](../.mcp.json#L5) |
| P1.1 marketplace 与本地、远程安装 | STILL BROKEN | Codex 0.170.0 可直接读取当前 `.claude-plugin/marketplace.json`，两端 CLI 都接受本地路径和 `owner/repo`。README 的两条命令仍解析失败，且缺实际远程坐标。见 P1-A。[marketplace](../.claude-plugin/marketplace.json#L10) · [README](../README.md#L28) |
| P1.2 Claude 快捷命令首参、引用与命名空间 | FIXED | 两命令继续用 `$ARGUMENTS`，取首个证券代码并保留显式市场标识。报告优先调用 MCP，CLI 模板将插件路径和代码分别加引号，未把整段输入传入 shell。Bash 与 PowerShell 均能解析该模板，Claude 校验发现两个带 `yanzhi:` 前缀的命令。[速览命令](../commands/stock.md#L6) · [报告命令](../commands/report.md#L6) |
| P1.3 首启依赖与握手自检 | PARTIAL | 默认仍只选 AKShare，README 已说明 CLI 成功后还要在宿主复验，`sina` 也已注册。MCP 启动仍缺 `--locked`，离线示例会尝试同步默认 extra。见 P1-B。[Codex MCP](../.codex-plugin/mcp.json#L5) · [首次自检](../README.md#L154) · [适配器注册](../gateway/yanzhi_gateway/registry.py#L22) |
| P1.4 Python、锁文件与可选 extra | PARTIAL | `uv lock --check --offline` 通过，锁中含 Python 版本分支。README 手工安装绕过锁，也没有针对实际插件副本启用 Tushare 的完整步骤。Python 3.10 和依赖下限本轮未运行。见 P1-B。[项目约束](../gateway/pyproject.toml#L6) · [锁定分支](../gateway/uv.lock#L2552) · [依赖步骤](../README.md#L46) |
| P1.5 HTML 入口跨宿主与 shell | PARTIAL | 共享 skill 与 Claude 命令都优先调用 `generate_report`。fixture stdio 调用生成了演示 HTML 和双摘要。共享 skill 的 CLI 回退仍有未引用的参数占位符，并依赖调用方当前目录可写。见 P1-C。[共享 skill](../skills/stock-snapshot/SKILL.md#L87) · [MCP 报告工具](../gateway/yanzhi_gateway/server.py#L201) |
| P1.6 独立 wheel 缺 fixture | FIXED | `600519.json` 已移入 Hatchling wheel 选定的 `yanzhi_gateway` 包树，适配器从包内 `fixtures/` 读取。仅复制包树到带空格路径后，离线 `get_quote` 和研报调用均通过。实际 wheel 构建因所用环境缺少 Hatchling 中止，未检验归档内容。[wheel 范围](../gateway/pyproject.toml#L20) · [fixture 文件](../gateway/yanzhi_gateway/fixtures/600519.json) · [加载路径](../gateway/yanzhi_gateway/adapters/fixture.py#L11) |
| Codex 实验性口径 | PARTIAL | 安装标题明确标为「实验性，尚未实机验证」，当前状态也列出实机验收缺口。首页仍声称「全端可用」「都能装」。见 P1-A。[首页](../README.md#L11) · [当前状态](../README.md#L26) · [Codex 安装](../README.md#L37) |

## 剩余 P1

### P1-A · README 的本地和远程安装入口仍不可直接执行

两端 `marketplace add <本仓库路径或 owner/repo>` 原样送入 Bash 和 PowerShell 解析均失败。应给出从仓库根运行的已引用本地命令，例如 Bash 下的 `claude plugin marketplace add "$PWD"` 和 `codex plugin marketplace add "$PWD"`，随后分别安装 `yanzhi@yanzhi`。远程段应使用实际发布坐标，或说明当前文档只提供本地安装。Codex 当前清单已使用独立配置，README 的故障处理仍要求替换根 `.mcp.json`，会把 Claude 使用的变量换成 Codex 变量，也可能改不到已加载副本。应删除该操作，并把首页的安装承诺与实验性状态统一。[首页](../README.md#L11) · [安装与故障处理](../README.md#L28) · [清单绑定](../.codex-plugin/plugin.json#L17)

### P1-B · 默认启动和依赖说明未落实锁定与离线条件

两份 MCP 配置直接 `uv run --extra akshare`，元数据与锁漂移时允许重新求解。README 的 `uv pip install -e` 独立解析依赖，只作用于指定的源码虚拟环境，不能为宿主加载的其他插件副本启用 Tushare。现有「离线」示例的 `--adapter fixture` 只切换数据源，`uv run` 仍会同步 AKShare。Python 3.13.7 下 `uv sync --dry-run --locked --offline` 的空环境计划分别需要 30 个基础包、52 个含 AKShare 的包、56 个含两个 extra 的包。应给两端增加锁定启动，并说明用实际加载的 `gateway` 预热环境、宿主进程可见的 `uv` 和 token、可写缓存，以及已预热时以基础依赖运行离线 fixture。宿主 stdio 握手仍需在实际安装路径中验收。[Claude MCP](../.mcp.json#L5) · [Codex MCP](../.codex-plugin/mcp.json#L5) · [手工依赖步骤](../README.md#L46) · [离线示例](../README.md#L154) · [缓存路径](../gateway/yanzhi_gateway/cache.py#L13)

### P1-C · 共享研报的 CLI 回退仍可能无法执行或写出文件

共享模板的 `--symbol <代码>` 原样在 Bash 和 PowerShell 中均解析失败。若替换为合法代码，`--project` 只选择 uv 项目，CLI 仍默认写调用方目录下的 `reports/`，调用方不可写时会失败。应复用 Claude 命令里带引号的校验后代码，并为两个 CLI 回退指定可写的绝对 `--out` 路径。MCP 入口默认写入 `~/.yanzhi/reports`。[共享模板](../skills/stock-snapshot/SKILL.md#L89) · [Claude 回退模板](../commands/report.md#L18) · [CLI 输出](../gateway/yanzhi_gateway/report.py#L720) · [MCP 输出](../gateway/yanzhi_gateway/server.py#L222)

## 验证范围

全程离线，未注册 marketplace 或安装插件、依赖。Claude Code 2.1.328 本地校验通过。Codex 0.170.0 的 `plugin/read` 返回 `installed: false`，验证了清单发现和显式绑定优先级。宿主加载时的变量展开与握手仍未实测。uv 0.11.15 离线锁检通过，共解析 84 个包。已有 MCP SDK 2.3.0 环境完成 `initialize`（协议 `2025-11-25`）、`tools/list`（6 项）、fixture 行情及 `complete` 演示研报。wheel 使用 `--offline --no-build-isolation` 尝试构建，因缺少 Hatchling 未产出。PowerShell 语法检查使用工具回退的 5.1，另以本机 Git Bash 检查相同命令。
