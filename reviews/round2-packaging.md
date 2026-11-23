# 研值 YanZhi v0.1.0 第二轮插件打包审查

**结论。** Claude 清单和 marketplace 通过本机校验，两个快捷命令的首参与命名空间已修复。默认 MCP 只安装 AKShare，`gateway/uv.lock` 与项目声明一致。Codex 的独立配置已补上，但默认安装路径仍缺 MCP 配置绑定，保留 1 项 P0。Codex 应继续标为实验性，双端发布验收均有待完成。

## 第一轮逐项复核

| 第一轮问题 | 状态 | 本轮证据 |
| --- | --- | --- |
| P0.1 Codex 使用 Claude 专用 MCP 路径变量 | PARTIAL | 新的 Codex 配置使用 `${PLUGIN_ROOT}/gateway`，但 Codex 清单未引用它，根 `.mcp.json` 仍使用 `${CLAUDE_PLUGIN_ROOT}`。[Codex MCP](../.codex-plugin/mcp.json#L8) · [Codex 清单](../.codex-plugin/plugin.json#L16) · [根 MCP](../.mcp.json#L8) |
| P1.1 Codex marketplace 兼容路径及远程分发 | NOT FIXED | 仍依赖 Claude marketplace 的兼容入口。两端只给出未引用的路径占位符和 `owner/repo` 模板，未提供实际远程发行地址。[安装步骤](../README.md#L28) · [marketplace](../.claude-plugin/marketplace.json#L10) |
| P1.2 Claude 快捷命令入口与首参 | FIXED | 两命令均使用 `$ARGUMENTS`，要求提取首个合法代码并处理缺参。报告模板分别引用项目路径与已校验的代码，原始整段输入不进入 shell 命令。README 使用 `/yanzhi:stock` 和 `/yanzhi:report`。[stock](../commands/stock.md#L6) · [report](../commands/report.md#L6) · [README 使用](../README.md#L59) |
| P1.3 首次启动同步两个 extra | PARTIAL | 两份 MCP 配置均只声明 `--extra akshare`，锁文件新增且通过检查。首次启动仍自动同步，README 未覆盖安装副本预热、空缓存、可写目录和握手诊断。[根 MCP](../.mcp.json#L5) · [锁文件](../gateway/uv.lock#L1) · [依赖步骤](../README.md#L46) |
| P1.4 Python 与依赖下限 | PARTIAL | SDK 和两项 extra 已加大版本上限，锁内有 Python 版本分支。手工安装仍绕过锁，Python 3.10 与声明的 SDK、适配器最低版本仍缺实测。[项目依赖](../gateway/pyproject.toml#L6) · [锁定的项目依赖](../gateway/uv.lock#L2552) |
| P1.5 HTML 入口耦合 Claude 路径与 shell | PARTIAL | Claude 报告命令只装 AKShare，并要求反馈绝对路径和双摘要。共享 skill 仍使用 Claude 路径变量、两个 extra 和相对输出路径，README 仍依赖源码根目录。[Claude 命令](../commands/report.md#L10) · [共享 skill](../skills/stock-snapshot/SKILL.md#L85) · [报告示例](../README.md#L70) |
| P1.6 独立 wheel 缺 fixture | NOT FIXED | wheel 范围仍只有 `yanzhi_gateway`，fixture 仍在包外。随源码安装可用，独立 wheel 的演示功能仍缺数据。[wheel 配置](../gateway/pyproject.toml#L24) · [fixture 定位](../gateway/yanzhi_gateway/adapters/fixture.py#L11) |
| P2.1 根清单用途及版本来源 | NOT FIXED | 各处仍一致为 `0.1.0`。README 把根文件列为多端清单，它仍缺标准 Agent Plugins `$schema`，且用途未说明。[根清单](../plugin.json#L1) · [README 架构](../README.md#L109) |
| P2.2 wheel 许可正文 | NOT FIXED | `Apache-2.0` 声明一致。`gateway/` 构建配置仍用旧式 `license.text`，未指定打包许可正文。[项目元数据](../gateway/pyproject.toml#L1) · [LICENSE](../LICENSE) |
| P2.3 发布内容与忽略规则 | NOT FIXED | `.gitignore` 仍只约束 Git，工作目录已有 `.venv/`、`.yanzhi/` 和 `reports/`。未见发布文件清单，目录复制仍须从干净检出或明确的 staging 目录进行。[忽略规则](../.gitignore#L1) |

## 清单和占位符

- **Claude Code。** 2.1.328 的 `plugin validate --json` 对插件清单、marketplace、仓库目录均返回成功。`source: "./"` 指到插件根，发现一个 `yanzhi-data`、一个 skill 和两个带 `yanzhi:` 前缀的命令。目录上架检查仅提示缺图标。发行包的插件 stdio 路径支持 `${CLAUDE_PLUGIN_ROOT}`，替换后项目路径仍是单个 `args` 元素，JSON 内无需额外嵌套引号。项目级 `.mcp.json` 直接加载时缺少插件根上下文。[Claude 清单](../.claude-plugin/plugin.json#L1) · [marketplace](../.claude-plugin/marketplace.json#L1) · [MCP 参数](../.mcp.json#L5)
- **Codex。** `.codex-plugin/plugin.json` 的名称、版本和兼容元数据类型合理，`skills: "./skills/"` 指向现有目录。`interface` 类型可静态检查，卡片和分类未实测。0.170.0 的发行包含 `.claude-plugin/marketplace.json` 兼容发现路径，标准 Agent Plugins 根清单需要 `$schema`。README 安装小节明确标为「实验性，尚未实机验证」，首页「全端可用」「都能装」应同步改为候选支持。[Codex 清单](../.codex-plugin/plugin.json#L1) · [根清单](../plugin.json#L1) · [README 状态](../README.md#L3) · [Codex 安装](../README.md#L37)
- **Frontmatter 与参数。** `stock-snapshot` 与目录同名，14 字符，描述为 91 字符，说明用途和触发条件。两个命令的 `description`、`argument-hint` 都是字符串，提示字段本身不校验输入。Claude 2.1.328 的分发代码直接用数字索引参数数组，`$1` 取第二项，现有 `$ARGUMENTS` 规避了这个问题。报告模板的双引号用于 Bash，PowerShell 中直接复制 `${CLAUDE_PLUGIN_ROOT}` 会按 PowerShell 变量读取，独立脚本从进程环境读取时应使用 `$env:CLAUDE_PLUGIN_ROOT` 或传绝对路径。[skill](../skills/stock-snapshot/SKILL.md#L1) · [速览命令](../commands/stock.md#L1) · [报告命令](../commands/report.md#L1)

## 剩余 P0 / P1

### P0 · Codex 默认安装仍无法依赖网关上线

新文件 `.codex-plugin/mcp.json` 未由 `mcpServers` 绑定，本机发行包的发现证据指向根 `.mcp.json`。Codex 0.170.0 的 Agent Plugins MCP 路径识别 `${PLUGIN_ROOT}` 和 `${PLUGIN_DATA}`，`CLAUDE_PLUGIN_ROOT` 的可见引用属于 hook 环境。预计兼容加载若读取根 `.mcp.json`，网关会收到无效的项目路径或配置在启动前被拒绝。README 建议改仓库根文件，可能改不到安装副本，也会影响 Claude 之后从同一源码安装。建议在 Codex 清单显式绑定 `"mcpServers": "./.codex-plugin/mcp.json"`，实测兼容层的展开和优先级。仍需手工接入时，给出 Codex `[mcp_servers.yanzhi-data]` 的配置步骤和网关绝对路径，并验收同名服务只加载一次。[Codex 清单](../.codex-plugin/plugin.json#L16) · [Codex MCP](../.codex-plugin/mcp.json#L1) · [Claude MCP](../.mcp.json#L1) · [README 修复指引](../README.md#L44)

### P1 · 本地安装与首次握手的 README 步骤不可直接验收

- 两端 `marketplace add <本仓库路径或 owner/repo>` 的尖括号会被 shell 解析。分列本地带引号的目录命令和实际发布后的远程命令，标出 Claude、Codex 验收版本。Codex 0.170.0 的本机帮助确认有 `codex plugin add yanzhi@yanzhi`，可和 `/plugins` 并列。本机 Windows PowerShell 的执行策略为 `Restricted`，裸命令命中被拦截的 `.ps1`，npm 安装的 `.cmd` 或原生二进制可用于该环境。[Claude 和 Codex 安装](../README.md#L28) · [marketplace](../.claude-plugin/marketplace.json#L10)
- `uv` 必须在客户端进程的 `PATH`，首启须能写项目环境和 SQLite 缓存。Python 选择、下载/代理、缺对应平台的 wheel、隔离构建依赖 `hatchling`、目录权限和启动超时都可能发生在 stdio 握手前。现有 MCP 启动缺 `--locked` 或 `--frozen`，遇到锁与元数据漂移时可改写锁或重解。建议从实际加载的插件根对 `gateway` 执行 `uv sync --locked --extra akshare --python 3.13` 预热，启动参数也按锁运行。区分解释器缺失、依赖下载失败、缓存打开失败与 MCP 超时。安装章节的 `.venv/Scripts/python.exe` 是 Windows 路径，开发段的 `../.venv` 也与前面创建的 `gateway/.venv` 不一致。[MCP 启动](../.mcp.json#L4) · [依赖步骤](../README.md#L46) · [开发步骤](../README.md#L140) · [导入时打开缓存](../gateway/yanzhi_gateway/server.py#L20)
- README 的「确认 MCP」自检直接调用 `yanzhi-report`，它在进程内调用网关函数。该段成功时也可能两端 MCP 均未连接。`--adapter fixture` 跳过行情请求，现有示例仍同步 AKShare，空缓存时不能当作离线安装。离线验收可先用已缓存的基础依赖、`--locked --offline` 和可写 `YANZHI_CACHE`，在测试 MCP 配置中显式设 `YANZHI_ADAPTER=fixture`，再用客户端 `/mcp` 和一次 `get_quote("600519")` 验证。根 MCP 的 `env` 固定为 `auto`，单设父终端变量不足以启用 fixture。README 列出的独立 `sina` 模式也需移除或补齐，实测适配器注册表拒绝此值。[首次自检](../README.md#L154) · [报告调用](../gateway/yanzhi_gateway/report.py#L215) · [MCP 环境](../.mcp.json#L13) · [数据源配置](../README.md#L130) · [适配器注册表](../gateway/yanzhi_gateway/registry.py#L13)

### P1 · 锁定版本、最低版本与可选 extra 的安装口径有分歧

锁中 MCP `2.3.0`、Tushare `1.4.29`，AKShare 按 Python 版本选 `1.18.88`、`1.20.39` 或 `1.20.65`。本机 3.13.7 上较新的 AKShare 和 NumPy 分别声明 `>=3.11.5` 和 `>=3.12`。锁有 3.10 分支，能解析不能证明较旧接口可用。`uv pip install -e` 不消费项目锁，声明的 `mcp>=2.0`、`akshare>=1.16`、`tushare>=1.4` 下限仍缺启动或接口测试。README 的 Tushare 安装只作用于所选源码虚拟环境，插件缓存中的网关可能使用另一个环境。应让默认发布路径统一使用锁定组合，并为 Tushare 明确同一安装副本、额外 `--extra tushare` 与客户端可见的 token。应测试并公布受支持的 Python 及依赖范围。[项目约束](../gateway/pyproject.toml#L6) · [锁内分支](../gateway/uv.lock#L2552) · [手工安装](../README.md#L50) · [可选源配置](../README.md#L130)

### P1 · Codex 能连接 MCP 后，共享 skill 的报告入口仍会失败

共享 skill 的命令仍要求 Claude 占位符并强制同步 Tushare。它给出未引用的 `<代码>` 参数和相对 `--out`，也只叫用户回报一个 `digest`。实测 `uv run --project gateway` 保留调用方 cwd，`--project` 只选项目。Claude 快捷命令要求在插件根执行，按该指令切目录时默认 `reports/` 会落入插件缓存。建议共享 skill 走可跨端调用的报告入口，或给出各端已验证的可执行命令，引用校验后的代码，默认用 AKShare，明确可写的报告目录，并返回绝对路径和两个摘要。[共享报告入口](../skills/stock-snapshot/SKILL.md#L85) · [Claude 执行位置](../commands/report.md#L10) · [报告参数与输出](../gateway/yanzhi_gateway/report.py#L595)

### P1 · 独立 wheel 的 fixture 模式仍缺数据

若交付独立 wheel，`get_quote("600519")` 会按安装后的模块路径寻找包外 `fixtures/600519.json`。将 fixture 做成包资源并验收 wheel，或将当前发行范围明确为携带 `gateway/fixtures/` 的源码插件。[wheel 范围](../gateway/pyproject.toml#L24) · [fixture 定位](../gateway/yanzhi_gateway/adapters/fixture.py#L11)

## 本轮证据与验收缺口

全程离线。使用本机 Claude Code 2.1.328 校验、Codex 0.170.0 CLI 帮助与发行包静态证据、uv 0.11.15 和 CPython 3.13.7。`uv lock --check --offline` 返回 84 个锁定包；用同一解释器做 `uv sync --dry-run --locked --offline`，空环境含 AKShare 需要安装 52 项，基础环境 30 项，默认计划未安装 Tushare。已有环境以源码和内存 SQLite 完成 stdio `initialize`（`2025-06-18`）、`tools/list`（5 项）及 `get_quote("600519")`（`provenance.source=fixture`）。报告生成器在内存中产出 `complete (demo)` HTML。由于指定的 PowerShell 7 启动别名在当前沙箱不可访问，命令运行于工具回退的 Windows PowerShell 5.1。

第一轮最小验证中的 marketplace 注册、安装副本的客户端握手、带中文与空格的安装路径、冷启动耗时、远程发布和独立 wheel 尚未实测。放行前应在干净目录依次验证 Claude 的两个带命名空间命令和 Codex 的 skill 与报告入口，确认各端都能从实际加载的 gateway 完成握手和 fixture 调用。
