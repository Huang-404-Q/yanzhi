---
description: 对固定 ETF/行业/股票池做等权动量轮动回测
argument-hint: <代码1,代码2,...> [top_n] [lookback] [monthly|weekly] [days]
---

用户输入：`$ARGUMENTS`

这是一个**组合轮动回测**，不是单标的策略回测，也不是建议复盘。

1. 解析逗号分隔的标的池（1–20 个完整代码），以及可选 `top_n`、`lookback`、`rebalance`、`days`。
2. `reset_run_manifest`，保存 `run_id`。
3. 调用 `run_rotation_backtest(symbols=<池>, lookback=<默认20>, top_n=<默认2>, rebalance=<默认monthly>, defensive=<可选>, days=<默认500>, fee_bps=5, slippage_bps=0, buffer=0, max_weight=1, adjust="qfq", run_id=<run_id>)`。
4. `get_run_manifest(expected_run_id=<run_id>, symbol=<池中第一个代码>)`。
5. 按 `rotation-backtest` skill 输出轮动 vs 等权基准、换手、成本、告警。

禁止：先看结果再改标的池、把轮动收益说成单只股票收益、用 raw_fallback 冒充前复权、预测未来或推荐配置。
