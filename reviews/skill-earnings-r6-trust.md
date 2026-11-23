# 财报解读第六轮确认（trust）

**未通过，0 P0 / 3 P1。** 第五轮三项 P1 逐条复核，两项仍可复现，一项关闭。另在过期财报回退分支复现一项错误归属。59 项网关测试在禁用网络的环境中通过，以下结果来自合成回包和临时 SQLite。整轮通过要求 0 P0 且 0 P1。 [分级与门槛](TRUST-PYRAMID.md) · [第五轮报告](skill-earnings-r5-trust.md)

## P1 · 东财把抓取日期填成行情日期（r5 第 1 项）

将时钟固定在周六 2026-11-28 10:00，令东财现货接口仅返回证券代码和价格，令腾讯返回周五 2026-11-27 15:00 的同价行情。调用 `get_quote("600519.SH")`，实测东财 `as_of=2026-11-28`，校验返回 `as_of_mismatch`、`checked=[]`，理由把抓取日期称为主源日期。将本地时钟和腾讯时点改到同一个交易日，东财的回包仍无行情时点，校验给出「按同日比较」，并返回 `partial`、`checked=["price"]`。两源都明确给出时点且相差 600 秒时，正确返回 `time_mismatch`、`checked=[]`。主源没有提供行情日期时，校验无法确认是否同日。技能目前只为 `time_note` 或 `time_mismatch` 明确要求提示，行情模板也仅列主源 `as_of`，缺少两源各自时点和 `as_of_mismatch` 原因的明确披露要求。 [东财时点赋值](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L79) · [日期与盘中校验](../gateway/yanzhi_gateway/crosscheck.py#L125) · [次源时点](../gateway/yanzhi_gateway/adapters/multi.py#L68) · [技能硬规则](../skills/earnings-review/SKILL.md#L42) · [行情模板](../skills/earnings-review/SKILL.md#L131)

## P1 · 身份缺失与已验证的过期财报仍共用证据摘要（r5 第 2 项）

在当前 `v3` 版本的 `_cache_key("financials", "600519.SH", "p8")` 下依次写入同一份 8 期合并财报，唯一的载荷差异是 `fields.identity_verified` 分别为 `true`、缺失、`false`。每次将该记录置为约 24 小时前，并使实时财报源抛出 `AdapterError`，再执行财报、行情、资料三项调用。三次财报均返回 `stale`、`degraded=true`。身份缺失版有额外的身份警示，且按技能不得用于具名结论。它与 `true` 版的 `evidence_hash` 和整次运行的 `evidence_digest` 分别相同。显式 `false` 版的两个值均不同。网关按未验证处理缺失字段，证据哈希将缺失字段按已验证编码。 [缓存版本](../gateway/yanzhi_gateway/server.py#L58) · [缓存身份处理](../gateway/yanzhi_gateway/server.py#L177) · [证据哈希](../gateway/yanzhi_gateway/provenance.py#L71) · [具名结论门槛](../skills/earnings-review/SKILL.md#L37)

## P1 · 未验证的新回包触发过期回退时，网关可返回另一证券的财报

在 `600519.SH` 的 `v3`、`p8` 缓存键下写入约 24 小时前的合成记录，载荷为 `data.symbol="600000"`、`identity_verified=true`，最新期营收 99 亿元。实时财报源抛出 `AdapterError` 时，网关按证券代码拒绝该缓存。将实时源改为返回 `identity_verified=false` 的参考数据后，`get_financials("600519.SH", 8)` 反而返回这条过期记录，回包中 `data.symbol="600000"`、`provenance.symbol="600519"`、`identity_verified=true`，营收仍为 99 亿元。补完行情与资料后，清单仍返回 `consistent=true`、`complete=true`、`tool_calls=3`。这一回退分支只核对缓存年龄与身份标志，漏掉了证券代码匹配。 [载荷匹配](../gateway/yanzhi_gateway/server.py#L83) · [两条回退路径](../gateway/yanzhi_gateway/server.py#L123) · [回包归属](../gateway/yanzhi_gateway/server.py#L191) · [清单归属](../gateway/yanzhi_gateway/server.py#L347)

## 已关闭 · 被逐出的运行串入当前清单（r5 第 3 项）

按 A 重置、19 次其他重置、B 重置的顺序逐出 A。用原 A 的 ID 查同证券 4 期财报后，B 清单仍为空，4 期记录只进重新建立的 A 清单。B 完成 8 期财报、行情和资料后，清单恰好有 3 条，参数、内容哈希和证据哈希逐条与本次回包一致。双摘要与独立运行 B 相同。技能也已要求检查清单中的三项调用及财报参数 `periods=8`。 [清单选择](../gateway/yanzhi_gateway/server.py#L29) · [技能清单检查](../skills/earnings-review/SKILL.md#L65)

## P2 · 非阻塞

聊天与命令的呈现只做了静态核对，宿主的实际转述未实测。README 的并行说明可以补充显式传入 `run_id` 与省略时的差异。 [命令](../commands/earnings.md#L10) · [README](../README.md#L202)
