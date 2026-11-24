# 研值 YanZhi

**可信、可复现的 A 股研究助手，装进 Claude Code（Codex 为实验性）。**

> Every number traceable. Every data run reproducible. Built for A-shares.

不是又一个"AI 炒股"项目。它重点解决三件在同类项目里最常被忽略的事：

- **数字可溯源**：每个数字都来自工具调用，带来源、接口、数据时间与字段口径；模型不许凭记忆写数字。
- **数据可复现、校验可追溯**：每次运行给出两个摘要——`data_digest` 覆盖数据与参数，`evidence_digest` 额外覆盖交叉校验、降级与过期状态。模型自己的回答不在摘要范围内。
- **一份插件多端复用**：同一套 `skills/`；Claude Code 已验证，Codex 为实验性、但已完成实机安装与一次真实 MCP 取数验证。

## 当前状态

`v0.1.0` · POC。已验证：

- 多端插件骨架（根 `plugin.json` + `.claude-plugin/` + `.codex-plugin/`）
- 单一数据网关：东财（akshare）+ 腾讯 + 新浪 + 巨潮 + tushare（可选）五个适配器 + 离线 fixture + SQLite 缓存
- **双源校验**：行情逐字段比对；财报只比较口径完全一致的 5 个指标（EPS/加权 ROE/毛利率/净利率/资产负债率），口径不同会明确跳过而不是假装一致。新浪财报回包没有证券代码，**不计入财报双源证据**，只在主源失败时作为明确标注的兜底；配置 `YANZHI_TUSHARE_TOKEN` 后，tushare 只取 `report_type=1`（合并报表），带证券身份，可作为可验证的第二财报源，比较营收、归母净利润、毛利率、净利率与资产负债率
- **自动故障转移**：主源（东财）限流或失败时切到腾讯/新浪/巨潮，并强制标注 `degraded` 与原因
- **证券身份校验**：保留显式交易所，拒绝 B 股与错配的指数代码，并核对返回报文里的代码市场
- **八个 skill**：公司速览、财报解读、静态估值、公告事件雷达、持仓复盘、价格风险扫描、日线策略回测、建议复盘（决策质量，不是组合回测）
- **HTML 研报**：自包含单文件，含分模块状态、数据出处、校验明细、演示/降级标识、双摘要
- 降级策略：全部实时源失败时回退到 stale cache（按数据类型设上限），并标注过期秒数
- 230 个单元/集成测试通过；16 个 MCP 工具，stdio 握手与 `tools/list` 已验证

**尚未实现**：分析级重放（保存模型回答与提示词）、单次分析成本实测。

## 质量与审查

- **基础工程 7 轮 × 8 个独立审查进程 = 56 次复核**（Codex CLI，干净上下文，只读仓库），覆盖工程、产品、安全、金融口径、可复现、UX、打包跨端、对抗故障；之后每个 skill 再独立跑多轮审查。回测 skill 又做了 11 轮 × 8（首轮 7 份有效报告），每轮都把可复现 P1 修到回归测试里，覆盖执行时点、手续费、夏普/回撤、缺日、盘中行、极端价格、缓存路由、MCP 错误与清单一致性。
- 230 项测试通过（含执行时点、复权、开盘成交、部分仓位、滑点、涨跌停、交易日历、缺日、盘中日线、极端价格、未平仓、MCP 错误标志与身份回归）；基础工程最后一轮 8/8 确认 **0 P0**。
- 真实回测矩阵与能力覆盖表：[reports/backtest-matrix.md](reports/backtest-matrix.md)、[reports/backtest-test-matrix.md](reports/backtest-test-matrix.md)。
- 与 TradingAgents / TradingAgents-astock / daily_stock_analysis 的实现对照：[research/06-open-source-implementations.md](research/06-open-source-implementations.md)。
- 逐条修复记录、残余 P1 与已知限制：[reviews/FIXES.md](reviews/FIXES.md)；原始审查报告在 `reviews/round{1..7}-*.md`。

## 安装

### Claude Code

在仓库根目录执行（Bash）：

```bash
claude plugin marketplace add "$PWD"
claude plugin install yanzhi@yanzhi
```

PowerShell：

```powershell
claude plugin marketplace add (Get-Location).Path
claude plugin install yanzhi@yanzhi
```

只有仓库发布到 GitHub 后，才能用 `owner/repo` 形式；当前文档只保证本地安装。

### Codex（实验性，已做基础实机验证）

```bash
python scripts/build_plugin.py
codex plugin marketplace add "$PWD"
codex plugin add yanzhi@yanzhi
python scripts/install_codex_mcp.py
```

