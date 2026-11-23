# 财报解读第六轮确认 · 失败路径

**未通过。本审查 0 P0、5 P1。** 整轮须同时满足 0 P0、0 P1。逐条复核 R5 的 6 项 P1，使用合成回包、临时 SQLite 和注册的 MCP 工具进行定向验证。网关 59 项测试离线通过。宿主对话未实测。 [分级与验收标准](TRUST-PYRAMID.md) · [R5 失败路径](skill-earnings-r5-fail.md)

### P1-1：R5 缓存仍会漏掉已有的 Tushare EPS（对应 R5 P1-1）

指标表和利润表分别回放 `2025-09-30`、`2024-09-30` 两期，新取数的 EPS、口径未确认的 ROE 和营收都使用 `20250930`、`20240930`。按 R5 形状将 EPS `1.2`、`1.0` 和 ROE 的期键还原为带连字符的格式，写回同一 `v3` 键。热命中和实时源失败后的 `stale` 回退均保留旧期键，按标准期键查找 EPS 时两期都缺失，导致本期值和同比操作数丢失。 [Tushare 期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L187) · [缓存校验与回退](../gateway/yanzhi_gateway/server.py#L83) · [期间规则](../skills/earnings-review/SKILL.md#L17)

### P1-2：最新期全空的东财旧缓存仍挡住可用次源（对应 R5 P1-2）

东财 `20250930` 所有指标为空、`20250331` 营收为 `100`，Tushare `20250930` 的 EPS 为 `1.2`、营收为 `310`。冷缓存已正确切换到 Tushare 并标降级。回放 R5 可写入同一 `v3` 键的东财载荷后，同一请求返回 `source=eastmoney`、`cache_state=hit`、`degraded=false`，最新期仍全空，可用次源未被调用。 [东财最新期检查](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L221) · [热缓存读取](../gateway/yanzhi_gateway/server.py#L114)

### P1-3：升级后实时失败时无法回退到兼容的 Tushare 旧快照（对应 R5 P1-3）

用当前 Tushare 生成身份已验证、季末期键正常且含有效指标的快照。在同一路由的 `v2` 键下分别写入 `data.symbol=600519.SH` 和 `600519`，再令实时源抛 `AdapterError`。两种载荷在 TTL 内和年龄约 `21601` 秒时均返回 `SOURCE_ERROR`。同一裸码载荷写入 `v3` 键时能在相同年龄以 `stale` 返回。版本隔离使升级后的首次取数在源故障时丢失可复验、仍在回退年龄上限内的快照。 [降级约定](../README.md#L24) · [版本键和年龄上限](../gateway/yanzhi_gateway/server.py#L58) · [过期回退](../gateway/yanzhi_gateway/server.py#L123)

### P1-4：新浪解析异常会中断取数和回退，部分异常漏记清单（对应 R5 P1-4）

新浪返回两行标准季末数据且 DataFrame 行索引为 `[0, 0]`。在东财正常、东财失败但后续 Tushare 正常、东财失败但有约 `21601` 秒的已验证快照三种场景中，均得到 `SOURCE_ERROR`。原因是新浪赋值触发的 `ValueError` 跳过了选源和 SQLite 回退。

再令新浪返回 `{"日期": ["20250930"]}` 字典，通过注册的 `get_financials` 调用，MCP 抛 `UnexpectedToolError`，原因为 `.empty` 触发 `AttributeError`。同一 `run_id` 先记录两次行情和一次资料时，清单仍返回 `consistent=true`、`complete=true`、`tool_calls=3`、`failures=0`，财报失败未记入。新版 skill 要求检查三类条目，按该规则应判复现信息不可用。 [新浪形状读取](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L165) · [新浪重复索引](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L188) · [适配器故障转移](../gateway/yanzhi_gateway/adapters/multi.py#L129) · [错误处理](../gateway/yanzhi_gateway/server.py#L264) · [清单状态](../gateway/yanzhi_gateway/provenance.py#L199) · [skill 清单门槛](../skills/earnings-review/SKILL.md#L65)

### P1-5：新浪参考缓存仍挡住已恢复的东财（对应 R5 P1-5）

冷缓存时令东财失败，新浪 Q3 EPS `1.1` 的回包以 `identity_verified=false`、`degraded=true` 写入缓存。恢复东财并用同一适配器直接取到 Q3 营收 `300` 后，同一网关请求仍返回 `source=sina`、`cache_state=hit`。将缓存年龄推进到约 `21601` 秒后才恢复返回东财。热缓存期间受财报身份门槛限制，无法生成具名业绩结论。 [财报 TTL](../gateway/yanzhi_gateway/server.py#L58) · [热缓存读取](../gateway/yanzhi_gateway/server.py#L114) · [缓存写入](../gateway/yanzhi_gateway/server.py#L175) · [财报身份门槛](../skills/earnings-review/SKILL.md#L37)

R5 P1-6 的错市场示例已改。命令里的七个示例均通过解析，`600519.SZ` 和 `600519.BJ` 均返回 `SYMBOL_ERROR`。用 `SH600519` 调用三个工具，回包裸码经规范化后均匹配 `600519.SH`，清单校验通过。skill 对规范化比较的措辞记 P2，宿主行为未实测。 [命令示例](../commands/earnings.md#L8) · [证券解析](../gateway/yanzhi_gateway/utils.py#L33) · [skill 身份核对](../skills/earnings-review/SKILL.md#L39)
