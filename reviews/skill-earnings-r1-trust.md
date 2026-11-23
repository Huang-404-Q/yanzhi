# 财报解读可信度审查

## P1　证券身份未验证的财报仍会进入正式结论

技能只要求真实来源降级时加首行提示，随后仍按公司名称和代码输出收入、利润、同比和单季结论。Sina 财报回包没有证券代码，直连或自动路由只剩这一路时，网关可以把数字连同 `provenance.fields.identity_verified=false` 返回。即使 `get_profile` 核对了公司名称，也无法证明这组财报数字属于该公司。技能应先检查财报自身的身份标志。身份未验证时，应将正式财报结论及其衍生计算标为不可用。如需展示原始数字，应单列为身份待核实的参考数据，不计入双源证据。 [技能规则和流程](../skills/earnings-review/SKILL.md#L16) · [Sina 身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L237) · [未验证回退](../gateway/yanzhi_gateway/adapters/multi.py#L133) · [网关返回标志](../gateway/yanzhi_gateway/server.py#L101)

## P1　交叉校验模板遗漏实际状态，也未限定结论覆盖的报告期和指标

技能要求转述覆盖范围，但只列四种状态，且财报与行情共用一条模板。财报无共同报告期或所有待比指标都因口径不同而跳过时，比较函数返回 `no_overlap`。即使财报返回 `ok`，也只表示 `checked` 中的指标与报告期在容差内，营收、归母净利润和每股净资产从未参与这套财报双源比较。离线样例只核对一个报告期的 EPS，仍返回 `ok`。应按工具分别转述状态、次源、`checked` 的指标与报告期、`missing`、`skipped` 的原因及 `conflicts`，并明确标出正文引用但未覆盖的主要数字。`no_overlap`、`unavailable` 及行情的 `time_mismatch`、`as_of_mismatch` 应说明未完成核对及原因。`cross_check` 为空时应明确说明未提供校验证据。 [技能硬规则](../skills/earnings-review/SKILL.md#L17) · [技能模板](../skills/earnings-review/SKILL.md#L74) · [财报可比指标](../gateway/yanzhi_gateway/crosscheck.py#L81) · [财报期间与状态](../gateway/yanzhi_gateway/crosscheck.py#L258) · [行情时点状态](../gateway/yanzhi_gateway/crosscheck.py#L124) · [空校验对象](../gateway/yanzhi_gateway/server.py#L115)

## P1　过期回退可被写成当前价格，旧校验可被写成本次校验

流程要求用 `get_quote` 提供「当前价格与市值」，数据说明只有一处笼统的缓存状态。网关分别为行情、财报和公司资料取数，因此可能在财报正常时返回过期行情。缓存命中或过期回退还会复用该记录附带的 `cross_check`。首行应继续按 `source=fixture` 优先标明演示，真实来源按受影响工具说明降级原因。具体数字旁应写明该工具的 `as_of` 和 `cache_state`，将过期行情称为历史快照，并说明 `stale_age_s` 是缓存记录的年龄。复用的交叉校验应注明来自原抓取时点 `fetched_at`。 [技能首行规则与当前价流程](../skills/earnings-review/SKILL.md#L16) · [缓存说明模板](../skills/earnings-review/SKILL.md#L74) · [过期回退](../gateway/yanzhi_gateway/server.py#L73) · [缓存年龄计算](../gateway/yanzhi_gateway/cache.py#L53) · [返回的溯源字段](../gateway/yanzhi_gateway/server.py#L136)

## P1　证据摘要遗漏证券身份和未完成核对的原因

技能展示两个摘要，但只解释 `data_digest` 的复跑用途。网关的 `evidence_hash` 覆盖校验状态、范围、分歧、降级和过期标志，却遗漏 `fields.identity_verified` 和 `cross_check.reason`。离线构造两个同源、同数据且均已降级的财报返回，将「身份已验证、次源超时」换成「身份未验证、无法核对」，得到相同的 `evidence_digest`。应将身份状态和稳定的未核对原因编码进证据摘要。技能应说明 `data_digest` 用于比较同一组工具调用的参数及数据结果，`evidence_digest` 用于审计本次核验范围和状态，且同一批数据在使用过期回退时可以得到不同的证据摘要。 [技能复现模板](../skills/earnings-review/SKILL.md#L79) · [证据哈希字段](../gateway/yanzhi_gateway/provenance.py#L71) · [两类摘要的计算](../gateway/yanzhi_gateway/provenance.py#L165)

## P1　并发运行可把另一只股票的摘要附到当前财报

技能在开头重置清单，但不保存重置返回的 `run_id`，末尾直接采用读取到的摘要。网关在进程内共用一个 `RunManifest`。离线复现的交错顺序是 A 完成三个工具调用、B 重置并完成三个调用、A 读取清单。A 会拿到 B 的代码、`run_id` 和两个摘要，此时清单仍显示 `complete=true`、`tool_calls=3`。应按运行隔离网关清单。技能在输出摘要前应校验起止 `run_id` 及清单中的工具调用和参数，校验失败时标记本次复现信息不可用。 [技能执行流程](../skills/earnings-review/SKILL.md#L21) · [网关全局清单](../gateway/yanzhi_gateway/server.py#L25) · [清单读写接口](../gateway/yanzhi_gateway/server.py#L260) · [完整标志及重置](../gateway/yanzhi_gateway/provenance.py#L195)
