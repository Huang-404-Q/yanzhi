# 财报解读第三轮确认（integration）

**未通过，0 P0 / 4 P1。** 通过标准为 P0、P1 均为零。本轮离线复核 R1、R2、财报与速览技能、命令、网关及 README。网关现有测试 55 项通过。通过本地 MCP stdio 验证了工具注册、独立运行和并发归属。自然语言路由依据技能描述静态复核，Claude Code 和 Codex 宿主未实跑。

## 前两轮逐条确认

| 轮次与问题 | 状态 | 本轮依据 |
| --- | --- | --- |
| R1 · `/earnings` 漏读运行清单 | 已修复 | 命令与技能均在三项取数后读取清单。用裸码 `600519` 走独立运行，返回与重置一致的 `run_id`、三条调用和两个摘要。 [命令](../commands/earnings.md#L10) · [技能流程](../skills/earnings-review/SKILL.md#L43) |
| R1 · 财报与速览自动触发条件重叠 | 部分修复 | 同比、单季和显式解读已有路由。泛问最近财报仍有重叠，见 P1-1。 [财报描述](../skills/earnings-review/SKILL.md#L3) · [速览描述](../skills/stock-snapshot/SKILL.md#L3) |
| R1 · README 将财报解读列为尚未实现 | 已修复 | 已登记技能功能、`/yanzhi:earnings 600519` 和两个文件路径，Codex 仍标为实验性。自然语言示例仍只有速览和报告，显式财报入口可查。 [功能状态](../README.md#L22) · [使用](../README.md#L79) · [架构](../README.md#L134) |
| R2 · 泛问最近财报仍可能进入公司速览 | 未修复 | 两条描述仍未明确把以财报为主题的泛问交给 `earnings-review`，见 P1-1。 [财报描述](../skills/earnings-review/SKILL.md#L3) · [速览描述](../skills/stock-snapshot/SKILL.md#L3) |
| R2 · 共用网关时错贴速览的两个摘要 | 部分修复 | 按原顺序让速览重置并取完数后，财报用旧 `run_id` 读取会得到 `consistent=false`、`problems=["run_id"]`。旧请求在财报重置后才完成的情况仍会漏检，见 P1-2。 [归属校验](../gateway/yanzhi_gateway/server.py#L259) · [README 并发限制](../README.md#L202) |

## 仍有实际影响的 P1

### P1-1 · 泛问最近财报仍可能进入速览

「600519 最近财报怎么样」没有指明同比、单季或具体财报变化。速览描述仍覆盖「怎么样」并承诺最近财报指标，其显式分流仅列同比、单季和财报变化解读。若命中速览，用户会收到四期指标表，缺少同报告期同比及单季推导。两条描述应明确将以财报为主题的泛问交给 `earnings-review`。 [财报描述](../skills/earnings-review/SKILL.md#L3) · [速览描述](../skills/stock-snapshot/SKILL.md#L3) · [速览流程](../skills/stock-snapshot/SKILL.md#L29)

### P1-2 · 同一证券的旧调用仍能污染财报双摘要

在同一 MCP stdio 进程中延迟速览的 `get_financials("600519", 4)`。该调用在财报重置前开始，在重置后结束。财报三项查询完成后读取清单，返回 `consistent=true`、`complete=true`、`tool_calls=4`，同时有 `periods=4` 和 `periods=8`，两个摘要均与独立财报运行不同。数据工具完成时向共享清单追加记录，读取端只检查运行编号和证券代码。命令和技能因此会把混入速览调用的摘要当作本轮证据。应将数据调用绑定到各自运行，并校验三项调用的参数与返回证据是否和清单逐项对应。 [记录位置](../gateway/yanzhi_gateway/server.py#L152) · [归属校验](../gateway/yanzhi_gateway/server.py#L259) · [技能取摘要](../skills/earnings-review/SKILL.md#L45)

### P1-3 · 合法前缀代码导致归属校验误报

命令明示支持交易所前缀。离线使用 `SH600519` 成功取得财报、行情、公司资料，三条清单记录均为 `600519.SH`。以命令提取的 `SH600519` 读取同一清单时，得到 `consistent=false`、`problems=["symbol"]`，同一清单改用 `600519` 或 `600519.SH` 可通过。原因是归属校验只用 `split(".")` 取代码，而数据接口用 `resolve_symbol`。正常、无并发的前缀命令也会丢失复现信息。应在归属校验中使用与取数一致的证券解析并核对规范市场。 [接受的代码格式](../commands/earnings.md#L8) · [清单调用](../commands/earnings.md#L15) · [清单比较](../gateway/yanzhi_gateway/server.py#L270) · [统一解析](../gateway/yanzhi_gateway/utils.py#L33)

### P1-4 · 离线演示回包无法进入财报解读的计算流程

`fixture` 财报已有八个标准报告期，含最新 `20250930`、上年同期 `20240930` 和单季推导所需的 `20250630`。MCP 回包却沿用整份 fixture 的行情时点 `2026-11-20T15:00:00+08:00` 作为财报 `provenance.as_of`，且 `provenance.fields` 缺 `reporting_scope`。按技能规则，前者停止期间派生，后者单独也会阻止营收与归母净利润派生。离线演示无法跑通同比与单季两项主功能，自动切换到 fixture 时也受影响。应由财报 fixture 单独提供最新报告期及明确的报表范围。 [演示期间及字段](../gateway/yanzhi_gateway/fixtures/600519.json#L33) · [财报适配器](../gateway/yanzhi_gateway/adapters/fixture.py#L70) · [技能前置条件](../skills/earnings-review/SKILL.md#L17) · [自动演示回退](../gateway/yanzhi_gateway/registry.py#L42)
