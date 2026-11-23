# 财报解读第二轮确认（trust）

首轮 5 项 P1 复核结果为 **0 FIXED、3 PARTIAL、2 STILL**。本轮仍有 **0 P0、5 P1**。审阅了财报技能、`/earnings` 命令、README 和 `stock-snapshot` 的 description，并用本地数据验证了下列网关行为。宿主中的模型输出按当前指令作静态判断。

## 1. P1 · PARTIAL · 身份未核验的财报仍可进入正式结论

技能已要求证券代码匹配并检查身份标记。对于代码匹配但 `provenance.fields.identity_verified=false` 的财报，规则只要求首行警示，正文仍按模板填同比、单季推导和正式结论。新浪财报回包没有证券代码，适配器把请求解析出的代码写入 `data.symbol`，所以匹配该字段无法核验财报归属。离线模拟亦确认，带数字的未核验财报可以与同代码、身份已核验的 `get_profile` 一起返回。正式结论及衍生计算需要以财报自身的身份核验结果作为前置条件。 [身份规则](../skills/earnings-review/SKILL.md#L23) · [正式结论模板](../skills/earnings-review/SKILL.md#L51) · [新浪财报返回](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L223) · [网关溯源](../gateway/yanzhi_gateway/server.py#L101)

## 2. P1 · PARTIAL · 财报与行情校验的状态和覆盖范围仍可混淆

技能已要求转述实际核对的指标与期间，并提示列出未覆盖项。模板仍只有一条共用校验说明，缺少按工具列明 `missing`、`skipped` 的具体原因与 `conflicts` 的要求，也未规定怎样说明空 `cross_check`、`no_overlap`、`unavailable` 及行情的 `time_mismatch`、`as_of_mismatch`。离线样例中，两源营收不同，但唯一参与核对的是 `eps_basic@20250930`，状态仍为 `ok`。去掉共同报告期后返回 `no_overlap`。单条状态容易让正文的营收、归母净利润和每股净资产被当作已获双源核验，也容易掩盖另一工具未完成核对的原因。 [校验规则](../skills/earnings-review/SKILL.md#L27) · [数据说明模板](../skills/earnings-review/SKILL.md#L85) · [财报可比指标](../gateway/yanzhi_gateway/crosscheck.py#L81) · [财报状态](../gateway/yanzhi_gateway/crosscheck.py#L299) · [行情时点状态](../gateway/yanzhi_gateway/crosscheck.py#L125) · [空校验对象](../gateway/yanzhi_gateway/server.py#L115)

## 3. P1 · PARTIAL · 缓存复用的旧校验仍可被当成当次核验

技能已禁止把 `stale` 行情称为当前价，取数流程也已去掉提供当前价格与市值的要求。降级和缓存状态仍共用一行，缺少逐工具标注 `as_of`、`cache_state` 和原始 `fetched_at` 的要求。离线模拟中，次日实时行情失败后，回退结果完整复用了前一天的 `cross_check=ok` 和 `fetched_at`。若只填校验状态和「N 秒前」，读者无法确定校验是哪次抓取完成的。`stale_age_s` 计算的是缓存记录年龄，行情的数据时点由 `as_of` 表示。 [过期行情规则](../skills/earnings-review/SKILL.md#L26) · [数据说明模板](../skills/earnings-review/SKILL.md#L90) · [缓存复用](../gateway/yanzhi_gateway/server.py#L73) · [返回的时点字段](../gateway/yanzhi_gateway/server.py#L136) · [缓存年龄](../gateway/yanzhi_gateway/cache.py#L53)

## 4. P1 · STILL · 证据摘要无法区分身份状态和未完成核对的原因

README 说明了两类摘要的用途，技能模板仍只解释 `data_digest`。`evidence_hash` 仍遗漏 `provenance.fields.identity_verified` 与 `cross_check.reason`。离线固定调用参数、数据、来源与 `degraded=true`，分别翻转身份标志、改变 `unavailable` 的原因，两次都得到相同的 `evidence_digest`。仅凭该摘要，无法审计财报身份或未核对原因是否发生变化。 [README 摘要说明](../README.md#L124) · [复现模板](../skills/earnings-review/SKILL.md#L95) · [证据哈希](../gateway/yanzhi_gateway/provenance.py#L71)

## 5. P1 · STILL · 共享网关进程可把另一只股票的摘要附到当前财报

README 提醒运行清单是进程级的。技能和命令仍直接采用末次读取结果，缺少保存重置返回的 `run_id`、与末次清单比对、核对工具与参数的步骤。离线按顺序模拟并发交错，A 取完 `600519` 的三份数据，B 重置后取完 `000001.SZ` 的三份数据，随后 A 读取清单。A 得到 B 的 `run_id` 和两个摘要，清单仍为 `complete=true`、`tool_calls=3`。同一进程有重叠分析时，报告可把另一只股票的证据写成自己的复现信息。 [README 已知限制](../README.md#L202) · [技能流程](../skills/earnings-review/SKILL.md#L31) · [命令流程](../commands/earnings.md#L10) · [进程级清单](../gateway/yanzhi_gateway/server.py#L25) · [读取与重置](../gateway/yanzhi_gateway/server.py#L260)
