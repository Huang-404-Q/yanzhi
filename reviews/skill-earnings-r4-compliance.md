# 财报解读合规复核 R4

**未通过 · 0 P0 / 3 P1。** 通过标准为 0 P0 且 0 P1。逐条复核 R3 的四项 P1。聊天输出按技能与命令静态核对，网关和 HTML 用离线样例验证。现有网关测试 58 项通过。 [R3 合规审查](skill-earnings-r3-compliance.md)

## P1-02 · 单独转发仍会丢失数据状态与许可提示

技能要求转发时保留出处、数据时点及适用的状态和许可提示，但单季模板只提示保留「由累计值推导」一行，累计同比模板的转发行只有工具名、期间和字段，盈利质量表没有随表提示。HTML 页脚已有逐源授权提醒。离线渲染带过期缓存和双源分歧的财报后，单独截取财报表及表题，仍可看到主源值，却缺失供应商、过期和分歧标记及许可提示。应在可单独复制的表格和摘要内保留这些信息。 [技能转发规则](../skills/earnings-review/SKILL.md#L53) · [聊天表格](../skills/earnings-review/SKILL.md#L86) · [HTML 财报表题](../gateway/yanzhi_gateway/report.py#L572) · [HTML 页脚](../gateway/yanzhi_gateway/report.py#L401)

## P1-03 · 可转发 HTML 静默展示未裁决的版本

聊天技能已在结论前标注更正未核实，并要求有版本冲突时暂停受影响的派生、对跨源数值分歧就地标注。HTML 财报渲染仍未读取 `version_conflicts`。离线模拟东财 2025 年三季报同一期两条记录，营收分别为 900 亿和 870 亿元。网关识别该期冲突，HTML 仍以普通数值列出 870 亿元，整页没有版本冲突或更正未核实提示。Tushare 的财务指标和利润表也各自按期去重。模拟同一期两条利润表记录时，回包只保留第一条，技能无法感知冲突。应保留受影响期间、字段和可用的版本线索，并在 HTML 对应期列和受影响数值处标出核实状态。 [聊天硬规则](../skills/earnings-review/SKILL.md#L42) · [主源版本识别](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L177) · [Tushare 指标去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [Tushare 利润表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [HTML 财报渲染](../gateway/yanzhi_gateway/report.py#L530) · [现有版本冲突测试](../gateway/tests/test_round1_fixes.py#L328)

## P1-04 · HTML 首屏及 README 仍会夸大财报双源证据

在离线样例中，两源五项可比指标相同，营收却分别为 870 亿和 580 亿元。`compare_financials` 返回 `ok`，营收未进入 `checked` 或 `missing`。HTML 首屏显示「财报校验 · 两源一致」和「5 项在容差内一致」，具体字段及期间留在折叠明细，营收未参与比对也未就地说明。证据摘要同屏首次出现，范围与审计边界到页尾才说明。首次展示时应把校验限定到实际比对的供应商字段与期间，明确主要未覆盖项，并就地说明证据摘要的范围。 [可比字段](../gateway/yanzhi_gateway/crosscheck.py#L81) · [状态判定](../gateway/yanzhi_gateway/crosscheck.py#L299) · [HTML 首屏](../gateway/yanzhi_gateway/report.py#L367) · [折叠明细](../gateway/yanzhi_gateway/report.py#L637)

README 仍将配置 Tushare token 描述为形成可验证财报双源的途径。离线替换两个供应商的上游回包，东财和 Tushare 都成功取数，但 Tushare 固定返回「合并范围未确认」，多源网关因此返回 `unavailable`。现有多源通过测试让两个替身都声明「合并报表」，未覆盖 README 所述配置。文档应据实际适配器能力说明该限制。 [README 双源说明](../README.md#L19) · [Tushare 范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L260) · [多源准入条件](../gateway/yanzhi_gateway/adapters/multi.py#L176) · [多源替身测试](../gateway/tests/test_sources.py#L231)
