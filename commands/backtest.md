---
description: 用日线历史回测 buy_hold 或均线交叉策略
argument-hint: <代码> [buy_hold|ma_cross] [fast] [slow] [days] [fee_bps] [slippage_bps] [impact_bps] [position_pct] [execution] [adjust] [max_participation_pct] [rebalance]
---

用户输入：`$ARGUMENTS`

只接受完整证券标识（含 `.SH/.SZ/.BJ` 或 `SH/SZ/BJ` 前缀）。若参数中出现指数名称、板块名称或其他非参数文字（例如「上证指数」），停止并说明本插件只覆盖 A 股股票，绝不得把裸码或指数静默替换成个股后继续回测。

默认参数：`strategy=ma_cross, fast=20, slow=60, days=500, fee_bps=5, slippage_bps=0, impact_bps=0, position_pct=100, execution=next_close, adjust=qfq, max_participation_pct=100, initial_capital=1000000, rebalance=daily`。涨跌停检查默认按板块/ST 状态开启，`limit_policy=all_day`；可用 `price_limit_pct=0` 关闭。

1. `reset_run_manifest`，保存 `run_id`
2. `run_backtest(代码, strategy, fast, slow, days, fee_bps, slippage_bps, impact_bps, position_pct, execution, adjust, max_participation_pct, initial_capital, rebalance, price_limit_pct, limit_policy, allow_calendar_gaps, run_id=<run_id>)`
3. `get_run_manifest(expected_run_id=<run_id>, symbol=<代码>)`
4. 若用户问“参数稳不稳/换参数结果如何”，另调用 `run_parameter_sweep(代码, fast_min, fast_max, slow_min, slow_max, step, days=<与刚才回测相同>, 其余成本/仓位/执行参数与刚才一致)`，按邻域中位收益、正收益占比、接近最优占比说明，**不得把单点最优当建议**。
5. 使用 `strategy-backtest` skill 的模板输出

必须按回包 `params`/`assumptions` 写清：严格上穿/下穿（相等保持仓位）、成交时点（next_close / next_open / next_vwap）、目标仓位（daily 再平衡或 none 漂移）、手续费+滑点+冲击、参与率上限（部分成交/顺延）、复权口径、ST/板块涨跌停与封板顺延；区分毛收益与净收益及未平仓估值，并给出买入持有基准；`data.demo=true` 首行写演示；`live_cross_check` 非空时单独报告本轮实时比对；`calendar_unverified_gaps` 非空时说明未确认缺口与可能顺延；窗口过短、缺收盘、日历两源共缺时如实报错，不自行扩窗或补价格；不预测未来、不推荐策略。
