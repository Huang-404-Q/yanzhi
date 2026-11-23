- **P1 · 同一批日线产生不同数据摘要。** 北京时间 2026-11-23 15:25 和 15:35 各开新运行，调用 `run_backtest("600519.SH", strategy="buy_hold", days=5, fee_bps=0)`。两源均返回 11-16 至 11-20 的相同日线，收盘依次为 10、10.1、10.2、10.3、10.4 元，始终只有东财额外返回 11-23 的 10.5 元。
  期望两次 `data_digest` 相同，结算状态变化体现在 `evidence_digest`。实际两次均以 11-20 为末日、总收益均为 4%，但 `unsettled_today_dropped` 从 `null` 变为 `"2026-11-23"`，经 `get_history` 内容哈希改变整次 `data_digest`。位置：`history_adapter.py:42,98–108,214–234,257–272`、`server.py:410–414`、`provenance.py:62–79,191–212`。

- **P1 · 已淘汰的回测运行可被成功导出为缺失记录的归档。** 用上述 5 根有效日线在运行 A 回测一次，执行 20 次 `reset_run_manifest`，再携带 A 的 `run_id` 回测同一组参数，随后向空目录调用 `export_run_archive(A)`。
  期望返回归档不完整的错误。实际返回 `path` 和两个摘要，`tool_calls=2`，原运行的 `get_history` 和 `run_backtest` 均已丢失。内嵌清单标记 `rebuilt=true`、`complete=false`，但导出仅对比剩余调用数。位置：`server.py:97–108,129–140,1121–1157`。
