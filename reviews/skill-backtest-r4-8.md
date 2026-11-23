P1 · buy_hold 把首日收盘扣费并入次日收益，扭曲日收益夏普。
复现输入：5 个连续交易日收盘价 [100, 102, 102, 102, 102]，buy_hold，fee_bps=200。净值依次为 0.98、0.9996、0.9996、0.9996、0.9996。
期望日收益 [-2%, +2%, 0, 0, 0]，夏普 0。实际按 [-0.04%, 0, 0, 0] 计算，夏普 -9.1652。
位置：gateway/yanzhi_gateway/backtest.py:133–164 合并了两个交易日，gateway/yanzhi_gateway/server.py:901 声明按日收益计算。gateway/tests/test_backtest.py:48–53 固定了合并后的夏普。
