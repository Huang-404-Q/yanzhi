# 财报解读二轮复核 · 数学口径

**P0 0 项，P1 3 项。首轮 6 项中，FIXED 3、PARTIAL 2、STILL 1。** 本地对照现行文档，并用 `600519` fixture 复算。负基数、零分母和缺字段场景采用内存反例。`/earnings` 执行同一技能，README 与速览描述都将同比和单季分析归入财报解读。 [首轮报告](skill-earnings-r1-math.md) · [命令](../commands/earnings.md#L10-L18) · [README](../README.md#L22) · [速览描述](../skills/stock-snapshot/SKILL.md#L3)

| 首轮 P1 | 状态 | 二轮判定 |
|---|---|---|
| 1. 加权 ROE 同比公式与单位冲突 | FIXED | 明确用本期减上年同期，输出百分点。样本为 +1.4 个百分点，上年同期为 0% 时仍可得 +26.4 个百分点。 [硬规则](../skills/earnings-review/SKILL.md#L19-L21) |
| 2. 负基数下归母净利润和 EPS 同比方向反转 | PARTIAL | 硬规则禁止用负基数的相对百分比判断方向，归母净利润行已有负基数分支。EPS 行仍要求填写百分比。 [规则](../skills/earnings-review/SKILL.md#L19-L21) · [模板](../skills/earnings-review/SKILL.md#L60-L63) |
| 3. 缺紧邻季度时年报可误减半年报 | FIXED | Q2、Q3、Q4 锁定同年 0331、0630、0930。缺 0930 或其对应累计字段时，相应 Q4 指标无法推导。完整样本的 Q4 营收和归母净利润为 539.09 和 262.28 亿元。 [规则](../skills/earnings-review/SKILL.md#L13-L19) · [模板](../skills/earnings-review/SKILL.md#L65-L72) |
| 4. 归母净利率缺少零营收处理 | FIXED | 累计表给出归母净利率公式。任一期营收为零或任一操作数缺失时，该期归母净利率无法计算。样本本期为 50.7076%。 [硬规则](../skills/earnings-review/SKILL.md#L19) · [盈利质量表](../skills/earnings-review/SKILL.md#L74-L79) |
| 5. 摘要比较基期不明 | PARTIAL | 盈利质量表明确使用上年同期，结论仍可省略变化或基期，资产负债表述仍只有本期值。 [描述](../skills/earnings-review/SKILL.md#L3) · [结论](../skills/earnings-review/SKILL.md#L51-L54) · [模板](../skills/earnings-review/SKILL.md#L74-L83) |
| 6. 累计硬规则与期末指标冲突 | STILL | 最高优先级的规则仍笼统规定工具返回累计值，资产负债模板仍按期末列示。 [硬规则](../skills/earnings-review/SKILL.md#L8-L11) · [期末模板](../skills/earnings-review/SKILL.md#L81-L83) |

## 仍有实际影响的 P1

### 2. EPS 负基数时，表格仍可给出反向百分比或错单位

将样本上年同期基本 EPS 从 `47.80` 改成 `−47.80` 元/股，保留本期 `51.11` 元/股。实际增加 `98.91` 元/股，按表格的 `%` 和负数分母计算会得到 `−206.92%`。硬规则的替代写法使用「亿元」，也无法直接用于 EPS。该行需明确在负基数时列两期带符号的 EPS 和每股增减额，单位为元/股。 [规则](../skills/earnings-review/SKILL.md#L20-L21) · [同比表](../skills/earnings-review/SKILL.md#L60-L63) · [样本](../gateway/yanzhi_gateway/fixtures/600519.json#L79-L94)

### 5. 盈利质量和负债结论仍缺比较基期

2025-09-30 累计销售净利率为 `50.7%`，同比上升 `0.9` 个百分点，较 2025-06-30 的累计值下降 `0.2` 个百分点。同期末资产负债率为 `13.2%`，同比下降 `1.3` 个百分点，较 2025-06-30 期末下降 `1.4` 个百分点。结论模板只在增长一行指定同比，盈利质量和风险可以只写本期数，也可以用未标基期的「上升」或「下降」。财报解读承诺覆盖利润率和负债变化，这会漏报变化，或让读者将方向和幅度归到错误的比较期。 [技能描述](../skills/earnings-review/SKILL.md#L3) · [结论](../skills/earnings-review/SKILL.md#L51-L54) · [样本](../gateway/yanzhi_gateway/fixtures/600519.json#L127-L158)

### 6. 期末指标仍可能被标为累计

样本顶层 `period_type` 为 `cumulative`。同一回包中，`13.2%` 资产负债率是 2025-09-30 期末总负债除以期末总资产，`216.95` 元/股是同期末的调整后每股净资产。按硬规则给整个回包标注「年初至报告期末累计」，这两个时点比值就会得到错误的期间标签。应按字段定义确定期间口径，并保留每股净资产的调整后标记。 [硬规则](../skills/earnings-review/SKILL.md#L8-L11) · [期末模板](../skills/earnings-review/SKILL.md#L81-L83) · [样本](../gateway/yanzhi_gateway/fixtures/600519.json#L143-L174)
