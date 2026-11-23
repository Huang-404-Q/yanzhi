---
description: 生成一只 A 股的可信速览（行情 + 公司信息 + 最近财报）
argument-hint: <6 位 A 股代码，如 600519>
---

用户输入：`$ARGUMENTS`

先取其中第一个证券代码 token，**保留用户写的交易所后缀**（例如 `600519`、`600519.SH`、`SZ000001`）。不要自行补后缀或改市场；若没有合法代码，直接询问用户，不要猜测。

拿到代码后，使用 `stock-snapshot` skill 的完整流程：

1. `reset_run_manifest`，保存 `run_id`
2. 并行调用 `get_profile(代码, run_id=<run_id>)`、`get_quote(代码, run_id=<run_id>)`、`get_financials(代码, 4, run_id=<run_id>)`
3. 按 skill 模板输出，每个数字带来源与数据时间，并写明交叉校验覆盖范围
4. 末尾输出 `data_digest`、`evidence_digest` 与免责声明

不要使用记忆中的任何市场数字。