**Codex 0.170 实测发现**：它从 `config.toml` 加载 MCP，不读插件清单里的 MCP 配置。因此插件安装后还需要 `install_codex_mcp.py` 写入 `[mcp_servers.yanzhi-data]`。已验证 `get_quote("600519.SH")` 返回“贵州茅台 1439”（需 `codex exec --approve-for-me` 允许 MCP 工具调用）。

Codex 的 MCP 根变量是 `${PLUGIN_ROOT}`，与 Claude 的 `${CLAUDE_PLUGIN_ROOT}` 不同。仓库已在 `.codex-plugin/plugin.json` 中绑定 [.codex-plugin/mcp.json](.codex-plugin/mcp.json)；若仍未能挂载，把该文件 `--project` 后的路径改为**实际安装副本**里 `gateway` 的绝对路径，不要修改根 `.mcp.json`（那是 Claude 的）。已验证安装、注册与一次 `get_quote` 调用；完整 skill 流程尚未在 Codex 端逐条走查，请把报错附到 issue。

### 依赖

网关首次启动时由 `uv` 自动安装（默认只装 akshare extra）。也可手动：

```bash
cd gateway
uv venv .venv --python 3.13
uv sync --locked --extra akshare

# 需要 tushare 作为第三源时再装：
uv sync --locked --extra akshare --extra tushare
```

MCP 启动使用 `uv run --locked`，不会在运行时改写锁文件；首次启动仍需要能访问包源来准备环境。若在离线环境部署，请先在实际加载的 `gateway` 副本里执行上面的 `uv sync --locked` 预热，再启动宿主。

## 使用

```text
/yanzhi:stock 600519
/yanzhi:earnings 600519
/yanzhi:valuation 600519
/yanzhi:catalysts 600519
/yanzhi:risk 600519
/yanzhi:portfolio 600519 100 1500
/yanzhi:backtest 600519.SH ma_cross 20 60 500 5
/yanzhi:backtest 600519.SH buy_hold 20 60 120 5 50 next_open qfq
/yanzhi:report 600519
/yanzhi:decisions 600519.SH 20
/yanzhi:rotation 510300.SH,510500.SH,512100.SH 2 20 monthly 500
```

（未安装为插件、只以项目方式打开仓库时，命令名可能不带命名空间。）

或者直接说：「帮我看一下 600519 的公司速览」「生成一份可以分享的报告」。

### 生成 HTML 研报

```powershell
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519
```

输出是一个自包含 HTML（无外部 CSS/字体/JS），包含行情、公司信息、最近财报、每个数字的数据出处、双源校验明细、分模块降级/缓存状态，以及 `data_digest` / `evidence_digest`。可直接用浏览器打开；转发前请逐源确认授权，并保留页面内的演示/降级/分歧标记与页脚许可提示。

离线演示（会生成醒目的「演示数据 · 非真实行情」标识）：

```powershell
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519 --adapter fixture
```

## 数据与复现示例

```json
{
  "data": { "symbol": "600519", "price": 1480.5, "...": "..." },
  "provenance": {
    "source": "eastmoney",
    "endpoint": "akshare:stock_zh_a_spot_em",
    "symbol": "600519",
    "as_of": "2026-11-21",
    "fetched_at": "2026-11-23T11:42:10+08:00",
    "cache_state": "miss",
    "degraded": false,
    "cross_check": { "status": "partial", "checked": ["price", "..."], "missing": ["..."] },
    "content_hash": "…"
  }
}
```

- `content_hash` 只覆盖数据、来源、代码、数据时间；抓取时间与缓存冷热不参与。
- `export_run_archive(run_id)` 把该次运行的工具返回、证据与 manifest 导出为 JSON，供事后审计/复算；不含模型回答与提示词。
- `get_run_manifest` 返回两个摘要：
  - `data_digest`：同样的数据与参数、无论调用顺序或缓存状态，应得到同一值。
  - `evidence_digest`：追溯本次取数与字段比对记录（范围、冲突值、次源及时点、降级/过期）。它不是审计意见，**也不保证跨时间稳定**；跨运行比较数据请用 `data_digest`。
- 两个摘要都不覆盖模型的自然语言回答；分析级重放仍在路线图上。

## 架构

