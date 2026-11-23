# 05 · 官方玩家拆解（第一手核查）

> 核查时间：2026-11-23，数据来自 GitHub API 与仓库原文。

## 1. Anthropic 官方：anthropics/financial-services

- **41,463 ★**，Apache-2.0，2026-11-23 仍在更新。
- 定位：买方/卖方**专业机构工作流**的参考实现（reference agents, skills, data connectors）。
- 覆盖垂类：Investment Banking、Equity Research、Private Equity、Wealth Management、Fund Admin、Operations、KYC。
- 10 个命名 Agent：Pitch Agent、Meeting Prep、Market Researcher、Earnings Reviewer、Model Builder、Valuation Reviewer、GL Reconciler、Month-End Closer、Statement Auditor、KYC Screener。
- 三层结构：`agent-plugins/`（自包含 Agent）→ `vertical-plugins/`（skills + commands + connectors）→ `managed-agent-cookbooks/`（Managed Agents API 部署）。
- 分发：`claude plugin marketplace add anthropics/financial-services`，同时支持 **Cowork 插件 / Claude Code / Managed Agents API / Microsoft 365 插件**。
- 数据连接器（`.mcp.json`）**全部是西方机构付费源**：Daloopa、Morningstar、S&P Global (Kensho)、FactSet、Moody's、MT Newswires、Aiera、LSEG、PitchBook、Chronograph、Egnyte、Box。
  → **零 A 股 / 港股 / 中文信息源**。
- 原文免责声明："They do not make investment recommendations, execute transactions... every output is staged for human sign-off."（明确划清"辅助起草"边界，值得抄）
- 输出物：Excel 模型、PPT deck、IC memo、earnings note。全部 file-based，无构建步骤。

## 2. OpenAI 官方：openai/plugins（8,089 ★）

- 官方插件市场仓库，每个插件在 `plugins/<name>/`，含 `.codex-plugin/plugin.json`、`skills/`、`.app.json`、`.mcp.json`、`agents/`、`commands/`、`hooks.json`。
- 金融类代表：`public-equity-investing`（公开股票投资），22 个 skills：catalyst-calendar、company-tearsheet、comps-valuation、dcf-model-builder、deck-report-qc、earnings-deep-dive、earnings-preview、equity-model-update、event-driven-analyzer、financials-normalizer、idea-generation、initiating-coverage、long-short-pitch、meeting-prep、memo-builder、model-audit-tieout、portfolio-risk-management、scenario-sensitivity-generator、thesis-tracker、three-statement-model-builder 等。
- 工程化亮点：`shared/plugin-routing-map.json` + 路由 playbook（请求先过 router 再选 skill）、`invocation-policy.md`（避免误触发）、`deliverable-intake-policy.md`（输出格式自适应询问）、dashboard/workbook artifact 渲染器、HTML 交付标准、`model_citations.py`（数字引用溯源）。
- 安装：`codex plugin marketplace add owner/repo`，`/plugins` 打开浏览器。

## 3. 跨端插件机制（已验证事实）

- **可移植插件**：根 `plugin.json` + 根 `skills/`（自动发现）+ 可选 `.mcp.json`、`commands/`、`agents/`、`hooks.json`、`assets/`。
- Claude Code 用 `.claude-plugin/plugin.json` + `.claude-plugin/marketplace.json`。
- Codex 用 `.codex-plugin/plugin.json` overlay，可与根 manifest 并存。
- 真实跨端案例：EveryInc/compound-engineering-plugin 同时维护 `.claude-plugin/`、`.codex-plugin/`、`.cursor-plugin/`、`.grok-plugin/`、`.agy/`，共享一套 `skills/`。
- **结论：一套 skills + MCP，多端分发在 2026 年已是行业标准做法，不是难点，但多数金融项目没做。**

## 4. 评测基准：IRAB（Investment Research Agent Benchmark）

- Rabyte-Technology/Investment-Research-Agent-Benchmark，CC-BY-4.0，China-centered（A股/港股/美股/宏观），LLM judge + 专家 gold reference，有公开 leaderboard（irab.rabyte.cn）。
- 价值：**给"可验证"提供第三方标尺**，也是我们对外宣传的天然弹药——"首个在 IRAB 上公开成绩的中文金融插件"。

## 5. 国内商业玩家（2026 年横评口径）

| 产品 | 归属 | 卖点 | 硬伤 |
|---|---|---|---|
| 同花顺问财 | 同花顺 HithinkGPT | 自然语言选股/查数、研报检索、异动监控 | 交易跳合作券商，深度分析弱 |
| 东方财富妙想 | 东财自研模型 | 资讯生态整合、异动监控 | 仅东财账户，封闭 |
| 财搭子 | 第三方 | 多智能体闭环、跨券商持仓复盘、白盒策略 | 无交易牌照，营销味重 |
| AI涨乐 / 灵犀 | 华泰 / 国泰海通 | 选股-盯盘-交易-复盘全链路 | 仅自家账户 |

→ 国内产品的共同短板：**封闭生态、不可编程、不可带进自己的 AI 工作流**。这正是 CLI/插件形态的机会。

## 6. 对我们的直接结论

1. 机构级 IB/PE/卖方建模工作流已被 Anthropic 官方占据，**不要正面打**。
2. 官方连接器全为西方付费源，**A 股/港股/中文信息生态是真空**。
3. OpenAI 官方插件证明"skills + artifact + 路由 + 溯源"是正确工程范式，**要学它的工程质量，打它的市场空白**。
4. 个人投资者/独立研究员/小团队需要的是：低门槛、低费用、中文、可溯源、可回测、跨工具。
