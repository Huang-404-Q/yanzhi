# 财报解读第四轮确认 · Prompt

**未通过。0 P0 / 7 P1。** 整轮通过门槛为 0 P0 / 0 P1，本维度仍有阻塞项。

逐条复核第三轮 8 项 P1。离线检查当前技能、快捷命令、网关、测试与 README，使用 fixture 和模拟回包验证数据行为。宿主模型行为依据提示词静态判定。 [第三轮审查](skill-earnings-r3-prompt.md)

## 未解决的 P1

### P1-01 · 原始命令参数仍进入提示词正文（第三轮 P1-01）

命令仍将 `$ARGUMENTS` 直接插入一对反引号。离线字面替换含闭合反引号、换行和测试标题的参数，得到与命令正文同层的独立 Markdown 标题。后续的提取规则约束模型行为，原始内容已进入提示词结构。应由宿主传入结构化参数或可靠编码，并仅将解析后的完整证券标识交给后续流程。 [快捷命令](../commands/earnings.md#L6) · [技能文本规则](../skills/earnings-review/SKILL.md#L47)

### P1-02 · 固定指标及其操作数仍缺可执行的字段校验（第三轮 P1-02）

技能已禁止把明确不同口径的值填入固定行。执行步骤仍未规定每行对应的 `data.indicators` ID、应有的单位和定义，以及如何校验具体期值为有限数值。模拟 Tushare 接受两个 `YYYY-MM-DD` 期值后，`data.periods` 和 `as_of` 使用 `YYYYMMDD`，EPS 的 `values` 却保留带连字符的键，营收和利润的 `values` 为空。同时回包只有 `roe_unverified`，没有模板所需的 `roe_weighted`。仅检查 `as_of` 和 `data.indicators` 非空仍会进入固定模板，真实存在的 EPS 同期值可能被报缺，必填展示行也没有明确的缺项规则。应统一各指标的期键，逐项核对精确 ID、期别、定义、单位和数值，并在对应行说明缺项。 [指标与执行规则](../skills/earnings-review/SKILL.md#L47) · [固定同比表](../skills/earnings-review/SKILL.md#L86) · [Tushare 期键及指标](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168)

### P1-03 · 摘要、表格和窄屏输出仍缺逐项可定位的证据（第三轮 P1-04）

摘要仍写「来源同上」，同比表仅泛指工具、期别和字段，窄屏虽已补上对照值和单季操作数，仍缺逐值来源依据。模拟回包确认东财把展示标签「营业总收入」填入 `source_column`，源列为 `TOTALOPERATEREVE`。Tushare 把来自 `income` 的归母净利润和来自 `fina_indicator` 的销售净利率统一标为 `fina_indicator(+income)`。应返回逐指标实际端点和列名，并让各输出共用能定位证券、报告期、指标、原值与单位的证据引用。派生值应同时引用完整操作数和公式。 [摘要与同比表](../skills/earnings-review/SKILL.md#L79) · [窄屏模板](../skills/earnings-review/SKILL.md#L144) · [东财字段映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L17) · [东财回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L198) · [Tushare 两个端点](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210)

### P1-04 · 清单仍可把空、缺项或夹带调用的结果判为本次证据（第三轮 P1-05）

离线 fixture 已能用 `SH600519` 查询正确清单。同一 `run_id` 下，空清单、仅有 `get_quote` 的清单、额外加入一次 `get_financials(periods=4)` 的清单均返回 `consistent=true`；仅有行情的清单还返回 `complete=true`，多出的财报调用会改变摘要。规范化失败时的六码回退也让 `600519.SZ` 通过一份沪市清单的校验。命令和技能仍只按 `consistent=false` 降级，未处理清单获取失败、条目缺失或调用参数不符。应比较完整证券标识与本次预期的三项工具、参数和调用状态，对无法取得或验证的摘要明确标记不可用。 [清单实现](../gateway/yanzhi_gateway/server.py#L285) · [六码回退](../gateway/yanzhi_gateway/server.py#L46) · [清单 `complete` 定义](../gateway/yanzhi_gateway/provenance.py#L199) · [技能复现区](../skills/earnings-review/SKILL.md#L136)

### P1-05 · 复合证券标识仍可被截成裸码，合法回包也可能被判错配（第三轮 P1-06）

命令列出支持的写法，但没有规定拒绝不合法的完整标识后不得回退到内部六码。离线解析确认 `SH.000001` 和 `000001.SS` 都会被拒绝，截出 `000001` 则会查询 `000001.SZ`。同时三项 fixture 成功回包的 `data.symbol` 都为裸码 `600519`，逐字核对 `SH600519` 会误拦。`provenance.symbol` 来自请求，须结合真实回包的代码和可用市场证据核对，并独立检查 `provenance.fields.identity_verified`。应整体解析用户的证券标识，并定义带交易所请求与裸码回包的等价比较。 [快捷命令](../commands/earnings.md#L8) · [技能身份规则](../skills/earnings-review/SKILL.md#L37) · [证券解析](../gateway/yanzhi_gateway/utils.py#L33) · [来源标识生成](../gateway/yanzhi_gateway/server.py#L161) · [README 覆盖范围](../README.md#L199)

### P1-06 · 演示合并范围仍未接通单季推导和三行结论（第三轮 P1-07）

fixture 财报 `as_of` 现为 `20250930`，最新期、指定前期和上年同期均有营收与利润值。其 `reporting_scope` 为 `合并报表（演示样本）`，技能硬规则和执行步骤只列 `合并报表`。按提示词字面门槛执行时，演示仍可被归为「合并范围未确认」，拦下单季、同比及三行结论。应显式接纳 fixture 的模拟合并范围，并以 `data.periods` 及实际操作数的期键校验报告期。 [报告期与合并门槛](../skills/earnings-review/SKILL.md#L17) · [执行与摘要门槛](../skills/earnings-review/SKILL.md#L59) · [Fixture 财报](../gateway/yanzhi_gateway/adapters/fixture.py#L70)

### P1-07 · 配置 Tushare 后财报双源校验仍不可达（本轮发现）

README 将 Tushare 列为可验证财报双源的条件。实际自动路由的财报比对要求两边都精确返回 `合并报表`，Tushare 财报固定返回 `以源站为准（合并范围未确认）`。用两期销售净利率方向相反的东财与 Tushare 模拟回包，直接调用比对器得到 `conflict`，经生产多源路由则得到 `unavailable`，报告拿不到可供展示的分歧证据。现有多源财报测试给两边都造了 `合并报表`，未覆盖这个组合。应保留范围保护，并如实说明当前覆盖范围。只有取得可核实的同口径证据后才启用该组合的财报比对。 [README 双源说明](../README.md#L19) · [适配器注册](../gateway/yanzhi_gateway/registry.py#L58) · [多源门槛](../gateway/yanzhi_gateway/adapters/multi.py#L169) · [Tushare 范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L254) · [现有测试](../gateway/tests/test_sources.py#L231)
