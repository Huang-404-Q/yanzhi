- **P1 次源滞后时漏检主源首日缺口。** 空缓存，`run_backtest("600519.SH", "buy_hold", days=5, fee_bps=0)`，东财返回 2026-11-18/19/20/23，新浪返回 11-16/17/18/19/20，收盘均为 10。
  期望在两源并集最近 5 日内识别主源缺 11-17，返回 `SOURCE_ERROR`。实际因两源末日不同而忽略首端缺口，返回 4 日回测且 `history_identity_verified=true`。见 `gateway/yanzhi_gateway/adapters/history_adapter.py:61-67,269-279` 和 `gateway/yanzhi_gateway/server.py:861-873,886-895`。
- **P1 升级后命中旧缓存会绕过首日缺口检查。** 版本 `055e1e3` 于 2026-11-23 11:00（北京时间）对 `600519.SH` 缓存 `d5`，东财只有 11-17/18/19/20，新浪另有 11-16，重叠收盘均为 10。升级并沿用 SQLite 缓存，11:05 请求 `buy_hold(days=5)`。
  期望重取并因缺 11-16 返回 `SOURCE_ERROR`。实际缓存键仍为 `v8`，命中旧 `primary_missing_days=[]`，返回 4 日回测且 `history_identity_verified=true`。见 `gateway/yanzhi_gateway/server.py:145,204-237,861-873,886-895`。
