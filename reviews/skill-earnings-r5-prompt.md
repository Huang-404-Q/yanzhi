# 财报解读第五轮确认 · Prompt

**未通过（0 P0，5 P1）。** 整轮门槛为 0 P0 且 0 P1。逐条复核了 r4 的 7 项 P1，并检查当前技能、命令、网关、测试和 README。网关 59 项测试在禁网条件下通过。用本地 fixture 和模拟上游回包复现数据行为，宿主提示词按静态结构核查。 [第四轮记录](skill-earnings-r4-prompt.md) · [README](../README.md)

## P1-01 · 原始命令参数进入提示词正文（r4 P1-01）

命令把 `$ARGUMENTS` 直接插入一对反引号。离线字面替换含闭合反引号、空行和普通测试标题的参数后，标题出现在命令正文层级。输入提取规则位于插值之后，无法保持原有的 Markdown 边界。快捷命令应从宿主接收结构化参数或可靠编码的输入，解析成功后只向后续步骤传递完整证券标识。 [命令插值与提取规则](../commands/earnings.md#L6)

## P1-02 · 固定指标行仍缺字段和期值校验（r4 P1-02）

用两期 `YYYY-MM-DD` 模拟 Tushare 回包，`as_of` 和 `data.periods` 归一化为 `20250930`、`20240930` 等标准期键，营收和归母净利润已可按标准键取得，`eps_basic.values` 和 `roe_unverified.values` 仍使用带连字符的期键。固定期键因此会漏掉实际存在的 EPS。该回包只有 `roe_unverified`，固定模板仍要求加权 ROE。应统一所有指标的期键，并为每个固定行和派生操作数规定精确指标 ID、所需定义和单位、有限数值检查及缺项写法。 [前置检查与取值规则](../skills/earnings-review/SKILL.md#L60) · [固定同比表](../skills/earnings-review/SKILL.md#L87) · [Tushare 期键生成](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [Tushare 指标取值](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L188)

## P1-03 · 摘要、表格和窄屏仍缺可定位到原值的逐项证据（r4 P1-03）

摘要沿用「来源同上」，同比表泛指工具、报告期与字段，窄屏示例给出对照值和操作数但没有证据引用。模拟回包确认东财实际读取 `TOTALOPERATEREVE`，回包的 `source_column` 却是「营业总收入」。Tushare 的 `income.n_income_attr_p` 与 `fina_indicator.netprofit_margin` 共用 `fina_indicator(+income)`，指标对象未注明各自端点。网关应返回逐指标实际端点与列名，三种输出应共用能定位证券、期间、单位与原值的引用，派生值同时链接全部操作数并给出公式。 [摘要和同比表](../skills/earnings-review/SKILL.md#L80) · [窄屏模板](../skills/earnings-review/SKILL.md#L146) · [东财列映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L17) · [东财回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L198) · [Tushare 回包](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222)

## P1-04 · 错误的调用集合仍能通过双摘要门槛（r4 P1-04）

用同一证券的 fixture 清单验证三种情况。两次行情加一次资料、财报取 4 期再加行情和资料、正确三次调用再加一次行情，均返回 `consistent=true`、`complete=true`、`failures=0`，调用数分别为 3、3、4，均通过技能现有检查。快捷命令及复现模板只明确处理 `consistent=false`，清单请求失败也缺明确分支。应逐条匹配本次预期的 `get_financials(periods=8)`、`get_quote`、`get_profile`、规范化证券和状态，对无法取得或核验的双摘要统一标为不可用。 [命令清单步骤](../commands/earnings.md#L15) · [技能清单门槛](../skills/earnings-review/SKILL.md#L65) · [清单匹配实现](../gateway/yanzhi_gateway/server.py#L312) · [`complete` 定义](../gateway/yanzhi_gateway/provenance.py#L199)

## P1-05 · 复合证券标识截取及成功回包比对仍有歧义（r4 P1-05）

网关直接解析会拒绝 `SH.000001` 与 `000001.SS`，解析内部裸码 `000001` 却会得到 `000001.SZ`。命令列出支持格式并要求保留显式市场，仍缺把复合标识整体交给解析器、拒绝后停止取数的规则。另一方面，请求 `SH600519` 时，三项成功回包的 `data.symbol` 均为 `600519`，按字面检查一致性会误拒。应明确用规范化证券和可用的回包市场证据比较，独立核对财报 `provenance.fields.identity_verified`，避免把由请求构造的 `provenance.symbol` 用作回包身份依据。 [快捷命令](../commands/earnings.md#L8) · [技能身份规则](../skills/earnings-review/SKILL.md#L37) · [证券解析器](../gateway/yanzhi_gateway/utils.py#L33) · [来源标识构造](../gateway/yanzhi_gateway/server.py#L183)

