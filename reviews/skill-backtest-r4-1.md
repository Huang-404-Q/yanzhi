无 P0/P1
- 执行与收益归属。`ma_cross` 用收盘信号在下一根可用日线收盘成交。收盘价 `[10,11,12,9,8,9,10]`、快慢线 `1/2` 时，第 3 日以 12 买入，第 5 日以 8 卖出，持仓承担 `12→9→8` 的涨跌。 [backtest.py](../gateway/yanzhi_gateway/backtest.py#L145-L159)
- 手续费。上述序列每边 100 bps 时，首笔平仓毛收益 −33.3333%，净收益 −34.6600%。第 7 日再次买入扣一边费用，策略总净收益 −35.3134%。 [backtest.py](../gateway/yanzhi_gateway/backtest.py#L98-L112)
- 平仓与未平仓记账。首笔记录卖出日价及 `realized=true`。第 7 日新仓期末以 10 估值，净收益 −1%，由 `open_position` 独立返回，未扣卖出费。 [backtest.py](../gateway/yanzhi_gateway/backtest.py#L113-L129)
