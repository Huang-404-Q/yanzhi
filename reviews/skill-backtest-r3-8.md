P1｜首日建仓手续费可被次日上涨掩盖，最大回撤误报为零。
- 输入 5 日收盘价 `[100, 110, 110, 110, 110]`，`strategy="buy_hold"`，`fee_bps=200`。
- 期望首日扣费后净值 0.98、次日回升至 1.078，最大回撤 −2.0000%。实际曲线从 1 直接跳到 1.078，`max_drawdown_pct=0.0`。
- `gateway/yanzhi_gateway/backtest.py:122–127,150–163` 漏记首日扣费后的净值，违反 `gateway/yanzhi_gateway/server.py:812` 的回撤口径。`gateway/tests/test_backtest.py:36–38` 用平价序列，次日净值仍为 0.98，掩盖了漏记。
