# 财报解读第三轮确认 · 失败路径

**未通过，0 P0 / 6 P1。** 通过条件为整轮 0 P0 且 0 P1。

复核首轮及二轮的五项问题，并检查当前 `earnings-review`、`/earnings`、网关和 README。离线用模拟上游 DataFrame、内存缓存及临时 SQLite 调用实际网关函数，网关现有测试 55 项通过。聊天输出影响依据 skill 和命令判断，未运行宿主生成回答。 [R1](skill-earnings-r1-fail.md) · [R2](skill-earnings-r2-fail.md) · [命令](../commands/earnings.md#L8) · [README](../README.md#L17)

## 前两轮逐项复核

| R1 / R2 问题 | R3 状态 | 核对结果 |
|---|---|---|
| 1. 非季末被选作最新期，缺季度时可能错减 | 部分修复 | 固定期键已阻止 Q3 缺 H1 时拿 Q1 硬减，非季末也会阻断期间派生。网关仍可用非季末压住有效季末，见 P1-1。 |
| 2. 全空主源被缓存，遮住可用次源 | 部分修复 | 新回包整组全空已能切换次源，`no_overlap` 已要求写「无可比数据」。最新期全空与同版本旧缓存仍可遮住可用数据，见 P1-2。 |
| 3. 身份未验证的财报进入具名解读 | 已修复 | 新浪回退实测 `identity_verified=false`。skill 对 `false` 或缺失只允许标注身份待核实的参考数据及来源，禁止用行情或资料代证，三行结论也要求身份已验证。缓存优先级仍有独立问题，见 P1-5。 |
| 4. Tushare 财报无法命中热缓存或过期回退 | 部分修复 | 新回包使用裸码，实测 `miss → hit → stale`，`stale_age_s=21601`。skill 要求披露报告期和缓存年龄。升级前同为 `v2` 的全码载荷仍读不到，见 P1-3。 |
| 5. 工具异常跳过回退和清单 | 部分修复 | 东财缺 `REPORT_DATE` 已转换为 `AdapterError`。实测可切次源、保留已取主源或回退 stale，无回退时返回并记录 `SOURCE_ERROR`。命令已传本轮 `run_id`，其他解析异常、清单缺项及前缀代码仍有问题，见 P1-4、P1-6。 |

[固定期键与身份规则](../skills/earnings-review/SKILL.md#L17) · [摘要与清单流程](../skills/earnings-review/SKILL.md#L43) · [东财结构检查](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L145) · [Tushare 回包](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L248)

## 仍有实际影响的问题

### P1-1 · 网关的报告期与取数键仍可阻断有效数据

东财混入 `20250331`、`20250930`、`20251130` 后仍返回 `as_of=20251130`、`degraded=false`。skill 会因此停止派生，即使回包中有有效 Q3。东财和 Tushare 的日期校验都只检查日期能否解析。Tushare 接受 `2025-09-30` 后会把它规范成 `periods[0]=20250930`，但 EPS 仍按原日期作键，固定期键找不到该值。离线 fixture 同样触发门槛，其财报 `as_of` 为行情时间 `2026-11-20T15:00:00+08:00`，实际最新期是 `20250930`，且未提供 `reporting_scope`，因此 `/earnings` 的演示路径也无法展示原本有操作数的 Q3 单季推导。应在排序和截断前筛选标准季末，用同一规范期键填充报告期列表、指标及财报 `as_of`，并为 fixture 明确演示口径。 [东财日期与排序](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166) · [Tushare 期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [fixture](../gateway/yanzhi_gateway/adapters/fixture.py#L70) · [skill 门槛](../skills/earnings-review/SKILL.md#L17)

### P1-2 · 最新期无有效指标仍作为正常结果返回

东财 Q3 每项均为 `None`、Q1 有营收，Tushare Q3 有营收。东财检查的是所有返回期是否存在任一非空值，实测仍由东财以 Q3 为最新期返回 `degraded=false`、`cross_check.status=no_overlap`，重复调用命中缓存，清单为 `complete=true`。临时 SQLite 中回放旧版 `v2` 全空载荷也仍命中，绕过新适配器检查。skill 的三行结论门槛缺少「本期有有效指标」。应把最新期覆盖纳入选源及缓存读取，尝试可验证的次源。若本期无任何可用值，明确说明并跳过财务结论和派生。 [东财非空检查](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L183) · [选源](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [缓存读取](../gateway/yanzhi_gateway/server.py#L46) · [结论门槛](../skills/earnings-review/SKILL.md#L65)

### P1-3 · 升级前的 Tushare 财报缓存仍无法回退

R2 与当前网关均用 `v2` 键。按 R2 载荷形状回放 `data.symbol=600519.SH`，缓存年龄 21601 秒，上游失败后得到 `SOURCE_ERROR`；同一键和年龄下，当前裸码载荷可回退 `stale`。旧热缓存也会被同一检查跳过。已有缓存的用户若在升级后首抓遇到故障，会丢掉允许回退的快照。应在缓存读路径兼容规范化后的裸码与旧全码，并继续校验交易所与缓存键。 [R2 缓存版本](skill-earnings-r2-fail.log#L1079) · [热缓存与过期回退](../gateway/yanzhi_gateway/server.py#L76) · [R2 载荷形状](skill-earnings-r2-fail.md#L19)

### P1-4 · 新浪结构异常仍可绕过回退，缺财报的清单仍可被引用

新浪回包缺「日期」时读列抛 `KeyError`。离线实测三条路径：新浪作为次源可使已取得的东财财报丢失，东财失败后新浪会挡住排在后面的可用 Tushare，且该异常会跳过本可用的东财过期缓存。先成功记录行情后复现，清单仅有 `get_quote`，在正确 `run_id` 下仍是 `consistent=true`、`complete=true`、`failures=0`。当前 skill 和命令只核对 `consistent`，也没有明确处理财报工具异常、结构化报错或 manifest 调用失败的分支。应在适配器边界把结构错误转换为 `AdapterError`，财报失败时停止解读并说明原因。引用摘要前核对本轮同证券、同期数的成功财报条目，清单未取回或缺项时标为不可用。 [新浪读取日期列](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L158) · [主次源异常处理](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [财报异常捕获](../gateway/yanzhi_gateway/server.py#L204) · [清单完整性](../gateway/yanzhi_gateway/provenance.py#L195) · [skill 流程](../skills/earnings-review/SKILL.md#L43) · [命令](../commands/earnings.md#L12)

### P1-5 · 新浪未验证参考回包覆盖已验证的过期快照

在临时 SQLite 中把已验证的东财财报设为 21601 秒前，随后令东财不可用。新浪参考回包以 `miss` 返回并覆盖原缓存，`identity_verified=false`。东财恢复后，同一请求仍 `hit` 新浪回包，直到 6 小时财报 TTL 结束。skill 正确禁止用新浪作具名结论，但用户同时失去了在允许年龄内可解读的历史数据和恢复后的主源。应优先尝试合格的已验证快照，并禁止未验证回包覆盖已验证缓存或阻断重新取源。 [新浪回退](../gateway/yanzhi_gateway/adapters/multi.py#L140) · [过期回退与写入条件](../gateway/yanzhi_gateway/server.py#L76) · [SQLite 覆盖](../gateway/yanzhi_gateway/cache.py#L67) · [README 降级策略](../README.md#L20)

### P1-6 · 合法交易所前缀导致清单误判为交错运行

`/earnings` 明确接受 `SH600519`。用该输入完成行情、资料和财报三次调用后，正确的 `run_id` 配 `symbol=SH600519` 实测得到 `consistent=false` 和 `problems=["symbol"]`，改传 `600519` 才通过。清单用 `split(".")[0]` 比较原始输入与条目中的规范代码，导致受支持的前缀写法丢失复现信息。应在清单核验的两端用同一证券解析器规范化后比较，并让 skill 按规范化身份核对回包。 [命令支持的输入与清单参数](../commands/earnings.md#L8) · [清单比较](../gateway/yanzhi_gateway/server.py#L259) · [证券解析](../gateway/yanzhi_gateway/utils.py#L33)
