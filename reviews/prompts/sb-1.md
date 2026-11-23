回测 skill 审查。读 skills/strategy-backtest/SKILL.md、commands/backtest.md、gateway/yanzhi_gateway/backtest.py、server.run_backtest、tests/test_backtest.py。
只报可复现 P0/P1：未来函数、执行价/手续费错误、指标公式或单位错、基准缺失、身份/降级误述、越界建议、窗口/参数错误。主观项 P2。
不跑测试、不联网、不改代码。写入 reviews/skill-backtest-r1-<n>.md，≤6 行。8 分钟。
