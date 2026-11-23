# 财报解读第三轮确认 · Prompt

**未通过。0 P0 / 8 P1。** 本报告复核 prompt 维度。通过门槛为整轮 0 P0 / 0 P1。

全程离线。逐条对照首轮、二轮、当前财报技能、快捷命令、网关和 README。用 Markdown 解析器、证券解析器、fixture 网关及本地 Tushare 模拟回包验证结构和数据行为，另有 5 项现有网关测试通过。宿主模型行为按静态审查判断。 [首轮](skill-earnings-r1-prompt.md) · [二轮](skill-earnings-r2-prompt.md) · [财报技能](../skills/earnings-review/SKILL.md) · [快捷命令](../commands/earnings.md) · [网关](../gateway/yanzhi_gateway/server.py) · [README](../README.md)

## 前两轮逐条复核

| 首轮问题 | 第三轮判定 | 当前证据及剩余影响 |
| --- | --- | --- |
| 1. 不可信文本可冒充报告内容或指令 | 部分修复 | 工具文本已有单行化、转义和畸形值替换规则。二轮第 1 项仍可复现，原始参数能进入 Markdown 正文结构。见 P1-01。 |
| 2. 缺精确前期或分母为零仍填派生值 | 部分修复 | 固定季末映射、缺期和零分母兜底已写明，新增合并范围门槛。二轮第 2 项仍成立，计算与展示缺少精确指标绑定。见 P1-02。 |
| 3. ROE 同比同时收到百分比和百分点指令 | ROE 已修复，负基数规则部分修复 | ROE 独立做百分点差，适用于负值和零基值。二轮第 3 项中利润金额话术套给 EPS 或 ROE 的问题已修复，归母净利润和 EPS 的分支优先级及话术仍有缺口。见 P1-03。 |
| 4. 模板无法逐项追溯数字与公式操作数 | 部分修复 | 流程已要求记录期间、字段、公式和操作数。二轮第 4 项仍成立，表格、摘要和窄屏模板缺能定位原值的证据引用。见 P1-04。 |
| 5. 命令要求回填证据摘要，却遗漏读取步骤 | 读取步骤已修复，回填仍有缺口 | 命令和技能均在取数后读取清单并校验 `run_id` 与证券。二轮确认具备的「未获取」分支在当前文本中无明确约定，清单还存在误判。见 P1-05。 |
| 6. 缺少完整交易所标识解析与取数校验 | 部分修复 | 网关保留显式市场并拒绝错配，技能要求核验财报身份，且禁止借用行情或资料的身份。二轮第 5 项中的复合标识边界和裸码回包比较问题仍在。见 P1-06。 |

## 仍有实际影响的 P1

### P1-01 原始命令参数能成为提示词正文

