- **P1 收盘前裁剪的窗口跨 16:00 被当作新鲜缓存。** 输入为 2026-11-23 北京时间 15:59:59 的冷缓存回测（buy_hold、days=5、fee_bps=0），两源 11 月 16–20 日收盘均为 10，仅新浪已返回 23 日收盘 11。对齐时删掉 23 日，保存 fetched_at 时已过 16:00。
  两源补齐后于 16:01 重跑，预期刷新至 11-23、收益 10%，实际 cache_state=hit、degraded=false、截止 11-20、收益 0%。位置见 gateway/yanzhi_gateway/adapters/history_adapter.py:201–219、gateway/yanzhi_gateway/server.py:210–226,264–272,340–360。
- **P1 固定回溯上限把未请求的交易日误报为主源缺口。** 输入为 2026-11-23 16:05 冷缓存回测（buy_hold、days=5、fee_bps=0），两源均有同一 A 股 08-24、11-18、11-19、11-20、11-23 的日线，期间停牌，收盘依次为 10、10、10、10、11。
  预期使用完整 5 根日线、收益 10%。实际东财仅请求 08-25 起，随后报“主源历史缺少 1 个交易日（2026-08-24）”并拒绝回测。位置见 gateway/yanzhi_gateway/adapters/history_adapter.py:116–126,303–310、gateway/yanzhi_gateway/server.py:919–931。
