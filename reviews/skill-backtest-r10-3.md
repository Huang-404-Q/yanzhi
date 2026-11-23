P1 — MCP 日线回测将有歧义的上证 50 裸码解析为深市个股。

- 输入 `run_backtest(symbol="000016", strategy="buy_hold", days=5, fee_bps=0)`，深市行情可用，例如五日收盘依次为 `10, 10, 10, 10, 11` 元。
- 期望报错并要求完整证券标识。`000016.SH` 指向上证 50，属于不支持的指数。见 [commands/backtest.md:8](../commands/backtest.md#L8)。
- 实际取 `000016.SZ` 的个股日线。以上述五日收盘为输入时，回包成功并报告 `total_return_pct=10.0`。
- 回测入口的裸码拦截只覆盖 `000001`，随后按首位 `0` 推断深市并取数。见 [server.py:892](../gateway/yanzhi_gateway/server.py#L892)、[utils.py:68](../gateway/yanzhi_gateway/utils.py#L68)、[server.py:919](../gateway/yanzhi_gateway/server.py#L919)。
