# 研值 YanZhi

**在 Claude Code 里研究 A 股。**

输入证券代码，查行情、读财报、跟公告，或用历史数据检验一条交易规则。把一只公司的研究保存成 HTML 简报，日后打开可以核对报价时点、财报期间和数据出处。

从本仓库可以安装 **v0.3.0 私测版**。

![研值生成的贵州茅台 HTML 简报，显示行情观测时间、财报期间和来源校验](gateway/docs/report-preview.png)

*图中使用内置演示数据。克隆仓库后，可用浏览器直接打开 `reports/600519-demo.html`。*

## 快速开始

准备 Claude Code、uv 和 Python 3.10 或以上版本。用有本仓库访问权限的账号登录 GitHub CLI。以下命令可在 PowerShell 或 Bash 执行。[安装 uv](https://docs.astral.sh/uv/getting-started/installation/) · [安装 GitHub CLI](https://cli.github.com/)

```sh
gh repo clone Huang-404-Q/yanzhi
cd yanzhi
claude plugin marketplace add "$PWD"
claude plugin install yanzhi@yanzhi
```

在平时的研究目录新开 Claude Code，在聊天框输入 `/yanzhi:stock 600519.SH`，查看贵州茅台的行情、公司概况和最近财报。再输入 `/yanzhi:report 600519.SH`，用浏览器打开返回的 `.html` 文件，在「数据出处」表中查看工具调用、来源和数据时间。

首次连接需要下载网关依赖。遇到连接问题时，在终端运行 `claude mcp list`，查看插件服务 `plugin:yanzhi:yanzhi-data` 的状态。

## 常用命令

| 想做什么 | 输入 | 会看到什么 |
| --- | --- | --- |
| 看近期业绩 | `/yanzhi:earnings 600519.SH` | 报告期、同比变化，以及资料齐全时推算的单季数据。 |
| 查公司公告 | `/yanzhi:catalysts 300750.SZ` | 最近披露的公告、日期与原文入口。 |
| 看估值或价格风险 | `/yanzhi:valuation 600519.SH` · `/yanzhi:risk 600519.SH` | 静态 PE、PB，或历史波动率和最大回撤。 |
| 盘点持仓 | `/yanzhi:portfolio 600519.SH 100 1500` | 100 股、每股成本 1500 元时的市值与浮动盈亏。多只持仓可看权重。 |
| 检验均线策略 | `/yanzhi:backtest 600519.SH ma_cross 20 60 500 5` | 用 500 根日线测试 20 日与 60 日均线交叉，查看扣费后收益与回撤。示例单边手续费为 5 个基点。 |
| 检验 ETF 轮动 | `/yanzhi:rotation 510300.SH,510500.SH,512100.SH 2 20 monthly 500` | 在指定池中按 20 日动量每月选两只，查看策略收益、成本和等权基准。 |
| 回看一次判断 | `/yanzhi:decisions 600519.SH 20` | 查看已保存的判断在后续 20 个交易日的表现，以及相对沪深 300 的表现。 |

要回答「截至那一天，哪些财报和公告已经披露」，可以指定日期，请研值调用 `get_financials` 或 `get_announcements` 并传入 `as_of`。需要复查取数时，在同一会话中按 `run_id` 导出原始工具回包。历史查询示例、回测成交假设和 Codex 实验性安装见[使用手册](gateway/docs/reference.md)。

<details>
<summary>用内置数据重新生成演示</summary>

在仓库根目录执行以下命令，看到 `status: complete (demo)` 后，用浏览器打开 `yanzhi-demo.html`。

```sh
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519.SH --adapter fixture --out yanzhi-demo.html
```

</details>

## 日报与港美股

**v0.5.0 本机开发版**已支持三市场自选股和日报，以及港股、美股报价和日线。港美股的报价和日线已用本机安装包取到真实数据。发版前要完成的修复和验收见[功能覆盖与发版清单](gateway/docs/preview.md)。

使用中遇到问题，可附上插件版本、命令和运行编号到[仓库 Issues](https://github.com/Huang-404-Q/yanzhi/issues)。代码采用 [Apache-2.0](LICENSE)。行情、公告和研报适用各数据源的使用条款。
