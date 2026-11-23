---
description: 用日线历史回测 buy_hold 或均线交叉策略
argument-hint: <代码> [buy_hold|ma_cross] [fast] [slow] [days] [fee_bps]
---

用户输入：`$ARGUMENTS`

只接受完整证券标识（含 `.SH/.SZ/.BJ` 或 `SH/SZ/BJ` 前缀）。若参数中出现指数名称、板块名称或其他非参数文字（例如「上证指数」），停止并说明本插件只覆盖 A 股股票，绝不得把裸码或指数静默替换成个股后继续回测。

默认参数：`strategy=ma_cross, fast=20, slow=60, days=500, fee_bps=5`。

1. `reset_run_manifest`，保存 `run_id`
2. `run_backtest(代码, strategy, fast, slow, days, fee_bps, run_id=<run_id>)`
3. `get_run_manifest(expected_run_id=<run_id>, symbol=<代码>)`
4. 使用 `strategy-backtest` skill 的模板输出

必须写清“buy_hold 首个收盘建仓、ma_cross 为严格上穿（必须先严格下穿 fast<slow，再严格上穿 fast>slow；相等既不入场也不出场，窗口开头已在上方不追买）、收盘信号在下一根可用日线收盘执行（通常次日，漏行会顺延）、买入日从买入收盘起计收益、卖出日计到卖出收盘为止、全仓仅收盘成交且未模拟停牌/涨跌停、未复权、手续费”，区分毛收益与净收益及未平仓估值，并同时给出买入持有基准；`data.demo=true` 时首行写「演示数据 · 非真实行情」；`provenance.live_cross_check` 非空时单独报告本轮实时比对，不得用过期缓存的 `cross_check=ok` 代替；窗口过短或缺失收盘时如实报告错误，不自行扩窗或补价格；不预测未来、不推荐策略。
