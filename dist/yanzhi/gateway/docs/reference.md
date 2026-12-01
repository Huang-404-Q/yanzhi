# 研值使用参考

本文对应私有仓库的 `v0.3.0` 插件。首次安装和离线示例见[项目首页](../../README.md)。

## 证券与数据源

公司研究覆盖 A 股。输入证券时使用 `600519.SH`、`000001.SZ` 等完整代码，尤其是在代码与指数重号时。轮动支持预先指定的股票或 ETF 池。港美股行情在[下一版预览](preview.md)中另有说明。

| 来源或选项 | 用途 |
| --- | --- |
| 东方财富、腾讯、新浪 | 按数据类型提供行情、历史或财报数据。发生回退时查看本次回包的 `source` 与 `degraded_reason`。 |
| 巨潮资讯 | 公司资料或公告。使用公告标题时一并核对披露日期，需要确认实际发生了什么时打开原文。 |
| Tushare | 配置自己的 `YANZHI_TUSHARE_TOKEN` 并安装 `tushare` extra 后，可作为财报第二来源。可比较的字段取决于证券身份、报告期和报表口径。 |
| `fixture` | 内置的本地演示数据。HTML 保留「演示数据」标记。 |

`YANZHI_CACHE` 可指定缓存路径，默认 `~/.yanzhi/cache.db`。`YANZHI_DECISIONS` 可指定研究记录路径，默认 `~/.yanzhi/decisions.db`。真实数据的自动访问、缓存和对外分发由相应数据源的条款决定。

## 财报和历史日期

`/yanzhi:earnings` 读取最近财报。要回答「截至某日，当时已知什么」，在宿主中明确指定 `as_of`。下面两条请求分别查询财报和公告。

```text
调用 get_financials，symbol="000333.SZ"，periods=4，as_of="2025-10-31"。列出报告期、实际披露日和累计归母净利润。
调用 get_announcements，symbol="000333.SZ"，days=30，as_of="2025-10-31"。列出返回窗口和披露日期。
```

先核对工具实际收到的截止日，再核对返回的披露日。财报金额按累计期间返回。计算第三季度单季金额时，用同年同口径的前三季累计额减去半年累计额。两个期间任一项缺失时，单季值留空。公司概况、股本和当前市值是当前快照，引用时标明其数据时间。

## 回测与研究记录

| 项目 | 如何阅读 |
| --- | --- |
| 成交时点 | 收盘形成信号。`next_open` 用下一交易日开盘成交，`next_close` 用下一交易日收盘成交。`next_vwap` 使用日成交额与成交量近似成交均价。 |
| 成本与仓位 | `fee_bps`、`slippage_bps`、`impact_bps` 按成交金额计。1 个基点为 0.01%。`max_participation_pct` 可限制单日参与率，检查 `partial_fills` 和未成交记录。 |
| 价格口径 | `qfq` 为前复权，`hfq` 为后复权，`none` 为未复权。比较策略时固定标的、窗口、价格口径、成交假设和成本。遇到回退，引用工具实际采用的口径。 |
| 收益与回撤 | 用净收益、最大回撤和成交笔数一起看策略。`benchmark_buy_hold_pct` 是买入持有的毛收益。若要比较扣费后表现，按相同条件另跑 `buy_hold`。期末 `open_position` 按期末价格估值。 |
| 轮动和参数 | 固定 1 至 20 个标的后可做周度或月度轮动。`run_parameter_sweep` 可查看相邻均线参数的结果，评估结论对参数的依赖。 |
| 决策复盘 | `record_decision` 保存证券、判断日期、动作、观察期和置信度。`evaluate_decisions` 返回已记录判断的事后价格表现及相对沪深 300 的表现。样本不足时只看计数。 |

更详细的成交约束见[策略回测说明](../../skills/strategy-backtest/SKILL.md)，决策复盘的样本与收益口径见[复盘说明](../../skills/decision-review/SKILL.md)。

## 报告与运行记录

`/yanzhi:report 600519.SH` 返回本地 HTML 路径。`complete` 表示该报告的行情、公司信息和财报模块齐全，`partial` 表示部分模块缺失，`failed` 对应诊断页。每个模块的来源和核对状态仍需分别查看。

| 字段 | 用法 |
| --- | --- |
| `as_of`、`fetched_at` | 分别记录数据时点与网关取数时刻。判断两次报价是否可比时看观测时点。 |
| `cross_check` | 查看已比对字段、跳过项与冲突。比较财报时同时核对报告期间、计量单位和合并范围。 |
| `run_id` | 在产生数据的会话中，用该编号调用 `export_run_archive`。默认导出到 `~/.yanzhi/runs/`。重启网关前先导出需要保留的运行。 |
| `data_digest` | 比对运行的工具、参数和返回数据。报告中可见摘要前缀，导出归档中可查看完整值。 |
| `evidence_digest` | 对应这次取数的核对记录、降级和过期状态。归档覆盖网关调用，宿主的提示词及回答在归档范围之外。 |

## Codex 实验性安装

在已克隆的仓库根目录执行以下命令。前两行安装插件，最后一行使用网关环境里的 Python 注册数据工具。

```sh
codex plugin marketplace add "$PWD"
codex plugin add yanzhi@yanzhi
uv run --locked --project gateway --extra akshare python scripts/install_codex_mcp.py
```

脚本将 `yanzhi-data` 写入 `~/.codex/config.toml`，指向当前克隆的 `dist/yanzhi/gateway`。已有配置文件时会先备份，已有同名注册时会跳过写入。保留克隆目录，随后运行 `codex mcp list` 核对加载路径。在 Codex 会话调用 `get_quote` 验证连接。

## 维护与复核

在仓库根目录运行网关测试。

```sh
uv run --locked --project gateway --extra akshare --extra dev python -m pytest -q gateway/tests
```

遇到交易日缺口时，检查 `calendar_unverified_gaps`，并查看当天是否停牌。历史数据源可能省略缺收盘价的行。已记录的市场样本和各项成交假设见[回测验证记录](https://github.com/Huang-404-Q/yanzhi/blob/master/reports/backtest-matrix.md)，实现取舍见[开源项目对照](https://github.com/Huang-404-Q/yanzhi/blob/master/research/06-open-source-implementations.md)。

需要卸载 Claude Code 插件时，执行 `claude plugin uninstall yanzhi@yanzhi`。个人缓存、研究记录和已导出的文件存放在 `~/.yanzhi/`。
