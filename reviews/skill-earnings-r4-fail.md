# 财报解读第四轮确认 · 失败路径

**未通过，0 P0 / 7 P1。** 通过条件为整轮 0 P0 且 0 P1。逐项复核 R3 的六个 P1，以下是仍有实际影响的问题。网关 58 项测试离线通过。复现通过模拟上游回包和临时 SQLite 调用当前网关，聊天输出影响依据 skill 和命令静态判断，未运行宿主生成回答。 [R3 失败路径](skill-earnings-r3-fail.md) · [命令](../commands/earnings.md) · [README](../README.md)

### P1-1 · 标准季末仍可能找不到对应的指标值（R3 P1-1）

离线给 Tushare 的指标和利润表传入 `2025-09-30`，网关返回 `periods=["20250930"]`、`as_of=20250930`，但 EPS 的键仍是 `2025-09-30`，营收的 `values` 为空。按 skill 的固定期键查找会漏掉已有的本期值。东财在新取数时已排除 `20251130`，同版本 `v2` 旧载荷仍能热命中并把 `20251130` 当成最新期，触发 skill 停止所有期间派生。验收需同时覆盖 Tushare 两张表的期键和旧缓存读路径。 [Tushare 取数](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L169) · [Tushare 利润表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [缓存](../gateway/yanzhi_gateway/server.py#L54) · [报告期规则](../skills/earnings-review/SKILL.md#L17)

### P1-2 · 最新期全空的主源仍遮住可用财报（R3 P1-2）

东财 Q3 指标全为 `None`、Q1 有营收，Tushare Q3 有 EPS 和营收。实测东财仍作为 `degraded=false` 的 Q3 结果返回并热命中，清单为 `complete=true`。回放整份指标值都为 `None` 的 `v2` 载荷也仍热命中。skill 已要求标注最新期无值，但三行结论门槛依然只检查身份、季末和合并范围。当前路径会放弃可用的次源数据，也未明确在本期无任何有效值时跳过三行结论。 [东财覆盖检查](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L212) · [选源](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [缓存读路径](../gateway/yanzhi_gateway/server.py#L84) · [缺值处理](../skills/earnings-review/SKILL.md#L65) · [结论门槛](../skills/earnings-review/SKILL.md#L84)

### P1-3 · 旧版 Tushare 缓存仍无法命中或回退（R3 P1-3）

同一个 `v2` 键下，新版裸码 `data.symbol=600519` 实测可从 `miss` 到 `hit` 再到 `stale`。把载荷还原为旧版的 `600519.SH` 后，实时源故障时，热缓存和缓存年龄 21601 秒的快照都返回 `SOURCE_ERROR`。升级后首次取数遇到故障会失去原本符合年龄上限的快照。缓存匹配需要识别与请求交易所相符的旧全码。 [缓存版本](../gateway/yanzhi_gateway/server.py#L28) · [载荷校验及回退](../gateway/yanzhi_gateway/server.py#L54) · [旧载荷形状](skill-earnings-r2-fail.md#L19)

### P1-4 · 解析异常仍可跳过回退，缺财报的清单仍可通过（R3 P1-4）

新浪缺「日期」列已走 `AdapterError`。换成日期有效但行索引重复的 DataFrame，实测长度不匹配的 `ValueError` 跳过适配器故障转移，返回 `SOURCE_ERROR`。新浪作为次源时会丢掉已取东财财报，东财不可用时也会跳过后面的可用 Tushare 和符合年龄的东财过期缓存。若模拟新浪回包形状变成字典，`.empty` 抛出的 `AttributeError` 会直接逸出。先记录行情再复现后一条路径，清单仅有 `get_quote`，仍返回 `consistent=true`、`complete=true`、`failures=0`。skill 增加了结构化 `error` 分支，但工具调用抛错、清单调用失败或缺少本轮同证券同参数的成功 `get_financials` 条目时，仍未要求标记摘要不可用。 [新浪解析](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L165) · [源间回退](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [缓存回退边界](../gateway/yanzhi_gateway/server.py#L91) · [清单状态](../gateway/yanzhi_gateway/provenance.py#L199) · [skill 流程](../skills/earnings-review/SKILL.md#L57) · [命令](../commands/earnings.md#L15)

### P1-5 · 未验证的新浪结果仍可遮住已恢复的主源（R3 P1-5）

有合格的已验证快照时，实测网关会先返回该快照。冷缓存下令东财失败，新浪参考回包以 `identity_verified=false` 写入财报缓存。恢复东财后，同一请求仍以 `hit` 返回新浪，直到六小时 TTL 到期才会重新走选源。skill 的身份门槛使这段时间内无法输出具名解读。 [已验证快照优先](../gateway/yanzhi_gateway/server.py#L113) · [缓存优先读取与 TTL](../gateway/yanzhi_gateway/server.py#L28) · [缓存写入](../gateway/yanzhi_gateway/server.py#L129) · [身份门槛](../skills/earnings-review/SKILL.md#L37)

### P1-6 · 清单的证券匹配仍会接受冲突的交易所（R3 P1-6）

用 `SH600519` 完成三次调用后，同形输入查询清单已得到 `consistent=true`。同一 `run_id` 改传 `600519.SZ` 也返回 `consistent=true`，而 `get_financials("600519.SZ", 8)` 会报 `SYMBOL_ERROR`。清单比较在解析失败时截取点号前的代码，导致错误交易所也能认领有效摘要。命令把这个错配形式列为受支持示例，skill 也未明确要求把输入和回包先按同一证券解析规则比较。 [清单匹配](../gateway/yanzhi_gateway/server.py#L46) · [清单核验](../gateway/yanzhi_gateway/server.py#L284) · [命令示例](../commands/earnings.md#L8) · [skill 身份检查](../skills/earnings-review/SKILL.md#L37)

### P1-7 · 配置 Tushare 后，默认路由仍无法形成财报双源证据

按 README 配置 Tushare 后，用实际 `auto` 路由模拟东财和 Tushare 都返回身份已验证的同报告期 EPS。两份数据的字段比较器能核对 `eps_basic@20250930`，网关却始终先因 Tushare 返回「合并范围未确认」而给出 `cross_check.status=unavailable`。这条路由上新浪身份未验证，其余次源不提供财报，所以配置 token 也无法兑现 README 所述的财报双源能力。需要保留口径门槛，并核实次源口径或准确披露当前覆盖。 [README 双源说明](../README.md#L19) · [自动路由](../gateway/yanzhi_gateway/registry.py#L55) · [口径门槛](../gateway/yanzhi_gateway/adapters/multi.py#L169) · [Tushare 回包口径](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L254)
