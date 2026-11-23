**P1** 按 README 的 Claude Code 步骤安装后，`/yanzhi:backtest` 仍可能把均线相等报成「严格上穿」。
触发语句为 `/yanzhi:backtest 000001.SZ ma_cross 1 3 6 5`，复现输入为两源一致的六根日线收盘 `10.10、10.08、10.04、10.06、10.07、10.80`。
第 4 日两条均线均为 10.06。安装包误判上穿，在第 5 日买入并报告策略净收益约 +7.20%。按严格上穿应在第 6 日买入，期末净收益为 −0.05%。
位置见 `README.md:37–51`、`.claude-plugin/marketplace.json:13`、`dist/yanzhi/.mcp.json:9`、`dist/yanzhi/gateway/yanzhi_gateway/backtest.py:41`（安装包仍用 `Fraction.from_float`）、`gateway/yanzhi_gateway/backtest.py:43`、`commands/backtest.md:17`。
