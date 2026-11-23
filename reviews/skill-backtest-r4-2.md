**P1 — CAGR 换算为百分比时溢出，MCP 文本回包无法按标准 JSON 解析。**
- 输入为 `run_backtest("600519", strategy="buy_hold", days=5, fee_bps=0)`，历史源返回 2026-01-05 至 01-09 的收盘价 `[0.01, 0.01, 0.01, 0.01, 750]`，无缺行。
- 期望 `metrics.cagr_pct = null`，其余指标正常返回。口径见 [server.py:878](../gateway/yanzhi_gateway/server.py#L878)。
- 实际 `75000**63 - 1 ≈ 1.3454e307`，仍为有限值，随后乘 `100` 得 `inf`。MCP 文本中的 `Infinity` 使严格 JSON 解析器拒绝整份指标回包。见 [backtest.py:175](../gateway/yanzhi_gateway/backtest.py#L175) 和 [backtest.py:210](../gateway/yanzhi_gateway/backtest.py#L210)。
