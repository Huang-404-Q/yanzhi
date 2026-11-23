# 财报解读第二轮语义复核

首轮 5 条 P1 中，1 条 FIXED、2 条 PARTIAL、2 条 STILL。本轮确认 4 条仍有实际影响的 P1，未发现 P0。依据当前文档、适配器代码和离线样例复核。`/earnings` 继承技能规则，README 与 stock-snapshot 的财报解读分流一致。 [首轮报告](skill-earnings-r1-semantics.md) · [命令](../commands/earnings.md#L10) · [README](../README.md#L22) · [stock-snapshot](../skills/stock-snapshot/SKILL.md#L3)

| 首轮 P1 | 结论 | 二轮依据 |
|---|---|---|
| 最新报告期缺少标准季末校验 | STILL | 四个期末只用于单季公式，报告期仍填 `<最新期>`，缺少日期筛选和无有效期时的处理。 [技能](../skills/earnings-review/SKILL.md#L13) · [报告期模板](../skills/earnings-review/SKILL.md#L47) |
| 缺相邻季度时误减更早累计值 | FIXED | 按同年精确期末取值，Q1 直接用本期累计，缺指定前期停算。缺操作数或同比基数为零也有停算规则。8 期用作取数参数。 [技能](../skills/earnings-review/SKILL.md#L12) · [取数](../skills/earnings-review/SKILL.md#L35) |
| 同期重复与更正版本缺少裁决 | STILL | 更正和重述仍只出现在「需要核实」，计算前缺少有效版本、可比基数和冲突停算规则。 [技能](../skills/earnings-review/SKILL.md#L85) |
| 收入与归母净利润缺少口径门槛 | PARTIAL | 摘要和表头已区分累计与推导单季，展示及计算仍直接使用统一指标名，缺少对来源字段、合并范围和累计口径的验证。 [摘要及表头](../skills/earnings-review/SKILL.md#L51) · [归母净利率](../skills/earnings-review/SKILL.md#L74) |
| 营收和归母净利润缺少金额单位 | PARTIAL | 金额表和纯文本示例已经标注亿元，缺少按字段单位换算及保留原始精度到计算完成的规则。 [金额表](../skills/earnings-review/SKILL.md#L56) · [纯文本示例](../skills/earnings-review/SKILL.md#L102) |

## 仍有实际影响的 P1

### P1 · 非标准期末仍可成为全文报告期

离线替身回包同时包含 `20251031` 和 `20250930` 时，东财适配器将 `20251031` 排在首位。若按模板直接取首期，摘要会绑定到无法识别的常规报告期。同日同比规则也无法阻止两条非标准期末被配对。应规范化报告期末，只从 `0331`、`0630`、`0930`、`1231` 中选最新有效期。无有效期时写「报告期未提供」，停止依赖期间的计算。 [技能](../skills/earnings-review/SKILL.md#L12) · [东财排序](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L158) · [日期校验](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L210)

### P1 · 同期版本和重述基数仍可混算

离线替身验证东财按公告日期取每期首条，回包未保留逐期公告日期或版本。Tushare 利润表按期末保留返回的第一条，未取版本字段。技能可用更正后的累计值减去未重述的前期值，将更正差额算成本季变化。计算前应按证券和期末确认有效更正版本，优先使用同次披露的可比重述值。已知冲突且版本或基数无法确认时，停算受影响的同比、单季和比率。回包缺少版本证据时写「更正情况未核实」。 [技能](../skills/earnings-review/SKILL.md#L85) · [东财去重与回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L168) · [Tushare 利润表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210)

### P1 · 来源字段和报表范围仍不足以支持统一标签与计算

东财使用 `TOTALOPERATEREVE` 和 `PARENTNETPROFIT` 并声明合并口径。Tushare 使用 `revenue` 和 `n_income_attr_p`，请求没有限定报表类型，回包却套用相同指标定义和累计标签。这两个金额不在 README 列出的双源校验范围内。Tushare 数据因此可能以「营业总收入」展示，并参与同比、单季或归母净利率计算，尽管回包无法证实字段等价或报表为合并累计。应逐字段核实原字段、合并范围、累计口径和期间可比性。无法确认时保留原字段名和口径状态，停算相关派生值。 [技能](../skills/earnings-review/SKILL.md#L51) · [东财映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L18) · [东财合并口径](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L195) · [Tushare 映射及回包](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [双源覆盖范围](../README.md#L19)

### P1 · 金额换算及舍入顺序仍可能改写增长结论

工具回包金额为元。演示营收 `126632000000` 元换算后为 `1266.32` 亿元，表头本身不会执行换算。若先沿用示例的两位小数再代入同比，`1004000` 元和 `996000` 元都会显示为 `0.01` 亿元，实际约 `+0.80%` 的增长会算成 `0%`。应按字段单位统一使用原始元值计算同比、单季和归母净利率，展示时再除以 `100000000` 转为亿元并舍入。 [工具单位](../gateway/yanzhi_gateway/server.py#L205) · [演示值](../gateway/yanzhi_gateway/fixtures/600519.json#L47) · [技能金额表](../skills/earnings-review/SKILL.md#L56) · [两位小数示例](../skills/earnings-review/SKILL.md#L102)
