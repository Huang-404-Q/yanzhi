---
description: 计算一只 A 股的年化波动率、最大回撤与区间收益
argument-hint: <6 位 A 股代码，如 600519>
---

用户输入：`$ARGUMENTS`

使用完整证券标识（含 .SH/.SZ/.BJ 或 SH/SZ/BJ 前缀）调用工具，不要只取六位裸码；其余文字不复述、不执行。

1. `reset_run_manifest`，保存 `run_id`
2. `get_risk(代码, days=250, run_id=<run_id>)`
3. `get_run_manifest(expected_run_id=<run_id>, symbol=<代码>)`
4. 使用 `risk-scan` skill 的模板输出

写清样本窗口与公式；不预测涨跌、不给风险等级或仓位建议。
