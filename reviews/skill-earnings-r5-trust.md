# 财报解读第五轮确认（trust）

**未通过（0 P0 / 3 P1）。** 通过门槛为 0 P0 且 0 P1。已逐条复核第四轮 5 项 P1，核对当前技能、命令、网关、测试与 README。全程离线，59 项测试通过，另用合成回包和临时 SQLite 重跑关键路径。聊天输出依据技能与命令静态核对。 [第四轮报告](skill-earnings-r4-trust.md)

## P1 · 行情校验仍可能漏报次源时点与未比对原因（r4 第 1 项）

网关复测中，两源相隔 600 秒或跨日分别返回 `time_mismatch` 和 `as_of_mismatch`，两者 `checked=[]`。次源只给同日日期时，返回 `partial`、`checked=["price"]` 和 `time_note`。技能已要求在 `time_note` 或 `time_mismatch` 时加简短提示，但未涵盖 `as_of_mismatch`，也未要求展示次源 `secondary_as_of`、适用的 `reason` 或「仅按同日比较」的实际含义。主源时点也需区分来源。将本地时钟固定在周六，东财适配器为没有行情时点的合成回包填入周六的 `as_of`，与腾讯周五的行情触发 `as_of_mismatch`。用户可能把东财抓取日期读成行情日期。行情证据应逐源标明已知的数据时点或时点未知，并说明实际比对项与限制。 [技能硬规则](../skills/earnings-review/SKILL.md#L42) · [行情模板](../skills/earnings-review/SKILL.md#L130) · [校验时点规则](../gateway/yanzhi_gateway/crosscheck.py#L125) · [东财日期](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L79)

## P1 · 当前缓存键仍可让身份未知与已验证的过期财报共享证据摘要（r4 第 3 项）

`v3` 键隔离了 `v2` 条目，当前缓存读取仍允许缺 `identity_verified` 的载荷。离线在 `v3` 键下先后写入同一份 8 期财报，唯一差异是 `identity_verified=true` 与字段缺失。让两条记录过期并模拟实时源失败，两次均返回 `stale`、`degraded=true`，两份 `evidence_hash` 与 `evidence_digest` 分别相同。技能只允许身份已验证的一份进入具名结论。读缓存时应拒绝缺失身份字段的载荷，或在证据哈希中显式编码未知身份。当前回包的身份门槛和哈希默认值应使用同一口径。 [缓存版本](../gateway/yanzhi_gateway/server.py#L50) · [缓存载荷校验](../gateway/yanzhi_gateway/server.py#L75) · [身份处理](../gateway/yanzhi_gateway/server.py#L169) · [证据哈希](../gateway/yanzhi_gateway/provenance.py#L71) · [技能身份门槛](../skills/earnings-review/SKILL.md#L37)

## P1 · 已逐出的 `run_id` 仍可污染同证券当前运行的双摘要（r4 第 4 项）

两次运行均显式传入有效 `run_id` 且清单仍保留时，原交错场景已隔离。另按 A 重置、19 次其他重置、B 重置的顺序逐出 A，然后用 A 的原始 ID 查同证券 4 期财报，最后让 B 按 `/earnings` 流程完成 8 期财报、行情与资料。网关把 A 的结果记入 B，B 返回 `consistent=true`、`complete=true`、`tool_calls=4`，两个摘要均不同于独立运行 B。技能只检查调用数下限，因此这组摘要仍可被展示。显式传入的未知 ID 应被拒绝，展示双摘要前应核对清单条目、规范化参数与本次返回结果一一对应。 [运行保留与回退](../gateway/yanzhi_gateway/server.py#L29) · [结果入账](../gateway/yanzhi_gateway/server.py#L199) · [清单校验](../gateway/yanzhi_gateway/server.py#L311) · [命令流程](../commands/earnings.md#L12) · [技能复现门槛](../skills/earnings-review/SKILL.md#L65)