```
plugin.json / .claude-plugin/ / .codex-plugin/   多端 manifest
skills/stock-snapshot/SKILL.md                    公司速览流程与硬规则
skills/earnings-review/SKILL.md                   财报解读流程与计算口径
skills/valuation/SKILL.md                         静态 PE/PB/盈利收益率推导
skills/catalyst-radar/SKILL.md                    公告事件时间线
skills/portfolio-review/SKILL.md                  持仓复盘
skills/risk-scan/SKILL.md                         波动率/回撤/区间收益
skills/strategy-backtest/SKILL.md                 日线回测与执行假设
skills/decision-review/SKILL.md                   建议复盘与样本门槛
commands/stock.md · earnings.md · valuation.md    快捷命令
commands/catalysts.md · risk.md · portfolio.md    快捷命令
commands/backtest.md                              /backtest 快捷命令
commands/decisions.md                             /decisions 建议复盘
.mcp.json                                         只挂一个数据网关
gateway/                                          Python 数据网关
  adapters/akshare_adapter.py                     东财（主源：行情/公司/财报）
  adapters/tencent_adapter.py                     腾讯（免费第二源：行情）
  adapters/sina_adapter.py                        新浪（免费第三源：行情）
  adapters/tushare_adapter.py                     tushare（可选，需 token）
  adapters/cninfo_adapter.py                      巨潮（公司资料第二源）
  adapters/multi.py                               故障转移 + 交叉校验
  adapters/fixture.py                             离线测试与演示
  crosscheck.py                                   行情/财报字段级一致性比对
  backtest.py                                     纯函数回测引擎（执行时点/费用/指标）
  report.py                                       自包含 HTML 研报生成器
  provenance.py                                   溯源与 run manifest
  cache.py                                        SQLite TTL 缓存
```

### 数据源配置

| 环境变量 | 作用 |
|---|---|
| `YANZHI_ADAPTER` | `auto`（默认）/ `akshare` / `tencent` / `sina` / `tushare` / `fixture` |
| `YANZHI_TUSHARE_TOKEN` | 设置后把 tushare 加入第二源列表（需先安装 `.[tushare]`，免费账号可用） |
| `YANZHI_CACHE` | 缓存文件路径，默认 `~/.yanzhi/cache.db` |

设计取舍：**一个数据网关，而不是 N 个 MCP**。适配器可替换、失败可降级、降级必标注。

## 开发

```bash
cd gateway
uv pip install --python ../.venv/Scripts/python.exe -e ".[dev]"
../.venv/Scripts/python.exe -m pytest -q
```

离线模式：

```bash
YANZHI_ADAPTER=fixture yanzhi-gateway
```

## 首次使用自检

```powershell
# 1. 离线：确认网关、HTML 与演示标识（不代表宿主安装成功）
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519 --adapter fixture

# 2. 单源真实行情（不依赖东财）
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519 --adapter tencent

# 3. 自动多源（东财失败会切到腾讯/新浪）
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519
```

命令行会打印 `status: complete / partial / failed`；`failed` 时生成的是诊断页，不是研报。这一步只验证网关与报告，**不代表宿主（Claude Code / Codex）里的插件已安装成功**；宿主侧请用 `/yanzhi:stock` 或 `generate_report` 工具再验一次。

## 已知限制

