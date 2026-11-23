**P1 盘中日线触发本应在收盘执行的卖出**
- 输入为北京时间 2026-11-23 10:30、空缓存，调用 `run_backtest("600519", strategy="ma_cross", fast=1, slow=2, days=5, fee_bps=100)`。令东财源依次返回 11/16–11/20 的收盘价 `[10,10,11,12,9]` 及 11/23 的当日盘中日线（`收盘=8`）。
- 期望截至 11/20，11/19 以 12 买入后仍未平仓，按 9 估值，总收益 -25.75%。实际截至 11/23，盘中以 8 记为已卖出（`realized=true`，`open_position=null`），提前扣卖出费，总收益 -34.66%。
- 位置见 `gateway/yanzhi_gateway/adapters/history_adapter.py:106–142`、`gateway/yanzhi_gateway/server.py:735–751`、`gateway/yanzhi_gateway/backtest.py:129–149`。历史源纳入当天，网关将盘中日线直接交给回测作为已完成收盘处理。
