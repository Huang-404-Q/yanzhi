**P1 — 恒定日收益产生虚假的巨额夏普。** 输入 `buy_hold, fee_bps=0, days=30`，30 个连续交易日的收盘价为 `0.01 × 2^i`（`i=0…29`，末价 5,368,709.12）。
期望末值 536,870,912，29 段收益均为 +100%，`metrics.sharpe=null`。按源码推演，实际 `metrics.sharpe≈1.1×10¹⁶`。
累计对数净值相减引入舍入误差，归一化方差约 `2.0e-30`，越过 `1e-30` 阈值。现有四段等收益用例未覆盖此反例。[净值差分](../gateway/yanzhi_gateway/backtest.py#L190-L208) · [方差判定](../gateway/yanzhi_gateway/backtest.py#L234-L241) · [现有用例](../gateway/tests/test_backtest.py#L48-L53)
