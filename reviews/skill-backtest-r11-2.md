**P1 夏普漏报非零波动。** 输入 `buy_hold`、`fee_bps=0`，连续 5 个交易日收盘 `[241578.17,149303.52,92274.65,57028.87,35245.78]`。按 `gateway/yanzhi_gateway/server.py:1002` 的公式，四段收益的标准差非零，期望夏普约 −8.63×10¹⁴。实际为 `null`，归一化方差约 3.37×10⁻²⁸，被 `gateway/yanzhi_gateway/backtest.py:241–248` 的 10⁻²⁷ 门槛过滤。

**P1 均线入场口径与回测指标不一致。** 输入 `ma_cross`、`fast=2`、`slow=3`、`fee_bps=5`，连续 7 个交易日收盘 `[10,10,10,10.50,11,11.99,12.50]`。`skills/strategy-backtest/SKILL.md:13` 要求先有 `fast<slow`，期望总收益 0%、暴露 0%、交易 0 笔。`gateway/yanzhi_gateway/backtest.py:108–118` 在两线相等时激活入场，实际总收益 13.5795%、暴露 33.3333%、未平仓 1 笔。
