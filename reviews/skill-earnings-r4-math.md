# 财报解读第四轮复核 · 数学口径

**未通过，0 P0 / 4 P1。** 逐条复核了第三轮四项 P1。当前 `/earnings` 取 8 期并沿用技能规则。离线运行网关测试，58 项通过。用实际 fixture、模拟数据源和临时 SQLite 复算并验证回包。聊天输出影响按技能规则和模板推演。 [第三轮报告](skill-earnings-r3-math.md) · [命令入口](../commands/earnings.md#L10) · [README](../README.md#L157)

### P1 1 · 三行结论跳过时丢失资产负债率变化（r3 P1 2）

风险行已要求同比百分点差，但它随三行结论受合并范围门槛控制。资产负债节仍只有本期。离线模拟经身份验证的 Tushare 回包，2025-09-30 期末为 13.2%，2024-09-30 期末为 14.5%。其合并范围未确认时，按当前模板只展示 13.2%，遗漏上年同期末及下降 1.3 个百分点。资产负债节应独立展示两期及同口径差值，缺期或口径未核实时写明原因。 [口径门槛](../skills/earnings-review/SKILL.md#L25) · [三行结论](../skills/earnings-review/SKILL.md#L79) · [资产负债节](../skills/earnings-review/SKILL.md#L116) · [Tushare 回包](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L248)

### P1 2 · fixture 仍可能停算核心同比与单季（r3 P1 3）

按 README 的 fixture 模式调用 `get_financials("600519", 8)`，新回包的 `as_of` 为 `20250930`，`reporting_scope` 为「合并报表（演示样本）」。技能和命令只列出「合并报表」作为通过值，按字段等值检查会停算，尽管样本可复算营收同比 +5.09%、Q3 单季营收 372.43 亿元。将 r3 形状的载荷放回同一个 `fixture@v2[fixture]:p8` 缓存键，实测仍命中，返回快照时间 `2026-11-20T15:00:00+08:00` 且缺合并范围，明确触发停算。应统一范围字段的取值契约，并让旧载荷刷新或迁移。 [离线模式](../README.md#L171) · [fixture 回包](../gateway/yanzhi_gateway/adapters/fixture.py#L87) · [技能前置检查](../skills/earnings-review/SKILL.md#L59) · [命令检查](../commands/earnings.md#L14) · [缓存读取](../gateway/yanzhi_gateway/server.py#L84)

### P1 3 · 旧东财缓存和 Tushare 仍可吞掉版本冲突（r3 P1 4）

- **东财升级路径。** 用 r3 的 900 / 870 亿元同期重复行复现，现版冷取和新缓存均返回 `version_conflicts=["20250930"]`，可触发停算。r3 与当前网关均用 `v2` 键。将当时已去重且没有冲突标记的载荷写入临时 SQLite 后，热命中与上游失败后的过期回退都原样返回。按现行规则仍可将 870 / 700 / 750 亿元算成 Q3 单季 170 亿元、累计同比 +16.00%。若重述披露的可比基数为 720 / 900 亿元，应分别为 150 亿元和 −3.33%。 [r3 缓存版本](skill-earnings-r3-math.log#L3061) · [东财标记与去重](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L177) · [现版缓存版本](../gateway/yanzhi_gateway/server.py#L28) · [热缓存与过期回退](../gateway/yanzhi_gateway/server.py#L84) · [停算规则](../skills/earnings-review/SKILL.md#L45)
- **Tushare 当前路径。** 模拟 `fina_indicator` 返回本期两条 EPS 1.20 / 0.80 元/股及同期 1.00 元/股。实测只保留首条，回包没有冲突标记。合并范围门槛针对营收、归母净利润及相关比率，累计同比表仍可报 EPS +20%，另一个版本对应 −20%。需要在去重前检测同期期值差异，并为缺版本证据的旧载荷规定停算或刷新行为。 [Tushare 去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [版本字段与范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L248) · [累计同比表](../skills/earnings-review/SKILL.md#L86)

### P1 4 · Tushare 接受带连字符日期后，固定期键找不到指标

模拟两个有效期末 `2025-09-30` 和 `2024-09-30`。网关返回标准 `as_of=20250930` 和 `periods=["20250930","20240930"]`，EPS 和资产负债率的键仍带连字符，同样日期的利润表营收映射为空。按规范期键查值会把确有两期输入的 EPS 同比误报为缺数。指标序列和利润表关联均应使用与 `periods` 相同的规范键。 [期末归一与指标键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [利润表关联](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [技能固定期键](../skills/earnings-review/SKILL.md#L17)