- **东方财富接口会限流**。实测 `stock_zh_a_spot_em` 在本机返回 "push2 行情服务器断开了连接…IP 被临时限流"，首次约 5 分钟恢复。网关会自动切到腾讯/新浪并标注 `degraded`；全部失败时才用 stale cache。**不要连续重试**。
- 腾讯、新浪行情是非官方公开接口，字段与可用性可能变化；它们只作为第二意见与故障转移，不作为唯一数据来源。
- 财报只比较口径完全一致的指标；「口径不同」会进入 `skipped`，不会被算作一致。
- tushare 是日频数据，`as_of` 为交易日期；跨日比较会被拒绝（`as_of_mismatch`）。tushare SDK 当前使用 HTTP 端点并把 token 放在请求体，若网络环境不可信，请谨慎启用；本网关不会调用 `ts.set_token()` 写 `~/tk.csv`。
- `fixture` 适配器的数字是演示数据；报告、聊天回答和文件名都会带「演示」标识。
- **覆盖范围是 A 股股票**：B 股、指数（如 `SH000001`）、港股/美股会被明确拒绝，不会悄悄换成另一只证券。裸六位代码可能跨市场歧义（如 `000001` 同时是平安银行与上证指数），命令必须使用完整标识；插件不会把指数名称静默替换成个股。
- **新浪历史兜底有上游盲区**：AKShare 的 `stock_zh_a_hist_sina` 会在返回前 `dropna`，源站丢弃的缺收盘行网关看不到；东财失败且新浪含停牌行时，缺口可能被压缩。此时应人工核对日期连续性，或等东财恢复。
- **建议复盘只评估价格结果**：入场为判断日后第一个可成交收盘（封板/停牌顺延）、基准为沪深300、价格优先前复权（回包 price_basis 不是 qfq 时明确降级）；只覆盖有记录的建议，持有窗口可能重叠，样本 <20 只展示计数。它不评估当时可用的财报/新闻是否被正确使用，也不构造组合；历史财报/公告已支持 as_of 过滤；公司概况/股本仍是当前快照，历史日期明确拒绝。
- **回测夏普**按 n−1 段相邻收盘区间收益计算，首日收盘起算、不含建仓日盘中波动；建仓费计入总收益与回撤，不额外加入建仓前的零收益日；日收益在经济上不可辨识（方差 <1e-18）时返回 `null`，避免把浮点残差放大成万亿级夏普。这是定义，不是可跨口径比较的通用夏普。
- **回测已支持更接近实盘的选项**：`adjust=qfq/hfq/none`（默认前复权，分红/拆股已调整）、`execution=next_close/next_open/next_vwap`（VWAP 用当日成交额/成交量）、`position_pct` + `rebalance=daily/none`（每日再平衡或买入后权重漂移）、`fee_bps + slippage_bps + impact_bps`、`max_participation_pct`（按日成交量参与率上限，超限部分按日部分成交并顺延，见 `partial_fills`）、`initial_capital`（参与率折算本金）、按板块幅度与 ST 状态检查涨跌停（`limit_policy=all_day/strict`；未成交（封板/参与率零成交）见 `blocked_trades`），以及交易日历共缺检测（两源都缺的交易日列在 `calendar_unverified_gaps`；未确认停牌默认拒绝，可显式 `allow_calendar_gaps=true`）。交易日历优先进程缓存/在线接口，失败时使用**内置日历**。盘中 15:30 前当日行剔除；窗口缺收盘、主源缺日直接报错。
- **point-in-time**：`get_profile` 只允许今天（当前快照不能冒充历史）；`get_financials(as_of=...)` 只返回该日已披露报告期（无披露日行列入 `undated_periods`）；`get_announcements(as_of=...)` 窗口截止该日。
- **参数平原**：`run_parameter_sweep` 对 fast/slow 网格跑同一窗口，给出邻域中位收益、正收益占比、接近最优占比；单点最优不算选参证明。
- **多标的轮动**：`run_rotation_backtest` 对事先固定的 1–20 个标的做周/月等权动量轮动，下一共同交易日换仓，可选防守资产/现金，按换手扣成本，并给等权买入持有基准。
- **mootdx 备源**：东财原始行情失败时尝试通达信 TCP 原始日线；mootdx 只提供不复权价，复权仍以东财为主，回包标 `raw_source`/`source_truncated`；mootdx 是可选依赖（`uv sync --extra mootdx`），未安装时自动跳过，不宣称可用。
- **回测仍不是 L2/逐笔撮合**：`next_vwap` 是日级成交额/成交量近似，不是分钟或逐笔；`max_participation_pct` 按日成交量上限部分成交并顺延剩余委托；仍不是逐笔队列；`limit_policy=strict` 在开盘或执行价触及涨跌停时保守拒单，不模拟盘中开板后的成交路径；新浪上游 dropna 的缺行只能靠交易日历发现；`days` 5–500，`ma_cross` 要求 `days > slow + 1`；历史样本不足会带 `requested_days` / `history_shortfall_days` 降级标注。交易明细 `open=true` 为期末未平仓估值，`open_position` 独立返回。
- `.mcp.json` 使用 `${CLAUDE_PLUGIN_ROOT}`，Claude Code 可用；Codex 0.170 不读插件清单中的 MCP，需用 `scripts/install_codex_mcp.py` 写入 `config.toml`。
- 「单次深度分析 < ¥1」是目标值，尚未做成本实测；当前只实现了缓存与按需取数。
- **运行清单是进程级的**：同一网关进程里并发发起多次分析，`run_id` 仍可能交错；MCP stdio 通常串行执行，但不做硬保证。需要严格隔离时，请每次分析使用独立的网关进程。
- 本地 SQLite 缓存未做内容签名；拿到本机文件的人可以篡改缓存。报告会展示来源与内容哈希，但无法证明本机缓存未被改动。

## 边界

- 不构成投资建议，不荐股，不自动交易。
- 数据来自公开接口（东财、腾讯、新浪、巨潮、tushare），**对外分发前请逐源确认自动访问、缓存、衍生与再分发的授权**；代码许可证不覆盖数据许可。
- 分享报告前请确认受众与用途；报告中的降级、演示与分歧标识不得删除。
- 发现数字对不上，请提 issue，并附上 `run_id`、`data_digest` 与 `evidence_digest`。

## License

Apache-2.0
