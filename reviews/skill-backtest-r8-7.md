1. **P1 归档在运行淘汰时丢失全部回包。** 对 `600519.SH` 以 5 个已收盘日（收盘价 10、10.1、10.2、10.3、10.4 元）完成 `buy_hold` 回测，导出该 `run_id` 时在 `Path.mkdir` 暂停，另发 20 次 reset 淘汰该运行，再恢复导出。
   期望导出两条回包或返回运行已淘汰的错误。实际成功写出 `manifest.complete=true`、`manifest.tool_calls=2`、`calls=[]`，MCP 返回 `tool_calls=0`。`gateway/yanzhi_gateway/server.py:97–107,1085–1117` 在锁外取 manifest，淘汰后才在锁内取回包。
2. **P1 并发 reset 将 MCP 回测故障归到另一个运行。** 在运行 A 用上述行情成功回测，再省略 `run_id` 重跑同一回测。用 SQLite 独占锁阻塞缓存读取，在读取超时前 reset 创建运行 B，保持独占锁直到读取报错。
   期望 MCP `isError=true`、A 的 `failures=1`、`complete=false`，B 无记录。实际 MCP `isError=true`，A 仍为 `failures=0`、`complete=true`，B 记录该错误。`gateway/yanzhi_gateway/server.py:51–74,403–421,881–909` 的异常包装拿不到回测已固定的运行 ID。
