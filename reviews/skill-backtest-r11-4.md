P1 并发写入会用旧快照覆盖新快照，回测仍将旧结果标为已验证。
复现用两个网关进程共享空 SQLite 缓存。交易日 16:00 后，A 调用 `get_history('600519.SH', 5)`，两源收盘均为 `[10,10,10,10,10]`，生成 `fetched_at` 后暂停在缓存写入前。B 用相同参数取到同五日的更正收盘 `[10,10,10,10,11]`（两源一致）并写入，再恢复 A 写入。
随后调用 `run_backtest('600519.SH', strategy='buy_hold', days=5, fee_bps=0)`，期望缓存命中且 `total_return_pct=10.0`，实际缓存命中且 `total_return_pct=0.0`、`history_identity_verified=true`、`degraded=false`。
`gateway/yanzhi_gateway/server.py:368–375` 先生成抓取时间再写缓存，`gateway/yanzhi_gateway/cache.py:67–83` 却用实际写入时间排序，允许旧快照覆盖新快照。
