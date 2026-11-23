# 财报解读第五轮复核 · 数学口径

**未通过（0 P0 / 3 P1）。** 通过条件为 0 P0 且 0 P1。逐项复核 r4 的 4 项 P1，并核对当前技能、命令、网关、测试与 README。网关 59 项测试离线通过。定向复测使用本地 fixture、模拟东财与 Tushare 回包及临时 SQLite。聊天呈现依据技能规则和模板推演。 [r4 数学口径](skill-earnings-r4-math.md) · [命令入口](../commands/earnings.md#L10) · [README](../README.md#L79)

### P1 · 跳过三行结论时遗漏资产负债率的同期比较（r4 P1 1）

模拟身份已验证、合并范围未确认的 Tushare 回包，带有 2025-09-30 期末 13.2% 和 2024-09-30 期末 14.5%。合并范围门槛会跳过三行结论，独立的资产负债节模板只列本期，因此遗漏上年同期末原值及差值的可比性说明。该节应独立展示两期值，可比时给出下降 1.3 个百分点，口径未确认或缺期时就地说明。 [三行结论门槛](../skills/earnings-review/SKILL.md#L80) · [资产负债节](../skills/earnings-review/SKILL.md#L117)

### P1 · Tushare 利润表仍静默丢弃同期版本（r4 P1 3）

模拟 `income` 在 2025-09-30 返回两条记录，营收分别为 900 和 870 亿元，归母净利润分别为 300 和 270 亿元。网关按期保留首行，调换行序即可改变两个披露原值，且 `data.version_conflicts` 与 `provenance.fields.version_conflicts` 始终为空。合并范围门槛会停止相关派生，但财报仍可把任意一版原值作为该期唯一数值展示。应在 `income` 去重前检测金额差异，并将受影响期并入版本冲突回包。 [利润表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222) · [冲突输出](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L263) · [技能版本规则](../skills/earnings-review/SKILL.md#L46)

### P1 · Tushare 指标仍使用带连字符的期键（r4 P1 4）

模拟期末 `2025-09-30` 和 `2024-09-30`。回包的 `as_of`、`periods` 及利润表索引已归一为 `YYYYMMDD`，EPS、销售毛利率、销售净利率、资产负债率及口径未确认的 ROE 仍以原始 `end_date` 作键。按规范期键读取时，两期 EPS 1.20 和 1.00 元/股均查不到，可复算的 +20% 同比会按缺数处理。指标序列应统一使用同一个规范期键，已缓存的混合键回包也需刷新或归一。 [规范期列表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [指标键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L195) · [利润表期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L228)
