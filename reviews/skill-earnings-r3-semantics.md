# 财报解读第三轮语义复核

**未通过（0 P0 / 4 P1）。** 首轮 5 条 P1 中，2 条已修复、3 条部分修复。另确认 1 条双源可比性 P1。通过门槛为 0 P0 且 0 P1。

本轮对照前两轮记录、当前技能、命令、网关和 README。命令继承技能流程，README 和公司速览也将同比与单季分析归入财报解读。离线使用本地演示数据、适配器替身及网关回包核验，网关测试 55 项通过。技能分支依据文档判断。 [首轮](skill-earnings-r1-semantics.md) · [二轮](skill-earnings-r2-semantics.md) · [命令](../commands/earnings.md#L10-L18) · [README](../README.md#L19-L22) · [公司速览](../skills/stock-snapshot/SKILL.md#L3)

## 前两轮逐条核对

| 首轮 P1 | 二轮 | 三轮 | 核对结果 |
|---|---|---|---|
| 最新报告期缺少标准季末校验 | STILL | PARTIAL | 技能和命令已加季末校验与停算。网关仍先选任意有效日历日，技能也未从返回期中选最新标准季末。见 P1-1。 |
| 缺相邻季度时误减更早累计值 | FIXED | FIXED | Q1 取本期累计，Q2/Q3/Q4 严格匹配同年指定季末。缺期、缺操作数或同比分母为零就地停算。同比仍取上年同一 MMDD，8 期用于取数。 [技能规则](../skills/earnings-review/SKILL.md#L18-L26) · [取数流程](../skills/earnings-review/SKILL.md#L45-L51) |
| 同期重复与更正版本缺少裁决 | STILL | PARTIAL | 已要求版本证据缺失时提示，以及用户告知有更正时停算。源端重复冲突仍会在网关被折叠，有效版本和重述基数仍无裁决。见 P1-2。 |
| 营收与归母净利润缺少口径门槛 | PARTIAL | PARTIAL | 已加合并范围门槛，并区分累计、推导单季、期末。Tushare 的字段映射及报表类型仍可误导直接值展示。见 P1-3。 |
| 金额单位、换算和舍入顺序 | PARTIAL | FIXED | 当前工具约定金额为元，技能明确元转亿元、用未舍入原值计算，累计和单季表头均标亿元。样例 126,632,000,000 元换算为 1,266.32 亿元，三季度单季为 372.43 亿元。用 1,004,000 元和 996,000 元先算同比再舍入得到 +0.80%。 [工具约定](../gateway/yanzhi_gateway/server.py#L205-L206) · [金额模板](../skills/earnings-review/SKILL.md#L72-L88) · [样例原值](../gateway/yanzhi_gateway/fixtures/600519.json#L47-L60) |

## 仍有实际影响的 P1

### P1-1 报告期校验会丢掉可用季末，指标期键也可能失配

东财替身同时返回 2025-10-31 和 2025-09-30 时，网关保留两期并将 `as_of` 设为 `20251031`。技能随即要求写「报告期未提供」并停止全部期间推导，实际已有可用的 `20250930`。本地演示回包也能触发停算。它有八个标准季末，最新为 `20250930`，`provenance.as_of` 却是 `2026-11-20T15:00:00+08:00`，且缺少演示数据自身的合并范围标记。另用 `2025-09-30` 测试 Tushare，`data.periods` 归一成 `20250930`，EPS 原值仍以 `2025-09-30` 为键，利润表关联后的营收为空。同一报告期因此会被误判缺值。 [技能](../skills/earnings-review/SKILL.md#L17) · [东财排序与截取](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166-L181) · [东财日期校验](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L225-L232) · [演示适配器](../gateway/yanzhi_gateway/adapters/fixture.py#L70-L93) · [演示期末](../gateway/yanzhi_gateway/fixtures/600519.json#L33-L50) · [Tushare 指标期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168-L193) · [Tushare 利润表关联](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L214-L231)

应在截取窗口前统一各来源的报告期和指标值键，从四个标准季末中选最新一期。无有效期时再停算。演示回包应分别标注报告期与演示快照时间，并声明样例的合并范围。

### P1-2 同期重复与更正仍会被折叠，影响跨期计算

东财按 `NOTICE_DATE` 选同一期首条，但回包丢失逐期公告日期、重复记录和重述比较数。Tushare 指标表与利润表也按期去重，利润表请求缺少版本字段。替身同一期回传 1,100 亿元和 1,300 亿元时，仅保留首条 1,100 亿元。技能只有用户告知存在更正或重述时才要求暂停。离线东财反例中，三季报累计 1,300 亿元、更正披露对应的半年报比较数 1,000 亿元，网关实际保留的半年报原值为 900 亿元。按固定键会推导出 400 亿元，按可比基数应为 300 亿元。 [技能版本规则](../skills/earnings-review/SKILL.md#L37) · [东财去重](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L174-L195) · [东财回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L204-L216) · [Tushare 指标表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168-L175) · [Tushare 利润表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210-L231)

应保留逐期披露版本、重复或冲突标记和可取得的重述比较数。在计算前选择可确认生效的版本，并优先采用对应的重述比较数。已知重复或更正冲突且可比性无法确认时，暂停受影响的同比、单季和比率。

### P1-3 Tushare 利润表的原字段被标成已确认的累计口径

Tushare 将 `revenue` 按「营业总收入」返回，定义甚至写成「合并报表营业总收入（累计）」。同一回包的 `reporting_scope` 却是「合并范围未确认」，利润表请求也没有限定报表类型。`n_income_attr_p` 同样被赋予累计定义，而输入行属于何种报表未得到验证。技能的合并门槛已能阻止这一路金额派生，但工具回包和套用其标签的 HTML 财报表仍能把 `revenue` 以「营业总收入」展示，并将金额列为累计。营收和归母净利润也不在双源覆盖中。 [技能口径门槛](../skills/earnings-review/SKILL.md#L25) · [Tushare 字段映射](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210-L232) · [Tushare 范围声明](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L248-L263) · [统一定义](../gateway/yanzhi_gateway/crosscheck.py#L61-L83) · [HTML 表头与口径](../gateway/yanzhi_gateway/report.py#L539-L576)

应按源字段和报表类型逐项确认营业总收入、归母、合并及累计口径。未确认时保留原字段和口径状态。同比、单季与归母净利率要求各操作数均具备相应口径及可比性。

### P1-4 双源核验会把报表范围未确认的指标计入已比较项

README 承诺只比较口径完全一致的财报指标。网关给东财与 Tushare 的 EPS、毛利率、净利率和资产负债率赋予相同的定义串，比较时只传各源的 `data`，丢弃 `fields.reporting_scope`。离线用同一期、同值的两源替身复核，东财声明合并，Tushare 声明范围未确认，回包仍为 `partial`，4 个指标期组合进入 `checked`，只将加权 ROE 记为缺失，`skipped` 为空。技能按回包转述时，会给这 4 个指标附上未经口径核实的双源一致证据。 [README 核验承诺](../README.md#L19) · [东财定义赋值](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L183-L190) · [Tushare 定义赋值](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L176-L193) · [网关传参](../gateway/yanzhi_gateway/adapters/multi.py#L169-L179) · [比较门槛](../gateway/yanzhi_gateway/crosscheck.py#L218-L264) · [技能证据规则](../skills/earnings-review/SKILL.md#L36)

比较前应核对两个来源在同一报告期的指标定义和报表范围。无法确认可比的指标期组合应进入 `skipped` 并说明原因。
