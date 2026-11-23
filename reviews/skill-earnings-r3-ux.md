# 财报解读第三轮确认（UX）

**未通过。0 P0 / 7 P1。** UX 轮须同时满足 0 P0 和 0 P1。

逐条复核 [首轮 UX 评审](skill-earnings-r1-ux.md) 和 [第二轮 UX 确认](skill-earnings-r2-ux.md)。README 的 `/yanzhi:earnings` 入口沿用同一 skill。审查全程离线，以 fixture 和模拟上游调用实际网关，聊天输出按当前指令和模板评估，未在宿主中生成聊天回答。 [README 入口](../README.md#L79-L89) · [命令流程](../commands/earnings.md#L8-L18)

## 前两轮逐条确认

| 首轮 P1 | 二轮状态 | 三轮状态与依据 |
|---|---|---|
| 第一屏缺少具体风险结论 | PARTIAL | **PARTIAL**。有三行结论，见 P1-1。 |
| 累计同比和单季金额容易混读 | FIXED | **FIXED**。增长摘要写明累计同比，两表分别标明累计截止期、单季和推导输入。 [模板](../skills/earnings-review/SKILL.md#L65-L88) |
| 金额、比率水平和变动缺少统一单位 | FIXED | **FIXED**。金额用亿元，每股项用元/股，比率水平和相对同比用 `%`，比率差用百分点。 [规则与模板](../skills/earnings-review/SKILL.md#L72-L99) |
| 上年同期为负时同比符号误导 | PARTIAL | **PARTIAL**。EPS 已有绝对变化示例规则，见 P1-2。 |
| 四列表格缺少窄屏和纯文本降级格式 | PARTIAL | **PARTIAL**。已有降级段，见 P1-3。 |
| 缺失原因离受影响结论太远，整段缺失时堆叠占位 | PARTIAL | **PARTIAL**。流程已要求就地解释，见 P1-4。 |

## 仍有实际影响的 P1

### P1-1 首屏可漏掉资产负债率的显著变化

模拟资产负债率从上年同期末 `42%` 升至本期末 `68%`，风险行和资产负债段都可只填 `68%`。读者看不到上升 `26 个百分点`，也无法从首屏判断这一变化是否比其他数据限制更重要。报告期行仍带 `run_id`，下一行仍展示两个摘要，复现区再次展示三者。应把基期、幅度及本次关键风险或数据限制放在风险行，将运行标识和摘要集中到复现区。 [首屏模板](../skills/earnings-review/SKILL.md#L58-L70) · [资产负债](../skills/earnings-review/SKILL.md#L97-L99) · [复现信息](../skills/earnings-review/SKILL.md#L117-L120)

### P1-2 EPS 负基数仍有相互冲突的硬规则

第 8 条和 EPS 表格要求负基数写绝对变化，第 9 条仍无条件要求收入、归母净利润和 EPS 用相对百分比。基本 EPS 从 `−0.20` 变为 `+0.10 元/股` 时，套相对公式会显示 `−150%`，与实际由负转正、增加 `0.30 元/股` 的方向相反。相对百分比规则和增长摘要应明确沿用负基数例外。 [硬规则](../skills/earnings-review/SKILL.md#L26-L30) · [增长摘要与同比表](../skills/earnings-review/SKILL.md#L65-L78)

### P1-3 窄屏降级仍折行并丢失对照值

纯文本示例给两个不同指标各一行。按汉字和全角符号各占两列计算，累计示例代入 `2025-09-30` 占 58 列，单季示例代入 `Q3` 后仍占 66 列，两者都超出 40 列。累计行缺上年同期金额，单季行仅有公式占位。窄屏或渲染能力未知时，应对每个指标用两条短行呈现结果与变化、对照值或实际推导输入。 [两张表](../skills/earnings-review/SKILL.md#L72-L88) · [窄屏示例](../skills/earnings-review/SKILL.md#L125-L127)

### P1-4 零分母与缺数据仍可同文呈现，整段共因会重复

上年同期为 `0`、缺上年同期、缺某项操作数时，硬规则分别允许「无法计算」或「无法计算同比」，摘要与表格没给出原因格式。三季报缺同年半年报时，营收和归母净利润两行可重复同一句原因。应在受影响结果旁区分「上年同期为 0」「缺上年同一报告期」和「缺某期某字段」。整段共因只写一次，保留可用结果。 [同期间、单季与零分母规则](../skills/earnings-review/SKILL.md#L17-L26) · [输出要求和模板](../skills/earnings-review/SKILL.md#L51-L88)

### P1-5 报告期错位会挡住可用财报，离线演示也无法展示核心分析

实际调用 `get_financials('600519', 8)`，fixture 最新财报期为 `20250930`，也提供上年同期和前一累计期，`provenance.as_of` 却是 `2026-11-20T15:00:00+08:00`，`fields` 只有 `identity_verified=true`。按硬规则会写「报告期未提供」并停止推导，同时无法通过合并范围门槛。用模拟东财回包提供 `20251130` 和 `20250930` 两行时，适配器也会把前者当成最新期，令有效三季报被挡在结论之外。网关应区分采集时点和财报截止日，保留可用标准季末，给演示财报明确的模拟合并范围。输出应说明跳过的异常期。 [README 离线入口](../README.md#L154-L175) · [fixture 回包](../gateway/yanzhi_gateway/adapters/fixture.py#L70-L93) · [东财报告期筛选](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166-L181) · [报告期和合并门槛](../skills/earnings-review/SKILL.md#L17-L26)

### P1-6 财报取数失败缺少明确的答复路径

用 fixture 请求合法代码 `000001`，三个工具均返回 `SOURCE_ERROR`，只有错误、代码和提示字段，没有 `data` 或 `provenance`。同一次清单仍返回 `consistent=true`、`complete=false`、`failures=3`，并生成摘要。skill 只为三行结论规定前置条件不满足时的替代文字，后续仍是报告期、财报表和复现摘要模板。用户可能看到多段空表及看似正常的复现信息。财报失败时应直接说明未取得财报及原因，省去解读表，并标明清单仅记录失败调用。 [工具错误回包](../gateway/yanzhi_gateway/server.py#L157-L165) · [清单字段](../gateway/yanzhi_gateway/provenance.py#L199-L210) · [输出流程](../skills/earnings-review/SKILL.md#L43-L88) · [复现模板](../skills/earnings-review/SKILL.md#L117-L120)

### P1-7 命令支持的交易所前缀可误触发「运行可能交错」

同一次成功的 fixture 运行，固定 `run_id`，用 `600519` 或 `600519.SH` 查清单时 `consistent=true`，按命令允许的 `SH600519` 查则为 `false`。即使读取时改用后缀格式，如果取数用了前缀且行情报错，错误条目仍保留 `SH600519`，也会误报 `problems=['symbol']`。用户会失去原本可用的复现信息，或把单项源故障误认为并发问题。应对请求和成功、失败条目统一规范化证券标识，再检查归属。 [命令支持格式](../commands/earnings.md#L8-L16) · [成功和失败条目](../gateway/yanzhi_gateway/server.py#L152-L165) · [清单比较](../gateway/yanzhi_gateway/server.py#L260-L278) · [用户提示](../skills/earnings-review/SKILL.md#L39)
