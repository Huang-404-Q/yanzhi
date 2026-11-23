**P1｜均线容差漏掉买入信号，策略收益少计 5 个百分点**

- 输入 `ma_cross(fast=90, slow=91, days=93, fee_bps=0)`，连续 93 个交易日，第 1–92 日收盘均为 1500（第 3 日为 1500.01），第 93 日收盘为 1575。
- 期望第 91、92 日快线均高于慢线 `0.01/(90×91) ≈ 1.221×10⁻⁶`，第 92 日以 1500 买入，期末 `total_return_pct=5.0`，`open_position` 以 1575 标记。
- 实际两日的正差均低于约 `1.5×10⁻⁶` 的阈值，窗口内无成交，`total_return_pct=0.0`、`open_position=null`。[信号阈值](../gateway/yanzhi_gateway/backtest.py#L75) · [次日成交](../gateway/yanzhi_gateway/backtest.py#L153)
