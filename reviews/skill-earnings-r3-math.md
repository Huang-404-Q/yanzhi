# 财报解读第三轮复核 · 数学口径

**结果：0 P0 / 4 P1，未通过。** 通过条件为 0 P0 / 0 P1。逐项核对了前两轮记录和当前 skill、命令、网关、README。`/earnings` 请求 8 期并沿用同一技能，因此下列问题也影响命令入口。离线以十进制复算了 `600519` 的全部 8 期，通过本地 `get_financials` 验证了实际 fixture 和模拟东财回包。聊天输出依据规则与模板推演。网关既有测试离线运行 **55 项通过**。审查版本 SHA-256 前 12 位为 `SKILL.md` `d42bbe52dc13`、`commands/earnings.md` `1fc7e196a034`、`README.md` `cb1f9626b37e`。 [首轮](skill-earnings-r1-math.md) · [二轮](skill-earnings-r2-math.md) · [命令](../commands/earnings.md#L10-L18) · [README](../README.md#L17-L22)

## 逐条确认

| 前两轮核对项 | 三轮判定 | 证据 |
|---|---|---|
| 1. 加权 ROE 同比公式与单位 | FIXED | 两期百分数相减。2025Q3 从 25.0% 到 26.4%，同比 +1.4 个百分点。基期为 0% 时仍可得 +26.4 个百分点。 [硬规则与表格](../skills/earnings-review/SKILL.md#L26-L30) |
| 2. 负基数归母净利润与 EPS 的同比方向和单位 | PARTIAL | 归母净利润 `−600.00 → 642.12` 亿元写「由亏转盈」。EPS `−47.80 → 51.11` 元/股写「由负转正」及 `+98.91` 元/股，旧算例已修复。负 EPS 继续恶化或转平时仍缺合适的分支。 [负基数规则](../skills/earnings-review/SKILL.md#L26-L30) · [比较表](../skills/earnings-review/SKILL.md#L75-L81) |
| 3. 缺紧邻季末时误减较早累计值 | FIXED | Q1 直接取累计，Q2/Q3/Q4 查同年固定季末。2024Q4 营收和归母净利润为 539.09 / 262.28 亿元。移除 2024Q3 整期或只令其营收缺失，对应单季营收均停算。EPS 与 ROE 不做单季相减。 [单季规则](../skills/earnings-review/SKILL.md#L19-L26) · [单季模板](../skills/earnings-review/SKILL.md#L87-L93) |
| 4. 归母净利率零分母与缺操作数 | FIXED | 2025Q3 累计归母净利率为 50.7076%，同比 +0.9150 个百分点。任一比较期收入为零或操作数缺失时，该期比率及其同比变化停算。销售净利率仍按源站字段单列。 [停算规则](../skills/earnings-review/SKILL.md#L26) · [盈利质量表](../skills/earnings-review/SKILL.md#L97-L102) |
| 5. 盈利质量及负债结论缺比较基期 | STILL | 盈利质量表保留上年同期列，三行结论未要求标基期和变化，资产负债节仍只列本期。 [三行结论](../skills/earnings-review/SKILL.md#L68-L73) · [资产负债节](../skills/earnings-review/SKILL.md#L97-L106) |
| 6. 期末指标被笼统标为累计 | FIXED | 技能硬规则按字段分口径。2025Q3 的 13.2% 资产负债率和 216.95 元/股调整后每股净资产均应标期末。工具仍带顶层 `cumulative`，技能以字段定义及期末标签为准。 [硬规则](../skills/earnings-review/SKILL.md#L13-L16) · [资产负债节](../skills/earnings-review/SKILL.md#L104-L106) · [fixture 定义](../gateway/yanzhi_gateway/fixtures/600519.json#L143-L174) |

## 仍有实际影响的 P1

### P1 1 · 负 EPS 继续恶化或转平时缺少对应文案

将样本上年同期和本期 EPS 改为 `−47.80 → −51.11` 元/股。实际每股收益减少 `3.31` 元、每股亏损扩大，但硬规则要求写的三种状态均不适用。按相对百分比通则计算则会给出 `+6.92%`，方向与实际变化相反。若本期为 `0.00`，实际为转平，亦没有对应状态。统一规定相对百分比只用于正基数，负基数保留带符号原值和每股差额，按差额与符号给出亏损扩大、收窄、无变化、转平或转正。 [硬规则](../skills/earnings-review/SKILL.md#L26-L30) · [EPS 表格](../skills/earnings-review/SKILL.md#L78-L81) · [样本 EPS](../gateway/yanzhi_gateway/fixtures/600519.json#L79-L94)

### P1 2 · 盈利质量摘要和负债分析仍可漏报变化或误用比较期

2025-09-30 的累计销售净利率为 `50.7%`，较上年同期增加 `0.9` 个百分点，较 2025-06-30 的累计值减少 `0.2` 个百分点。模板只在增长行指定同比，摘要单写「上升」或「下降」时会留下相反的解读。同期末资产负债率为 `13.2%`，较上年同期末下降 `1.3` 个百分点，较 2025-06-30 期末下降 `1.4` 个百分点。风险行与资产负债节均可只填 `13.2%`，遗漏承诺的负债变化。结论应注明比较期和百分点差，缺比较期时说明缺项。 [技能描述和结论](../skills/earnings-review/SKILL.md#L68-L73) · [资产负债节](../skills/earnings-review/SKILL.md#L104-L106) · [样本](../gateway/yanzhi_gateway/fixtures/600519.json#L127-L158)

### P1 3 · 离线 fixture 通过取数但触发两项计算门槛

选用 README 所列的 `YANZHI_ADAPTER=fixture`，本地调用 `get_financials("600519", 8)`。返回 8 个报告期，`data.periods[0]` 为 `20250930`，但 `provenance.as_of` 来自样本快照时间 `2026-11-20T15:00:00+08:00`，`provenance.fields` 只有 `identity_verified: true`。按技能检查会标「报告期未提供」并停止期间派生。即使取对 `data.periods[0]`，仍会因缺 `reporting_scope` 停止营收、归母净利润相关计算及三行结论。结果是完整的离线样本也无法演示核心同比和单季计算。财报报告期应传最新财报期末，样本应明确声明其合并报表口径。 [README 离线模式](../README.md#L169-L175) · [样本时间和季末键](../gateway/yanzhi_gateway/fixtures/600519.json#L3) / [8 期报告期](../gateway/yanzhi_gateway/fixtures/600519.json#L33-L45) · [fixture 回包](../gateway/yanzhi_gateway/adapters/fixture.py#L70-L93) · [网关溯源](../gateway/yanzhi_gateway/server.py#L105-L114) · [技能门槛](../skills/earnings-review/SKILL.md#L17-L26)

### P1 4 · 网关丢弃可见的同期版本差异，派生计算仍可混用重述前后的数据

本地替换东财 SDK 回包，给 `600519.SH` 的 `20250930` 两条营业总收入，公告日期 `2025-10-25` 对应 `900` 亿元、`2025-11-25` 对应 `870` 亿元。另给 `20250630` 和 `20240930` 各一条，分别为 `700` 和 `750` 亿元。实际 `get_financials` 只保留 `870 / 700 / 750`，身份已核对、合并范围已标记，回包没有逐期公告日期或版本冲突字段。技能只要求在用户告知更正时停算，因此仍可报单季 `170` 亿元及累计同比 `+16.00%`。若更正公告的可比半年报累计为 `720` 亿元、可比上年同期为 `900` 亿元，则应为单季 `150` 亿元和累计同比 `−3.33%`，后者方向翻转。网关应传递已见的版本差异，比较基数未确认时停止受影响的推导。 [东财排序、去重与回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166-L217) · [技能更正规则](../skills/earnings-review/SKILL.md#L39)
