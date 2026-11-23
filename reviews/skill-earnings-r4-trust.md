# 财报解读第四轮确认（trust）

**未通过，0 P0 / 5 P1。** 通过门槛为 0 P0 且 0 P1。逐条对照第三轮问题，复核当前技能、命令、网关、测试与 README。全程离线，58 项现有测试通过，另用合成回包和临时 SQLite 复现下列行为。对话呈现依据技能和命令静态核查。 [r3 trust](skill-earnings-r3-trust.md)

## P1 · 行情校验的时点限制仍可能从输出中消失（r3 P1-1）

两份合成行情相隔 600 秒或跨日时，分别返回 `time_mismatch` 和 `as_of_mismatch`，两者 `checked` 均为空。次源只提供日期时，返回带 `time_note` 的 `partial`。技能要求按工具转述校验状态和范围，行情模板只列来源、`as_of` 与缓存状态，硬规则也未要求披露 `secondary_as_of`、这些状态的 `reason` 或 `time_note`。用户可能看到 `partial` 或单个行情时点，无法判断比对是否发生、是否仅为同日比较。行情证据行应写明两源时点、实际比对项及适用的时点限制。 [技能硬规则](../skills/earnings-review/SKILL.md#L42) · [行情模板](../skills/earnings-review/SKILL.md#L129) · [行情时点规则](../gateway/yanzhi_gateway/crosscheck.py#L125) · [次源时点](../gateway/yanzhi_gateway/adapters/multi.py#L68)

## P1 · 缓存校验仍可能被当作本次重新核对（r3 P1-2）

一份带 `ok` 的财报从热缓存返回时没有调用来源。将同一记录改为约 24 小时前并模拟实时源失败后，`stale` 复用了相同的 `cross_check`、`as_of` 与原 `fetched_at`。财报校验模板缺 `cache_state` 和原抓取时点，行情与资料模板也只在 `stale` 时要求原抓取时点。凡 `hit` 或 `stale` 复用校验，应把该校验标为原 `fetched_at` 的记录，并说明 `stale_age_s` 表示缓存记录年龄。 [技能缓存规则](../skills/earnings-review/SKILL.md#L41) · [数据说明](../skills/earnings-review/SKILL.md#L129) · [缓存分支](../gateway/yanzhi_gateway/server.py#L84) · [时点与校验字段](../gateway/yanzhi_gateway/server.py#L161) · [缓存年龄](../gateway/yanzhi_gateway/cache.py#L53)

## P1 · 身份未知与已验证的过期财报仍共享证据摘要（r3 P1-3）

在两个独立运行中使用相同的 8 期缓存载荷，仅将 `identity_verified=true` 改为缺失，再模拟实时源均失败。两次都返回 `stale`、`degraded=true`，身份字段分别为 `true` 与缺失。两次调用的 `evidence_hash` 和两次运行的 `evidence_digest` 均相同。技能对两份财报采用不同的具名结论门槛，证据哈希把缺失默认为 `true`。应在证据摘要中显式区分已验证与未知，或使缺失身份的旧记录失效。 [技能身份门槛](../skills/earnings-review/SKILL.md#L37) · [缓存身份判断](../gateway/yanzhi_gateway/server.py#L147) · [证据哈希](../gateway/yanzhi_gateway/provenance.py#L71)

## P1 · 同一证券的交错调用仍可污染本次双摘要（r3 P1-4）

按 A 重置、B 重置、A 查 4 期、B 查 8 期并取行情和资料的顺序执行。B 用自己的 `run_id` 和代码读取清单，得到 `consistent=true`、`complete=true`、`tool_calls=4`。与独立执行 B 的三项调用相比，两个摘要均改变；按命令流程仍会展示受污染的值。应按 `run_id` 归属每次取数，并在展示前校验清单与本次三项工具、规范化参数及返回结果一致。 [命令流程](../commands/earnings.md#L12) · [取数入账](../gateway/yanzhi_gateway/server.py#L177) · [清单校验](../gateway/yanzhi_gateway/server.py#L284) · [README 并发限制](../README.md#L202)

## P1 · README 所述的 Tushare 财报双源路径无法形成校验证据（r4）

走 `auto` 的实际适配器注册路径，配置合成 token，用东财和 Tushare 的同证券、同报告期、EPS 相同的回包复测。两个适配器均通过身份校验，结果仍为 `unavailable`，原因为报表合并范围未确认。网关要求两源的 `reporting_scope` 都为「合并报表」，Tushare 固定返回「以源站为准（合并范围未确认）」，默认组合的其余次源也无法提供可验证的财报。现有的次源测试给两份合成适配结果直接设置了「合并报表」，因此覆盖不到实际配置。README 应与可用能力一致；恢复双源前需有可核实的报表范围证据。 [README 双源能力](../README.md#L18) · [默认路由](../gateway/yanzhi_gateway/registry.py#L55) · [范围门槛](../gateway/yanzhi_gateway/adapters/multi.py#L169) · [Tushare 范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L254) · [现有测试](../gateway/tests/test_sources.py#L231)
