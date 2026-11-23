P1｜跨 15:30 的取数可把旧窗口或误判缺日作为盘后结果缓存。
输入｜空缓存，11-23 15:29:59 调用 run_backtest("000001.SZ", strategy="buy_hold", days=5, fee_bps=0)。两源均返回 2026-11-16 至 20 的收盘价 10 元和 11-23 的收盘价 10.50 元。15:31 再以相同参数调用。
期望｜15:31 的回测窗口截至 11-23，总收益 5%，两源核对通过。
实际 A｜若两源均在 15:30 前过滤日线、fetched_at 在 15:30:00 写入，15:31 返回 cache_state=hit、identity_verified=true、degraded=false，窗口仍截至 11-20，总收益 0%。
实际 B｜若东财在 15:30 前过滤、新浪在 15:30 后过滤，网关将 11-23 误判为主源缺日并缓存 300 秒，15:31 仍报“主源历史缺少 1 个交易日”。
位置｜gateway/yanzhi_gateway/adapters/history_adapter.py:147,174,199–214,274–281；gateway/yanzhi_gateway/server.py:202–222,260–268,349–356,910–922。
