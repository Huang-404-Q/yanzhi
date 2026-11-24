你是独立审查员 #4（干净上下文）。只读仓库 D:/workplace/金融助手插件，审查刚新增的回测能力批次：复权(qfq/hfq/raw/full fallback)、next_open / next_vwap、position_pct + rebalance(daily/none)、slippage/impact、max_participation_pct 部分成交与顺延、ST/板块涨跌停与 limit_policy、交易日历共缺/停牌/内置日历。
重点维度：流动性与部分成交：max_participation_pct、initial_capital 折算、部分成交后的平均成本/剩余委托/取消、blocked/partial 输出。
必读：gateway/yanzhi_gateway/backtest.py、server.py 的 run_backtest/get_history、adapters/history_adapter.py、calendar.py、indices.py、gateway/tests/test_backtest.py、test_round1_fixes.py、skills/strategy-backtest/SKILL.md、commands/backtest.md。
只报仍存在的、在真实 A 股日线范围（价格>0.001且<1e7，单日变动<=1000倍）可复现的 P0/P1：写输入、期望、实际、代码位置。已知并已披露、不算 P1：无 L2/逐笔、VWAP 是日级近似、参与率是日级部分成交、内置日历到 2026 底、新浪上游 dropna 只能靠日历发现。不要改代码、不要跑测试或联网。写入 reviews/feat-backtest-r1-4.md，最多 6 行；无 P0/P1 写“无 P0/P1”并给 3 行核对项。
