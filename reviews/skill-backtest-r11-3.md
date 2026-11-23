P1 — `/backtest` 承诺快线从相等转为高于慢线时入场，当前实现要求窗口内先出现快线低于慢线。
输入 `/backtest 600519.SH ma_cross 1 2 6 0`，六个交易日的收盘价依次为 `[10.00, 10.20, 10.20, 10.40, 10.50, 11.13]`。
按命令说明，第 3 日均线相等，第 4 日上穿，第 5 日以 10.50 买入，期末应有 1 笔未平仓交易，策略总收益为 +6.0000%。
实际返回 `trades=0`、`open_position=null`、`total_return_pct=0.0`。命令见 `commands/backtest.md:17`，实现见 `gateway/yanzhi_gateway/backtest.py:102–116`，同一输入的断言见 `gateway/tests/test_backtest.py:165–174`。
