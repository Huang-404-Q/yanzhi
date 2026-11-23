P1｜已知结算缺口跨日被当作回测成功。输入：北京时间 2026-11-23 15:35 两源仅东财有当日线，网关对齐后缓存截至 11-20 的 5 根收盘（10、10.1、10.2、10.3、10.4）；期间无刷新，11-24 09:00 两源报错，新运行调用 `run_backtest("600519.SH", strategy="buy_hold", days=5, fee_bps=0)`。
期望：结算后拒用带 `unsettled_today_dropped=2026-11-23` 的缓存，MCP `isError=true`、清单 `complete=false`。实际：次日 15:30 前先返回 `False`，MCP 回传 `cache_state=stale`、收益 `4.0%`、清单 `complete=true`。位置：`gateway/yanzhi_gateway/server.py:210–222,280–299,932–942`。
P1｜Claude Code 市场包仍会用已跨收盘的缓存回测。输入：按 README 安装市场包，2026-11-23 14:50 缓存同上 5 根已收盘日线，16:05 两源报错，新运行以同样参数回测。
期望：与源码网关一致，拒用跨收盘缓存并返回 MCP `isError=true`。实际：市场包仍回传 `cache_state=stale`、收益 `4.0%`。位置：`.claude-plugin/marketplace.json:13`、`dist/yanzhi/.mcp.json:9`、`dist/yanzhi/gateway/yanzhi_gateway/server.py:280–286`（源码对应 `gateway/yanzhi_gateway/server.py:280–291`）。
