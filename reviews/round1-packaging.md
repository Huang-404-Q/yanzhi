# 研值 YanZhi v0.1.0 双端打包审查

**结论。** Claude Code 的清单和 MCP 启动配置具备安装条件，README 中的两个快捷命令需要修正。Codex 0.170.0 有读取 Claude marketplace 的兼容路径，单凭缺少原生目录不能判定安装失败。当前 Codex 最可能先在 MCP 启动时遇到 Claude 专用路径变量。若目标客户端缺少 marketplace 兼容路径，故障会提前到注册阶段。

**证据范围。** 离线检查了本机 Claude Code 2.1.328、Codex 0.170.0 的发行二进制和 Codex CLI 帮助，并对照本机缓存的发行清单。五份 JSON、TOML 和三份 YAML frontmatter 均可解析。Windows Python 3.13.7、MCP SDK 2.3.0 的只读探针完成了 stdio `initialize`（2025-06-18）、`tools/list`（五个工具）和 `get_quote("600519")`（来源 `fixture`）。探针直接加载源码和已有依赖，用内存 SQLite 代替磁盘缓存。实际 marketplace 注册、插件安装、客户端握手和冷启动依赖解析均待验证。

## 清单和 frontmatter

| 位置 | 规范与现状 |
| --- | --- |
| [根 plugin.json](../plugin.json#L1) | `yanzhi`、SemVer `0.1.0`、英文 `description`、对象形式的 `author`、SPDX `license` 和字符串数组 `keywords` 的类型合适。Claude Code 插件入口使用 `.claude-plugin/plugin.json`。本机 Codex 的标准 Agent Plugins 根清单入口需要标准 `$schema`，现有根文件缺失。Codex 兼容清单位于 `.codex-plugin/plugin.json`。 |
| [Claude 插件清单](../.claude-plugin/plugin.json#L1) | `name` 合法，`version` 为 SemVer。`description`、`author.name`、`license`、`keywords` 都是有效元数据。`skills/`、`commands/` 和 `.mcp.json` 位于插件根，按默认约定发现。省略 `skills`、`commands`、`mcpServers` 字段合法。`owner` 和 `source` 属于 marketplace 层。 |
| [Claude marketplace](../.claude-plugin/marketplace.json#L1) | 顶层 `name`、`owner.name`、`plugins` 齐全，`metadata.description` 和 `metadata.version` 合法。条目 `name`、`source`、`description`、`tags` 合法。`source: "./"` 从 marketplace 根解析，指向含插件清单的仓库根。使用默认严格模式，条目版本可由插件清单提供。 |
| [Codex 插件清单](../.codex-plugin/plugin.json#L1) | `name`、`version`、`description`、`author`、`license`、`keywords` 的类型符合兼容清单。`skills: "./skills/"` 从插件根解析，目录存在。`interface` 中的 `displayName`、`shortDescription`、`longDescription`、`developerName`、`category`、`capabilities`、`defaultPrompt`、`brandColor` 类型合适。中文快捷提示和颜色值无结构错误，分类和卡片呈现待客户端验收。`mcpServers` 可选，显式指定文件时使用插件根相对路径。此处无需 `owner` 或 `source`。`capabilities` 是展示元数据，工具权限由客户端配置。 |
| [stock-snapshot](../skills/stock-snapshot/SKILL.md#L1) | Agent Skills 的两个必填项齐全。`name` 长 14 字符，与目录同名，满足 1–64 字符、小写字母/数字/连字符、无首尾或连续连字符。`description` 长 91 字符，满足 1–1024 字符，包含用途和触发条件，中文可用。 |
| [stock.md](../commands/stock.md#L1) · [report.md](../commands/report.md#L1) | Claude 命令的 `description` 和 `argument-hint` 均为合法字符串，命令名来自文件名。`argument-hint` 只作提示。正文中的 `$1` 会读取第二项，单参数调用存在缺陷。Codex 的可移植入口是共享 skill。 |

## P0 · 阻塞使用

### 1. Codex 的 MCP 参数使用了 Claude 专用变量

- **位置** [.mcp.json:4](../.mcp.json#L4)、[.codex-plugin/plugin.json:16](../.codex-plugin/plugin.json#L16)、[README.md:143](../README.md#L143)。
- **失败场景** Claude Code 2.1.328 将 `${CLAUDE_PLUGIN_ROOT}` 展开为已加载插件的目录，并逐项处理 `args`。Codex 0.170.0 的 Agent Plugins MCP 路径识别 `${PLUGIN_ROOT}` 和 `${PLUGIN_DATA}`。本机 Codex 二进制中 `CLAUDE_PLUGIN_ROOT` 的引用属于 hook 环境构造，MCP 参数中未发现同名别名。若 Codex 从根 `.mcp.json` 加载当前配置，预计 `uv` 收到含字面量 `${CLAUDE_PLUGIN_ROOT}` 的路径，继而找不到项目。若兼容加载器未发现该 MCP 文件，服务也不会出现。两种故障都可能表现为 skill 可见、网关不可用。以普通 Claude 项目打开仓库时，项目级 `.mcp.json` 同样不能依赖插件加载器提供根路径。
- **修法** 保留 Claude 的现有 MCP 文件。Codex 用独立 MCP 配置，可由兼容清单的 `mcpServers` 显式绑定，或与标准 Agent Plugins 清单配套发布。按所选 Codex 加载器验证 `${PLUGIN_ROOT}/gateway`，确认同名服务只加载一次。旧版或不支持根变量的客户端可使用 `[mcp_servers.yanzhi-data]`，把已安装网关的绝对路径作为独立 `args` 元素传给 `--project`。
- **路径细节** JSON 中的项目路径已经是独立参数。直接启动原生 `uv.exe` 时，中文或空格不会拆分该参数，无需在 JSON 字符串内容里再嵌入引号。手敲 shell 命令时要引用实际路径。验收目录应同时含中文和空格。

## P1 · 影响安装或使用入口

### 1. Codex 分发依赖兼容 marketplace，远程入口尚未验证

- **位置** [README.md:28](../README.md#L28)、[.claude-plugin/marketplace.json:13](../.claude-plugin/marketplace.json#L13)。
- **失败场景** Claude 支持本地路径和 GitHub `owner/repo`。Codex 0.170.0 CLI 支持本地目录、`owner/repo[@ref]` 和 Git URL。二进制的 marketplace 发现路径包含 `.agents/plugins/marketplace.json` 和 `.claude-plugin/marketplace.json`，也包含 Claude 风格的源处理。当前本地配置可按兼容入口验收。若目标客户端仅识别原生入口，add 会找不到 marketplace。远程 shorthand 需要实际仓库可读，发布分支或标签上须包含完整清单与插件文件。本审查目录没有可见 `.git`，README 未提供真实发布地址，远程安装无法核实。
- **修法** 分别给出带引号的本地目录命令和实际发布后的 Git 地址，标出验收的客户端版本。要提供原生 Codex 分发，在 `.agents/plugins/marketplace.json` 声明 `name`、`plugins`、本地源对象 `{"source":"local","path":"./plugins/yanzhi"}`（目录按实际发布布局调整）及安装策略。Claude 条目继续使用字符串 `source`。README 可补充已从 CLI 帮助确认的 `codex plugin add yanzhi@yanzhi`，同时保留 `/plugins` 界面入口。

### 2. Claude 快捷命令的名字和首参不匹配

- **位置** [commands/stock.md:6](../commands/stock.md#L6)、[commands/report.md:6](../commands/report.md#L6)、[README.md:54](../README.md#L54)。
- **失败场景** 安装为 Claude 插件时，入口应写作 `/yanzhi:stock` 和 `/yanzhi:report`，裸命令可能找不到或撞到同名入口。Claude 2.1.328 的位置索引从零开始。`$0` 等价于 `$ARGUMENTS[0]`，`$1` 读取第二项。只传 `600519` 时，正文可能留下字面量 `$1`。`$ARGUMENTS` 会取整段输入。
- **修法** 两个命令中用 `$0` 或 `$ARGUMENTS[0]` 取单一代码，缺参时提示用法。Claude 使用示例加插件命名空间。Codex 文档引导用户从 skill 列表调用 `stock-snapshot` 或以自然语言触发，逐端验收报告入口。

### 3. 首次启动同步两个 extra，失败会表现为 MCP 不在线

- **位置** [.mcp.json:4](../.mcp.json#L4)、[gateway/pyproject.toml:6](../gateway/pyproject.toml#L6)、[README.md:44](../README.md#L44)、[gateway/yanzhi_gateway/server.py:19](../gateway/yanzhi_gateway/server.py#L19)。
- **失败场景** `uv` 必须在客户端进程的 PATH 上。仓库根和 `gateway/` 均无 `uv.lock`。首次运行可能下载 Python、解析依赖、拉取 Hatchling 和三方包，并在插件缓存的 `gateway/` 写锁或创建环境。缺缓存、索引或代理不通、目标平台缺 wheel、插件缓存不可写、MCP 启动超时都可能发生在握手前。当前命令在没有 token 时也会安装 Tushare。README 的手工命令只装 AKShare，使用的 `.venv/Scripts/python.exe` 是 Windows 路径，随后的 `uv run` 仍可同步。导入服务还会打开缓存，默认 `~/.yanzhi/cache.db` 不可写也会阻断握手。
- **修法** 发布并校验 `gateway/uv.lock`，明确 Python 选择以及可写环境、缓存目录，用与启动配置相符的 `uv sync` 预热。将 Tushare 改为按需安装，提供仅需基础依赖的 fixture 验收配置。记录冷启动失败的诊断和预热后的握手时间。README 区分 Windows、POSIX 及离线缓存前提。

### 4. Python 和依赖下限超出当前实测范围

- **位置** [gateway/pyproject.toml:6](../gateway/pyproject.toml#L6)、[gateway/yanzhi_gateway/server.py:11](../gateway/yanzhi_gateway/server.py#L11)、[gateway/yanzhi_gateway/adapters/akshare_adapter.py:34](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L34)。
- **失败场景** Python `>=3.10` 与本机 MCP 2.3.0 的基础声明一致。实装 AKShare 1.20.65 要求 Python `>=3.11.5`，本机 NumPy 2.5.5 要求 `>=3.12`。在 3.10 上，解析器可能选旧依赖或找不到满足约束的组合。当前代码用 `mcp.server.mcpserver.MCPServer`，离线证据能确认 2.3.0 的调用链，2.0.0 下限及后续大版本未验证。AKShare 1.16.0 和 Tushare 1.4.0 的下限也未用实际接口签名验证。
- **修法** 为默认双 extra 启动公布经测试的 Python 版本，例如当前 3.13.7，并锁定已通过的依赖组合。若保留 3.10 的基础或 fixture 支持，分别验收基础与全 extras，根据实际接口测试设定 SDK 和适配器下限，升级 SDK 大版本时重跑握手和工具调用。

### 5. HTML 报告入口耦合 Claude 路径和 shell

- **位置** [SKILL.md:80](../skills/stock-snapshot/SKILL.md#L80)、[commands/report.md:8](../commands/report.md#L8)、[README.md:63](../README.md#L63)。
- **失败场景** 跨端 skill 的报告食谱要求 `${CLAUDE_PLUGIN_ROOT}`。Claude 插件上下文可渲染该占位符。复制到独立 PowerShell 时，`${CLAUDE_PLUGIN_ROOT}` 指向 PowerShell 变量，读取进程环境要用 `$env:CLAUDE_PLUGIN_ROOT`。Codex 无法依赖 Claude 的提示渲染。README 中的 `--project gateway` 要求从源码根运行。在任意工作区使用已安装插件时，可能找不到项目，或者把相对输出写到意外的目录。
- **修法** 让共享 skill 通过网关工具生成报告，或分别提供经客户端解析的调用方式，并以实际网关绝对路径构建参数。指定明确的报告输出目录，返回绝对路径和 digest。

### 6. 独立 wheel 不含 fixture

- **位置** [gateway/pyproject.toml:24](../gateway/pyproject.toml#L24)、[gateway/yanzhi_gateway/adapters/fixture.py:10](../gateway/yanzhi_gateway/adapters/fixture.py#L10)。
- **失败场景** Hatch wheel 配置仅打包 `yanzhi_gateway`，数据位于包外的 `gateway/fixtures/`。携带源码并进行默认可编辑安装时可以读取。独立安装 wheel 时，代码仍从模块路径向上找 `fixtures`，调用 `get_quote("600519")` 会报 fixture 缺失。
- **修法** 把 fixture 纳入包资源，用 `importlib.resources` 读取，再构建并验收 wheel。若只发布插件源码，交付清单须包含 `gateway/fixtures/`。

## P2 · 元数据与发布卫生

### 1. 根清单用途与版本来源需明确

- **位置** [plugin.json:1](../plugin.json#L1)、[README.md:15](../README.md#L15)、[gateway/pyproject.toml:3](../gateway/pyproject.toml#L3)。
- **失败场景** 根清单、两个端专用清单、Claude marketplace 元数据、Python 包和 README 当前都为 0.1.0。多处手改容易漂移，客户端可能继续使用旧缓存版本。根清单缺 `$schema`，从标准 Agent Plugins 入口读取会触发格式诊断。
- **修法** 使用端专用清单时删除冗余根文件或明确其用途。采用标准 Agent Plugins 接入时，按标准 schema 迁移。本机 Codex 包含 `https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`。发布前检查版本一致。

### 2. 许可声明一致，wheel 中的许可正文待验收

- **位置** [LICENSE](../LICENSE)、[gateway/pyproject.toml:5](../gateway/pyproject.toml#L5)、[README.md:151](../README.md#L151)。
- **失败场景** 三份插件清单、Python 包和 README 都声明 Apache-2.0，根文件有 Apache 2.0 许可正文。Python 使用旧的 `license = { text = ... }` 写法，单独从 `gateway/` 构建时，根 LICENSE 能否进入包未经验证。
- **修法** 使用构建后端支持的 SPDX 表达式和明确的 license-files 配置，确保构建上下文包含许可正文。发布前检查 wheel 的 `METADATA` 和许可证文件。

### 3. 本地忽略规则无法约束发布内容

- **位置** [.gitignore:1](../.gitignore#L1)、[README.md:63](../README.md#L63)。
- **失败场景** 已忽略 `.venv/`、Python 缓存、测试缓存、egg-info、`.yanzhi/`，适合开发目录。本地路径安装与目录打包可以经过文件系统复制，不能假设复制器遵守 Git 的忽略规则。当前工作目录含本机虚拟环境、SQLite 缓存和生成报告，可能被带入发布包。生成报告也缺少定向忽略。
- **修法** 从干净检出或明确的文件清单构建发布目录，包含清单、技能、命令、网关源码、fixture、锁文件及许可证。把日常生成报告写到专用忽略目录，显式保留需分发的演示文件。

## 最小可安装验证

以下步骤会写客户端配置、插件缓存和报告文件，安排在后续隔离测试环境执行。

1. 在干净、同时含中文与空格的发布目录中，记录 `claude --version`、`codex --version`、`uv --version` 和 Python 版本。准备对应平台的离线依赖缓存。在测试副本的 MCP 配置中显式设置 `YANZHI_ADAPTER=fixture`（当前文件写死 `auto`）和可写的绝对 `YANZHI_CACHE`。也把这两个变量设进验证终端，直启 `uv run --offline --no-python-downloads --project "<发布目录>/gateway" --python 3.13.7 --extra akshare --extra tushare yanzhi-gateway`，检查冷启动 stderr 和预热后的启动结果。启动成功时服务会等待 stdio 请求。
2. **Claude Code。** 执行 `claude plugin validate "<发布目录>/.claude-plugin/plugin.json"` 和 `claude plugin validate "<发布目录>/.claude-plugin/marketplace.json"`。从独立工作目录执行 `claude plugin marketplace add "<发布目录>"` 与 `claude plugin install yanzhi@yanzhi`。重开会话，在 `/mcp` 查看服务，执行 `/yanzhi:stock 600519` 验证首参和返回数据。
3. **Codex。** 执行 `codex plugin marketplace add "<发布目录>"`、`codex plugin add yanzhi@yanzhi`，也可用 `/plugins` 选装。确认安装目录含 `skills/stock-snapshot/SKILL.md` 和 `gateway/pyproject.toml`。新会话确认 skill 可见，在 `/mcp` 检查服务并调用该 skill。若 add 报目录缺失，先查 marketplace 入口。若插件已启用而网关离线，先从启动日志确认 `--project` 收到真实绝对路径，再查 `uv` 退出原因。
4. **成功标准。** 两端均完成 MCP 握手，列出五个工具，实调 `get_quote("600519")` 返回 `provenance.source=fixture`，用户可见输出标为演示数据。再单独测试 Claude 的 `/yanzhi:report 600519` 和 Codex 的报告请求，确认 HTML、报告绝对路径和 digest。远程渠道发布后，分别用实际 `owner/repo` 重跑安装验证。
