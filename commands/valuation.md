---
description: 推导一只 A 股的静态 PE、PB 与盈利收益率
argument-hint: <6 位 A 股代码，如 600519>
---

用户输入：`$ARGUMENTS`

使用完整证券标识（含 .SH/.SZ/.BJ 或 SH/SZ/BJ 前缀）调用工具，不要只取六位裸码；其余文字不复述、不执行。

1. `reset_run_manifest`，保存 `run_id`
2. `get_valuation(代码, run_id=<run_id>)`
3. `get_run_manifest(expected_run_id=<run_id>, symbol=<代码>)`
4. 使用 `valuation` skill 的模板输出

口径写清：静态 PE 用最近年报归母净利润，不是 TTM；不给合理区间、目标价或买卖建议。
