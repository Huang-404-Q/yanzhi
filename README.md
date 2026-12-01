# 研值 YanZhi

在 Claude Code 里查 A 股公司的行情、财报和公告，把取数依据留进研究底稿。生成的 HTML 简报会列出数据来源、观测时间、核对过的字段，以及这次运行的编号。

A-share research for Claude Code, with source timestamps, field-level checks and exportable HTML reports.

**私有内测 · 插件 `v0.3.0`**。受邀成员可从本仓库安装。当前版本支持 A 股研究，Codex 接入为实验性。自选股日报、港美股行情等开发进展见[下一版预览](gateway/docs/preview.md)。

![研值离线简报首屏。示例行情旁标有数据时间和 fixture 来源，下方列出行情校验、财报校验及本次运行编号。](gateway/docs/report-preview.png)

图中使用内置演示数据。克隆仓库后，可以直接用浏览器打开 `reports/600519-demo.html`，在「数据出处」查看每项工具调用。

## 先生成一份演示报告

准备好 Python 3.10 或更高版本、[uv](https://docs.astral.sh/uv/getting-started/installation/) 和有权访问本仓库的 GitHub 账号。以下命令使用已登录的 [GitHub CLI](https://cli.github.com/)。

```sh
gh repo clone Huang-404-Q/yanzhi
cd yanzhi
uv run --locked --project gateway --extra akshare yanzhi-report --symbol 600519.SH --adapter fixture --out yanzhi-demo.html
```

首次运行需要下载依赖。依赖就绪后，`fixture` 使用内置数据，无需行情账号。看到 `status: complete (demo)` 后，在浏览器打开 `yanzhi-demo.html`。页面顶部有「演示数据」标记，终端也会打印 `run_id`。

## 安装到 Claude Code

在刚克隆的仓库根目录执行以下两行。PowerShell 和 Bash 都可以用 `"$PWD"` 传入完整路径。

```sh
claude plugin marketplace add "$PWD"
claude plugin install yanzhi@yanzhi
```

在日常研究目录重新启动 Claude Code，输入 `/yanzhi:stock 600519.SH`。联网取数后，回答会列出公司信息、行情、最近财报及其数据时间。输入 `/yanzhi:report 600519.SH` 可获取本地 HTML 路径。如果宿主没有列出工具，在终端执行 `claude mcp list`，检查 `plugin:yanzhi:yanzhi-data` 的连接状态。

## 你可以查什么

| 研究问题 | 在 Claude Code 中输入 |
| --- | --- |
| 最近财报里的利润是单季还是累计？ | `/yanzhi:earnings 600519.SH` |
| 最近披露了哪些公告？ | `/yanzhi:catalysts 600519.SH` |
| 静态估值和历史价格风险分别如何？ | `/yanzhi:valuation 600519.SH` 或 `/yanzhi:risk 600519.SH` |
| 输入股数和成本后，这笔持仓市值多少？ | `/yanzhi:portfolio 600519.SH 100 1500` |
| 用相同标的日线观察 20 日与 60 日均线交叉策略 | `/yanzhi:backtest 600519.SH ma_cross 20 60 500 5` |
| 对预先选定的 ETF 做月度等权动量轮动 | `/yanzhi:rotation 510300.SH,510500.SH,512100.SH 2 20 monthly 500` |
| 已经记录的判断，在后续 20 个交易日表现如何？ | `/yanzhi:decisions 600519.SH 20` |

回测例子里的 `500` 是请求的日线根数，`5` 是单边手续费的基点数。历史查询需明确提供截止日。财报、公告、费用、成交假设及实验性 Codex 安装步骤见[使用参考](gateway/docs/reference.md)。

## 复核和反馈

报告里一项数字有疑问时，先看该项的证券代码、来源和数据时间，再看校验卡。`degraded` 会附上降级原因，`stale` 会列出缓存信息。需要保留原始取数时，在同一网关会话中让研值按 `run_id` 导出归档。

向[私有仓库 Issues](https://github.com/Huang-404-Q/yanzhi/issues) 反馈时，附上插件版本、使用的命令、预期和实际结果。数据问题可再附运行编号及摘要。截图中请遮住个人持仓、密钥和本机路径。

研值用于研究和历史统计。代码采用 [Apache-2.0](LICENSE)。对外使用行情、公告或研报时，按各数据源的授权范围处理，保留来源、时点和演示标记。
