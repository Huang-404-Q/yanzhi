---
description: 复盘已记录的研究建议在后续行情中的方向/alpha 表现
argument-hint: "[代码] [window_days]"
---

用户输入：`$ARGUMENTS`

这是一个**决策质量复盘**，不是组合回测。只使用 `evaluate_decisions` 的返回，不预测未来。

1. 解析代码（可选）与 `window_days`（可选，1–250；0 表示每条建议自己的 horizon）。
2. 调用 `evaluate_decisions(symbol=<代码或空>, window_days=<window>, as_of=<今天>)`。
3. 按 `decision-review` skill 的模板输出：汇总、按动作、最多 20 条明细、无法评估原因。
4. `price_basis` 不是 `qfq` 时明确写“价格口径为回退/混合，不是前复权”；`sample_is_meaningful=false` 时只写“样本不足，仅供观察”，不得下结论或排名。
5. 不计算年化/夏普，不把 alpha 说成策略收益，不推荐未来操作。

若用户要“记录一个判断”，改用 `record_decision`：必须先确认代码、判断日、动作、持有期和置信度；用户没给持有期/置信度时先问，不得用默认 5 日/50 静默写入。
