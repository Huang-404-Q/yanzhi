- **P1 16:00 前的收盘价跨过刷新时点后被当作新鲜缓存。** 输入为 2026-11-23 北京时间 15:59:59 的冷缓存回测（buy_hold、days=5、fee_bps=0），两源在 16:00 前各返回 11 月 17、18、19、20、23 日的收盘价 10、10、10、10、10.9。网关在 16:00 才生成 fetched_at，此时两源已把末日收盘更新为 11。
  16:01 重跑预期刷新、收益 10%。实际 cache_state=hit、degraded=false、收益 9%，旧值可命中一小时。位置见 gateway/yanzhi_gateway/adapters/history_adapter.py:30–57、gateway/yanzhi_gateway/server.py:210–230,268–276,344–364。
- **P1 固定回溯上限把未请求的交易日误报为主源缺口。** 输入为 2026-11-23 16:05 冷缓存回测（buy_hold、days=5、fee_bps=0），同一 A 股停牌前最后一日为 2025-11-21，复牌后交易日为 2026-11-18、19、20、23。两源均有这 5 根日线，收盘依次为 10、10、10、10、11。
  预期使用 5 根日线、收益 10%。实际东财仅请求 2025-11-23 起，随后报“主源历史缺少 1 个交易日（2025-11-21）”并拒绝回测。位置见 gateway/yanzhi_gateway/adapters/history_adapter.py:127–137,315–322、gateway/yanzhi_gateway/server.py:928–940。
