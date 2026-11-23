P1 — `ma_cross` 的退出条件漏报。`skills/strategy-backtest/SKILL.md:13,56` 和 `commands/backtest.md:17` 要求转述「严格上穿、下一根可用日线收盘成交」，模板没有要求说明持仓时快线等于慢线也发出卖出信号。
用 `fast=1, slow=2, days=6, fee_bps=0` 和连续收盘价 `10, 9.50, 10, 10, 9.20, 10` 可复现。第 4 日以 10 买入，当日两线相等，网关第 5 日以 9.20 卖出，净收益为 −8%。
照模板输出会漏掉决定这笔退出的相等条件。按严格下穿复算会在第 6 日才以 10 卖出，净收益变成 0%。实现见 `gateway/yanzhi_gateway/backtest.py:107–111,193–199`。
