# earnings-review 财报数据口径审查

## P1 ｜ 最新报告期缺少标准季末校验

技能以「最新期」作为全文报告期，但没有限定可识别的期末日期。东财适配器只校验日期在日历上有效，并按日期降序截取。若返回 `20251031` 和 `20250930`，前者可排在首位，即使它无法对应 A 股四个常规报告期。正文及同比会随之绑定到错误期间。应按报告期末字段规范化日期，只认可 `0331` 一季报、`0630` 半年报、`0930` 三季报和 `1231` 年报，再取最近的有效期。无法识别报告期时，写「报告期未提供」并停止期间派生计算。 [技能第 14 行](../skills/earnings-review/SKILL.md#L14) · [技能第 36 行](../skills/earnings-review/SKILL.md#L36) · [东财期末排序第 158 行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L158) · [日期校验第 210 行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L210)

## P1 ｜ 缺相邻季度时，「同年上一期」可落到更早累计值

单季公式未把「上一期」定义成固定期末键，流程还把请求 8 期写成计算前提。以本地演示营收为例，若 `20250630` 缺失，用 `20250930` 减去列表中的 `20250331` 会得出 752.27 亿元，这是第二、三季度合计。三季度正确值需要半年报累计，演示数据齐全时为 372.43 亿元。对每个指标按 `0630→0331`、`0930→0630`、`1231→0930` 查同年精确期末，`0331` 直接使用本期累计。任一必要期末或字段值缺失，该指标单季写「无法推导」。最新期缺字段时，在该期标明缺失。同比保留现有的上年同一 MMDD 规则，逐指标检查两个值，分母缺失或为零时标记「无法计算」。8 期只是请求的取数窗口，不能据此判断任一计算是否可做。 [技能第 12 行](../skills/earnings-review/SKILL.md#L12) · [技能第 25 行](../skills/earnings-review/SKILL.md#L25) · [技能第 49 行](../skills/earnings-review/SKILL.md#L49) · [演示营收第 47 行](../gateway/yanzhi_gateway/fixtures/600519.json#L47)

## P1 ｜ 同期重复与更正版本没有计算前的裁决规则

模板只在计算后的「需要核实」中提及更正公告。东财在有公告日期时按公告日期从新到旧取每期首条，返回值不带逐期公告日期或更正标识。Tushare 利润表只请求证券、期末和金额字段，按期末保留首条。模型因此可能直接使用源端按返回顺序保留的原值，或把调整后本期与未重述的比较基数相减。应按证券和报告期归并版本，优先用可确认的正式生效更正值及对应可比基数，同期有披露重述比较数时优先采用。已知重复或更正冲突且无法确认有效版本或可比性时，说明受影响期和字段，暂停相关同比、单季及比率。回包缺少版本证据时明确写「更正情况未核实」。 [技能第 70 行](../skills/earnings-review/SKILL.md#L70) · [东财去重与回包第 168 行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L168) · [Tushare 利润表第 210 行](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210)

## P1 ｜ 收入与归母净利润直接套用统一标签，缺少合并及累计口径门槛

模板直接列出「营业总收入」「归母净利润」并求比率。东财映射 `TOTALOPERATEREVE` 和 `PARENTNETPROFIT`，声明合并报表。Tushare 利润表请求 `revenue` 和 `n_income_attr_p`，未限制报表类型，输出则套用同一套指标定义和累计标签。仅凭这些标签无法确认 `revenue` 可作为营业总收入，或所选记录属于合并累计报表。交叉校验也未覆盖这两个字段。应在展示和计算前核对来源字段、合并范围、归母定义与累计口径。同比、单季减法和归母净利率都只使用相应口径可确认且可比的值。口径未确认时标明受影响字段并停止相关推导，保留有据可查的原始字段名称。摘要和表头明确写「累计」或「推导单季」，其中 `1231` 累计为全年。 [技能第 39 行](../skills/earnings-review/SKILL.md#L39) · [技能第 63 行](../skills/earnings-review/SKILL.md#L63) · [东财字段第 18 行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L18) · [东财口径第 201 行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L201) · [Tushare 利润表第 210 行](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [交叉校验范围第 61 行](../gateway/yanzhi_gateway/crosscheck.py#L61)

## P1 ｜ 营收和归母净利润模板缺少金额单位

工具承诺财报金额单位为元，模板的一句话、同比表和单季表均没有给这两项金额标单位。演示营收 `126632000000` 元应显示为 1266.32 亿元。原值若直接加「亿元」会放大一亿倍。应读取指标单位，金额计算统一以元进行，按元展示或除以 `100000000` 后按亿元展示，列头或数值旁注明单位。同比、单季减法和净利率使用未舍入金额，最后统一舍入。 [技能第 38 行](../skills/earnings-review/SKILL.md#L38) · [技能第 51 行](../skills/earnings-review/SKILL.md#L51) · [工具金额约定第 205 行](../gateway/yanzhi_gateway/server.py#L205) · [演示财报第 47 行](../gateway/yanzhi_gateway/fixtures/600519.json#L47)