命令第 6 行在一对反引号内直接插入 `$ARGUMENTS`，参数解析规则在下一段。离线执行字面替换后，含反引号、空行和测试标题的参数被 Markdown 解析器识别为独立二级标题。用户额外文本因此可以冒充命令步骤。由宿主提供独立的结构化参数或可靠编码，并让后续步骤仅接收解析后的证券标识。 [快捷命令](../commands/earnings.md#L6) · [工具文本规则](../skills/earnings-review/SKILL.md#L38)

### P1-02 固定指标行仍能接收替代口径并派生数字

前置检查约束身份、期间和报表范围，固定行和计算步骤缺少 `data.indicators` 的精确键、定义、单位和有限数值门槛。离线模拟中，已验证身份的 Tushare 回包包含两期 `roe_unverified`，缺少 `roe_weighted`。表格仍会要求填「加权净资产收益率」，而合并范围门槛只停止营收和归母净利润相关派生。身份待核实的新浪参考数据也应保留 `eps_diluted`、`roe_simple` 的实际标签。每个目标行按指标 ID 和期间取值，口径或单位不符时就地标缺，替代指标按原定义单列。 [前置检查与计算](../skills/earnings-review/SKILL.md#L47) · [固定同比表](../skills/earnings-review/SKILL.md#L72) · [Tushare ROE](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L197) · [新浪指标](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L37)

### P1-03 负基数下仍可产生相反的 EPS 结论

硬规则先禁止以相对百分比描述负基数方向，随后又无显式例外地要求归母净利润、EPS 和收入使用相对变化。EPS 专用分支漏写「亏损扩大」和持平。EPS 从 −0.20 变为 −0.40 元/股时，机械套公式会报 `+100%`，而所列话术可能误写「亏损收窄」。三行结论仍直接索要营收、归母净利润累计同比，未重申例外。给各指标写明基数分支及适用公式，在摘要和表格中复用同一结果。 [负基数规则](../skills/earnings-review/SKILL.md#L27) · [三行结论与同比表](../skills/earnings-review/SKILL.md#L65)

### P1-04 模板仍缺逐项证据，部分回包也无法定位源列

模板只在同比表后泛指 `get_financials · 对应报告期 · 字段名`，三行结论对销售净利率和 ROE 写「来源同上」，窄屏示例省掉同比基期及其证据。Tushare 回包将 `income.n_income_attr_p` 和 `fina_indicator.netprofit_margin` 装进同一 `fina_indicator(+income)` 端点。东财也把展示标签「营业总收入」写进 `source_column`，实际读取 `TOTALOPERATEREVE`。每个直接值引用工具、来源及端点、证券、期别、指标 ID 和真实源列；每个派生值引用各操作数及单位并给公式。表格、摘要与窄屏可共享引用编号，网关应提供实际的逐指标端点和列名。 [摘要及表格](../skills/earnings-review/SKILL.md#L65) · [窄屏模板](../skills/earnings-review/SKILL.md#L125) · [东财映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L17) · [东财回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L183) · [Tushare 合并端点](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210)

### P1-05 清单归属和可用性仍可能误判

fixture 下，三次工具调用都接受 `SH600519`，同一 `run_id` 的清单用 `SH600519` 查询返回 `consistent=false`，改用 `600519.SH` 才为 `true`。清单把入参按点拆分，未走证券解析器。反向也能复现，刚重置的空清单、加入第四次同证券调用的清单均返回 `consistent=true`，后一种的摘要已经改变。当前提示词只针对 `consistent=false` 写专门兜底，清单获取失败、为空或调用集合不匹配时会失去明确的回填规则。统一规范化清单入参，核对预期调用与返回条目，明确记录失败项或「未获取」，保留其余有证据支持的内容。 [快捷命令](../commands/earnings.md#L12) · [技能流程](../skills/earnings-review/SKILL.md#L45) · [清单实现](../gateway/yanzhi_gateway/server.py#L260) · [并发限制](../README.md#L202)

### P1-06 复合标识可能被截成裸码，合法回包也可能被误拦

命令列出支持的写法，却没有要求整体识别含市场标记的候选，也未禁止对无效复合标识回退为内部六码。离线解析确认 `SH.000001`、`000001.SS` 和显式错配 `600519.SZ` 都会被网关拒绝，截取前两者的 `000001` 则会查询 `000001.SZ`。另一方面，fixture 三项成功回包的 `data.symbol` 都是裸码 `600519`，逐字对比 `600519.SH` 会误拦。把完整标识统一交给网关规范化，无法整体解析时停止取数并澄清。逐份比较 `data.symbol` 的代码和可用市场证据，并使用财报 `provenance.fields.identity_verified`。`provenance.symbol` 由请求派生，不能单独证明回包身份。 [快捷命令](../commands/earnings.md#L8) · [技能身份规则](../skills/earnings-review/SKILL.md#L31) · [网关解析](../gateway/yanzhi_gateway/utils.py#L33) · [来源标识构造](../gateway/yanzhi_gateway/server.py#L136) · [覆盖范围承诺](../README.md#L199)

### P1-07 财报期与快照时间混用，离线财报无法演示核心流程

实际 fixture 回包的 `data.periods[0]` 是 `20250930`，`provenance.as_of` 却是快照时间 `2026-11-20T15:00:00+08:00`，同时缺少 `reporting_scope`。现行规则把 `as_of` 当季末键，走到「报告期未提供」并停止期间派生，即使通过 `data.periods` 找到期末，合并范围门槛仍会拦住营收、归母净利润推导和三行结论。应区分报告期与快照时间，校验用于计算的实际期键，并给演示数据明确的模拟报表范围。 [报告期及范围门槛](../skills/earnings-review/SKILL.md#L17) · [摘要前置条件](../skills/earnings-review/SKILL.md#L70) · [Fixture 组装](../gateway/yanzhi_gateway/adapters/fixture.py#L70) · [演示说明](../README.md#L198)

### P1-08 双源分歧没有联动受影响的摘要和派生结论

技能要求在数据说明列出 `conflicts`，但三行结论的发布条件只检查身份、期间和合并范围。在本地模拟的两期销售净利率中，两源分别从 8% 升到 18% 和从 18% 降到 8%，网关已给出两个带期别的 `conflict`。按模板仍可先发布无保留的盈利质量结论和 `+10 个百分点`，读者到数据说明才看到相反证据。将分歧按指标及期间关联到摘要和派生值，就地披露来源分歧并约束结论，保留未受影响的项目。 [校验规则](../skills/earnings-review/SKILL.md#L36) · [摘要发布条件](../skills/earnings-review/SKILL.md#L65) · [数据说明](../skills/earnings-review/SKILL.md#L110) · [网关逐期分歧](../gateway/yanzhi_gateway/crosscheck.py#L254)
