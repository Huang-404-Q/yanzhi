# 财报解读第四轮确认（integration）

**未通过，0 P0 / 3 P1。** 通过标准为 0 P0 且 0 P1。已离线逐条核对第三轮 4 项 P1，并复核当前技能、命令、网关、测试与 README。网关 58 项测试通过。用本地 MCP stdio 验证了工具注册及下列回包。自然语言路由按技能描述静态复核，Claude Code 和 Codex 宿主未实跑。 [第三轮审查](skill-earnings-r3-integration.md)

## 仍未解决的 P1

### P1 · 同一证券的旧调用仍会污染财报双摘要（R3 P1-2）

在一个 MCP stdio 进程中，让速览的 `get_financials("600519", 4)` 在财报重置前开始、重置后完成。财报完成自己的三项查询后，带新 `run_id` 读取仍得 `consistent=true`、`complete=true`、`tool_calls=4`，同时含 `periods=4` 和 `periods=8`。与独立财报运行相比，两个摘要均改变。取数完成时仍向共享清单入账，财报命令与技能只凭 `consistent` 接受摘要。应将数据调用绑定到各自的运行，并核对清单是否对应本次三项取数的参数和返回证据。 [网关入账](../gateway/yanzhi_gateway/server.py#L177) · [清单校验](../gateway/yanzhi_gateway/server.py#L284) · [命令](../commands/earnings.md#L12) · [技能](../skills/earnings-review/SKILL.md#L57) · [README 并发限制](../README.md#L202)

### P1 · 清单仍把错配交易所判为一致（R3 P1-3 残余）

合法前缀 `SH600519` 已能读取本次清单。对同一份只含三条 `600519.SH` 记录的清单，传同一 `run_id` 和 `600519.SZ`，仍返回 `consistent=true`、`problems=[]`，同一证券入参调用 `get_quote` 则返回 `SYMBOL_ERROR`。清单校验会在证券解析失败后退回裸码比较，因而错误确认交易所不匹配的摘要。命令也把 `600519.SZ` 和 `600519.BJ` 列为格式示例。应按规范化的完整证券标识核对归属，拒绝无法解析的校验入参，并使用实际有效的格式示例。 [命令代码示例](../commands/earnings.md#L8) · [清单代码比较](../gateway/yanzhi_gateway/server.py#L46) · [证券市场校验](../gateway/yanzhi_gateway/utils.py#L80)

### P1 · 离线演示仍可能触发同比与单季停算（R3 P1-4 残余）

冷缓存回包的 `provenance.as_of` 已是最新标准季末 `20250930`，`fields.reporting_scope` 则为「合并报表（演示样本）」。技能列出的通过值为「合并报表」，未约定如何处理该演示标记。另在临时 SQLite 中按 R3 的 `v2` 缓存键和载荷写入旧演示财报，当前 MCP 仍直接命中，返回 `as_of=2026-11-20T15:00:00+08:00` 且缺 `reporting_scope`，按技能规则会停止期间派生。应统一合并口径的约定，并将演示身份保留在来源标记中，同时让旧格式的演示财报缓存失效。 [演示适配器](../gateway/yanzhi_gateway/adapters/fixture.py#L87) · [缓存版本](../gateway/yanzhi_gateway/server.py#L28) · [缓存接纳条件](../gateway/yanzhi_gateway/server.py#L54) · [技能报告期规则](../skills/earnings-review/SKILL.md#L17) · [合并口径规则](../skills/earnings-review/SKILL.md#L25)
