# 财报解读第六轮确认（integration）

**未通过，0 P0 / 2 P1。** 通过标准为整轮 0 P0 且 0 P1。本次结论限于 integration。离线运行网关现有测试，59 项通过。并发复现使用本地 MCP stdio、`fixture` 和独立临时 SQLite 缓存，仅延迟四期财报适配器返回。Claude Code 与 Codex 的宿主入口和自然语言路由仅做静态核对。 [分级标准](TRUST-PYRAMID.md) · [第五轮记录](skill-earnings-r5-integration.md)

## 第五轮逐条复核

| 第五轮检查项 | 第六轮实测 |
| --- | --- |
| HTML 研报的四期请求混入财报清单 | 原问题已修复。暂停 `generate_report` 的四期取数，完成财报解读三项调用后放行。双方 `run_id` 各自独立，清单各有三条记录。财报解读清单的财报条目为 `periods=8`，放行前后双摘要相同。 [HTML 入口](../gateway/yanzhi_gateway/server.py#L299) · [报告取数](../gateway/yanzhi_gateway/report.py#L218) |
| 显式携带已淘汰 `run_id` 的旧请求混入财报清单 | 原问题已修复。四期取数暂停期间连续重置 20 次，最后一次供财报解读使用。放行前旧清单返回 `consistent=false`、`problems=["run_id"]`。放行后四期调用仅记入恢复的旧清单，新财报清单仍为三条，双摘要相同。HTML 运行遭遇同样淘汰时另见 P1-2。 [清单淘汰与恢复](../gateway/yanzhi_gateway/server.py#L29) |
| 携带仍保留 `run_id` 的速览调用及财报清单检查 | 并发放行带独立 `run_id` 的四期速览请求，财报清单与双摘要保持一致。财报技能已要求核对三类调用恰好匹配，含 `periods=8`。 [速览命令](../commands/stock.md#L10) · [财报技能](../skills/earnings-review/SKILL.md#L57) |
| 第四轮已修复项抽查 | 同一三条清单接受 `SH600519`、`600519.SH` 和 `600519`，拒绝 `600519.SZ`。演示回包为八个标准报告期，`as_of=20250930`，合并范围和财报身份均通过前置条件，营收和归母净利润均有同比及 Q3 单季所需的数值。 [清单校验](../gateway/yanzhi_gateway/server.py#L321) · [演示适配器](../gateway/yanzhi_gateway/adapters/fixture.py#L70) |

## 可复现的阻塞项

### P1-1 · 省略 `run_id` 的四期请求使正常财报解读失去可归属的双摘要

同一 MCP 进程中，先重置清单并发出公开工具 `get_financials(symbol="SH600519", periods=4)`，省略可选的 `run_id`，暂停其适配器。再重置一次，给财报解读的 `get_financials(periods=8)`、`get_quote`、`get_profile` 都带新 `run_id`。取清单时有三条。放行旧请求后重读同一清单，变成四条，同时包含 `periods=4` 和 `periods=8`，两个摘要均改变，仍返回 `consistent=true`、`complete=true`。 [可选参数](../gateway/yanzhi_gateway/server.py#L263) · [完成时选择清单](../gateway/yanzhi_gateway/server.py#L41) · [入账](../gateway/yanzhi_gateway/server.py#L207)

财报解读按技能核对调用明细时，必须将这次三项取数的复现信息标为不可用。直接按清单的 `consistent` 接受摘要也会错误纳入旧请求。 [清单校验](../gateway/yanzhi_gateway/server.py#L343) · [技能检查](../skills/earnings-review/SKILL.md#L65)

### P1-2 · HTML 研报在清单淘汰后把单条调用的双摘要当作完整运行交付

同一 MCP 进程中，发出 `generate_report(symbol="SH600519", out_dir=<临时目录>)`。等它取得行情和资料、进入四期财报适配器后暂停，连续重置 20 次，最后一次跑完财报解读三项调用，再放行 HTML 的财报请求。财报解读的清单仍有三条且双摘要不变。HTML 返回 `status=complete` 和双摘要，页面显示「本次运行是否完整：是（失败 0 次）」，但以返回的 `run_id` 核对，只找到 `get_financials(periods=4)` 一条，清单也返回 `consistent=true`、`complete=true`。页面的数据出处缺少行情和资料两条，双摘要均不同于相同样本下未淘汰的三条清单。 [报告取数](../gateway/yanzhi_gateway/report.py#L218) · [清单恢复](../gateway/yanzhi_gateway/server.py#L41) · [工具交付](../gateway/yanzhi_gateway/server.py#L308) · [页面完整状态](../gateway/yanzhi_gateway/report.py#L334)

## P2（不阻塞）

- 命令内的简版清单说明只点名 `consistent`。命令已明确要求执行完整技能流程，补写三项调用的核对条件属文档措辞优化。 [财报命令](../commands/earnings.md#L10) · [财报技能](../skills/earnings-review/SKILL.md#L65)
