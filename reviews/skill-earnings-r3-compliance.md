# 财报解读合规复核 R3

**未通过 · 0 P0 / 4 P1。** 前两轮的四项 P1 均有部分修复，仍有实际影响。通过标准为 0 P0 / 0 P1。复核覆盖财报 skill、命令、网关及 README 指向的可分享 HTML。全程离线，现有网关测试 55 项通过。对话路径按现行指令静态核对，网关行为和 HTML 文案用本地样例验证。 [R1](skill-earnings-r1-compliance.md) · [R2](skill-earnings-r2-compliance.md)

## P1-01 · 部分修复 · 自然语言入口仍缺荐股和交易建议边界

开头和页尾均有投资建议声明，评级、目标价、持有建议和预测已有约束。`/earnings` 只提取代码并沿用 skill 模板。现行硬规则列出应退回历史事实的请求时，漏掉个股推荐，并删除了 R2 对买入、卖出、加仓、减仓的明文禁令。直接问「这份财报增收不增利，现在适合建仓吗」会命中财报解读，引用历史数据后给出建仓判断的路径仍缺明确约束。应恢复交易建议禁令，并把个股推荐及交易时机纳入只回答历史数据和可复算推导的规则。 [入口](../commands/earnings.md#L8) · [自然语言路由](../skills/earnings-review/SKILL.md#L3) · [硬规则](../skills/earnings-review/SKILL.md#L40) · [摘要前声明](../skills/earnings-review/SKILL.md#L60)

## P1-02 · 部分修复 · 复制转发仍可能丢失数据状态和许可提示

聊天输出的「数据说明」已要求逐源确认原始数据及衍生结果的再分发授权。模板仍未要求转发保留来源、数据时点以及适用的演示、降级和分歧标记。演示或降级放在开头，分歧集中在「数据说明」，所以单独复制累计同比或单季表时会丢失相应状态。README 的 HTML 使用说明称可直接外发，生成文件页尾缺逐源授权提示，收件人只收到文件时看不到 README 的授权边界。应让表格携带影响解读的标记，并在聊天输出和可分享 HTML 中提示转发时保留这些信息和逐源确认授权。 [表格和来源](../skills/earnings-review/SKILL.md#L72) · [数据说明](../skills/earnings-review/SKILL.md#L110) · [README 分享说明](../README.md#L97) · [README 许可边界](../README.md#L205) · [HTML 页尾](../gateway/yanzhi_gateway/report.py#L401)

## P1-03 · 部分修复 · 结论仍可脱离披露版本和冲突状态

表头已写「本次数据源返回的最新报告期」，待核表已增加受影响指标和核实材料。硬规则要求写「更正情况未核实」，但摘要位置仍缺这个状态。待核表仍以「全部」「相关同比与单季」等通用项占位。暂停派生的规则绑定的是用户告知存在更正或重述，缺少按冲突字段和报告期约束摘要、同比、单季和盈利质量的规则。 [版本规则](../skills/earnings-review/SKILL.md#L36) · [摘要](../skills/earnings-review/SKILL.md#L60) · [待核表](../skills/earnings-review/SKILL.md#L101)

命令和 skill 只取财报指标、行情、公司资料及清单。离线模拟同一期的两条东财供应商记录，网关按 `NOTICE_DATE` 取较新的一条，回包只保留期末日与指标值，无法据此确认公告版本。另一组样例中，两源同一期销售净利率为 18% 和 25%，网关已返回字段、期间和两源数值，摘要模板仍可直接用主源 18% 作确定判断。应在相应结论旁标明正式披露及更正核实状态，按期列出待核材料，并将依赖冲突值的结论标为暂定或留空。 [命令取数](../commands/earnings.md#L10) · [东财去重](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L174) · [回包结构](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L204) · [冲突结构](../gateway/yanzhi_gateway/crosscheck.py#L277)

## P1-04 · 部分修复 · 首次展示及可分享材料仍会夸大校验证据

聊天输出的「数据说明」已限定为供应商字段比对，并解释了证据摘要。待核表也指定应核查对应报告期的审计报告，缺材料时写「审计状态未核实」。证据摘要首次出现于结论前，范围解释则在表格之后。README 和 HTML 仍把摘要说成用于「审计这一次结论」或「审计本次结论」。 [聊天表头](../skills/earnings-review/SKILL.md#L58) · [审计状态和校验范围](../skills/earnings-review/SKILL.md#L101) · [README 摘要说明](../README.md#L125) · [HTML 证据说明](../gateway/yanzhi_gateway/report.py#L396)

网关只比对允许列表中的字段。离线样例中，五项可比字段一致，营收同比却一正一负，网关仍返回 `ok`，营收也未出现在 `checked` 或 `missing`。读者可将这个状态或证据摘要误读为营收已获两源确认、正式披露已核验或已有财务审计意见。应在校验状态和证据摘要首次出现时标明实际覆盖范围，统一使用「追溯本次取数与字段比对记录」，并在引用审计状态或意见时给出对应报告期的正式审计报告出处。 [可比字段](../gateway/yanzhi_gateway/crosscheck.py#L81) · [状态判定](../gateway/yanzhi_gateway/crosscheck.py#L299) · [摘要覆盖范围](../gateway/yanzhi_gateway/provenance.py#L3)
