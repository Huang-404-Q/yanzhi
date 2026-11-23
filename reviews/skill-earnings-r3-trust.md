# 财报解读第三轮确认（trust）

**未通过：0 P0 / 5 P1。** 前两轮的 5 项问题中，1 项 FIXED、4 项 PARTIAL。本轮新增 1 项 P1。审阅当前财报技能、`/earnings` 命令、网关和 README。全程离线，55 项现有测试通过，另用 fixture、合成回包和临时 SQLite 复核网关实际行为。对聊天文本的判断基于当前技能指令，未实测宿主模型生成。 [首轮](skill-earnings-r1-trust.md) · [次轮](skill-earnings-r2-trust.md)

## 前两轮逐项复核

| 前两轮问题 | 第三轮结果 | 核对依据 |
|---|---|---|
| 1. 未核验财报进入正式结论 | FIXED | 财报自身身份为 `false` 或缺失时，只列身份待核实的参考数据与来源，三行结论也设有身份门槛。行情和公司资料不得替代财报核验。 [身份硬规则](../skills/earnings-review/SKILL.md#L31) · [摘要门槛](../skills/earnings-review/SKILL.md#L70) |
| 2. 校验状态及覆盖范围混淆 | PARTIAL | 已要求逐工具报告实际指标、期间、缺项、跳过及分歧。财报模板已单列，补了空校验、`no_overlap` 和 `unavailable`。行情时点限制及正文未核验数字仍有缺口，见 P1-1。 [校验硬规则](../skills/earnings-review/SKILL.md#L36) · [数据说明](../skills/earnings-review/SKILL.md#L110) |
| 3. 过期数据及旧校验被写成本次结果 | PARTIAL | `stale` 明确称历史快照，行情和资料的过期模板要求原抓取时间。财报及普通缓存命中仍缺少校验抓取时点要求，见 P1-2。 [缓存硬规则](../skills/earnings-review/SKILL.md#L35) · [数据说明](../skills/earnings-review/SKILL.md#L110) |
| 4. 证据摘要遗漏身份和未核对原因 | PARTIAL | 固定参数和数据，单独翻转显式身份或修改 `cross_check.reason` 均只改变证据摘要。技能也已解释两个摘要的用途。旧缓存缺失身份与显式核验通过仍产生同一摘要，见 P1-3。 [证据哈希](../gateway/yanzhi_gateway/provenance.py#L71) · [摘要口径](../skills/earnings-review/SKILL.md#L117) |
| 5. 并发运行误用另一证券的摘要 | PARTIAL | 命令和技能保存并传回 `run_id`。A 取数后 B 重置再取数，A 旧 ID 现会被拒绝。清单仍共享，网关未核对预期的工具与参数，见 P1-4。 [命令](../commands/earnings.md#L10) · [清单校验](../gateway/yanzhi_gateway/server.py#L260) · [README 并发限制](../README.md#L202) |

## 仍有实际影响的 P1

### P1-1 财报正文的主要数字和行情时点仍可能被误读为已核验

离线样本让两源营收分别为 100 和 200，唯一参加比对的是 `eps_basic@20250930`，结果为 `ok`，`missing=[]`。营收、归母净利润和每股净资产从未进入这套校验，逐字转述返回的缺项无法说明正文的哪些数字仍是单源。行情相隔 600 秒或跨日时分别返回 `time_mismatch`、`as_of_mismatch`，两者的 `checked` 均为空。只有日期时还可能返回带 `time_note` 的 `partial`。当前规则未要求披露这些时点原因，模板的行情一行也只列来源、时点和缓存状态。

财报正文应明确标出所引用而未核对的指标和期间，并在受分歧影响的摘要或表格旁标明两源差异与待核状态。行情应独立写明实际核对时点、未比较的原因和核对范围。 [技能摘要](../skills/earnings-review/SKILL.md#L65) · [技能数据说明](../skills/earnings-review/SKILL.md#L110) · [财报可比指标](../gateway/yanzhi_gateway/crosscheck.py#L81) · [财报校验状态](../gateway/yanzhi_gateway/crosscheck.py#L299) · [行情时点状态](../gateway/yanzhi_gateway/crosscheck.py#L125)

### P1-2 缓存财报附带的旧校验仍可能被当作当次核验

在临时 SQLite 中写入带 EPS 校验的财报后，先读热缓存，再将记录设为约 24 小时前并模拟实时源失败。`hit` 和 `stale` 都完整复用原 `cross_check`、`fetched_at` 与 `as_of`。技能的财报校验行未要求注明缓存状态与原校验所属的抓取时点，只有行情和资料的 `stale` 模板要求原抓取时间。财报有效缓存期为 6 小时，命中时直接沿用旧 `ok`，本次调用不会重新请求两个来源。

逐工具标明来源、`as_of`、`cache_state` 与适用的降级原因。凡 `hit` 或 `stale` 复用校验，都注明它来自原抓取 `fetched_at`，并把 `stale_age_s` 说明为缓存记录年龄。 [缓存说明模板](../skills/earnings-review/SKILL.md#L110) · [财报 TTL](../gateway/yanzhi_gateway/server.py#L28) · [网关缓存路径](../gateway/yanzhi_gateway/server.py#L76) · [溯源时点](../gateway/yanzhi_gateway/server.py#L136) · [缓存年龄](../gateway/yanzhi_gateway/cache.py#L53)

### P1-3 旧缓存缺失身份标志与显式通过的证据摘要相同

技能对缺失身份和显式 `true` 采用不同的结论门槛。网关读取旧缓存和计算证据哈希时却均把缺失默认成 `true`。工作区同版本 v2 缓存已有缺失身份标志的东财记录。离线将其中一条 4 期键记录的载荷放入临时库的 8 期键以验证同一读取路径，仅加上或去掉 `identity_verified=true`，两次都返回 `hit`、`degraded=false`，证据摘要完全相同。摘要因而无法识别一次输出具备的财报身份前提在另一次已缺失。

读缓存时应显式保留身份未知状态或让无身份元数据的旧记录失效，并在摘要中区分已验证与未知。 [技能身份门槛](../skills/earnings-review/SKILL.md#L31) · [网关缓存身份判断](../gateway/yanzhi_gateway/server.py#L122) · [证据哈希默认值](../gateway/yanzhi_gateway/provenance.py#L80)

### P1-4 同一证券的交错调用仍可混入一次财报解读的摘要

离线顺序为 A 重置、B 重置、A 的 4 期查询入账、B 完成自己的 8 期财报与行情和资料查询。B 带自己的 `run_id` 和同一证券代码读取，仍返回 `consistent=true`、`complete=true`、`tool_calls=4`。与只执行 B 三项的运行相比，两个摘要均包含了额外调用。该顺序可在串行处理工具请求时发生。

调用入账应带运行归属。财报技能在展示摘要前，还应核对清单恰好覆盖本次三项工具的规范化参数与相应返回。 [进程级清单](../gateway/yanzhi_gateway/server.py#L25) · [调用入账](../gateway/yanzhi_gateway/server.py#L152) · [清单验证](../gateway/yanzhi_gateway/server.py#L260) · [技能复现步骤](../skills/earnings-review/SKILL.md#L45)

### P1-5 合法的交易所前缀会使正确运行的摘要误判为不可用

命令允许 `SH600519` 等前缀写法。离线用 `SH600519` 完成三项查询，网关把清单入参记作 `600519.SH`。用原写法和正确的 `run_id` 读同一清单，会得到 `consistent=false`、`problems=["symbol"]`，改用 `600519.SH` 即通过。按命令将用户原写法传给清单校验时，一次正常解读会失去全部复现信息。

校验入口应与取数工具共用 `resolve_symbol`，用规范证券标识比较清单参数。 [命令支持的格式](../commands/earnings.md#L8) · [证券代码解析](../gateway/yanzhi_gateway/utils.py#L33) · [写入规范入参](../gateway/yanzhi_gateway/server.py#L152) · [校验按点切分](../gateway/yanzhi_gateway/server.py#L270)
