# P1 · 均线相等后误触发买入
输入 `ma_cross, fast=1, slow=2, days=6, fee_bps=5`，2026-11-16 至 2026-11-23 六个交易日收盘依次为 `[10.00, 10.20, 10.20, 10.40, 10.50, 11.13]`。
期望按 `skills/strategy-backtest/SKILL.md:13` 全程空仓，`trades=0`、`total_return_pct=0`、`open_position=null`。快线从未低于慢线。
实际相等日激活买入条件，11-20 以 10.50 买入，11-23 以 11.13 标记未平仓，`trades=1`、`total_return_pct=5.9470`（已扣 5 bps）。
位置 `gateway/yanzhi_gateway/backtest.py:108–118`（相等时设 `armed=True`）、`:200–204`（下一根收盘执行）。
