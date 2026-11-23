# 财报解读第五轮语义复核

**未通过。0 P0 / 4 P1，门槛为 0 P0 且 0 P1。** 逐条复核 r4 的四项 P1，并对照当前 skill、命令、网关、测试和 README。禁网运行网关测试，59 项通过。以下反例用本地数据替身调用 `get_financials`，并核对实际回包和 HTML。技能行为依据规则文本判断。 [r4 语义复核](skill-earnings-r4-semantics.md) · [命令入口](../commands/earnings.md#L10-L18)

## P1-1 Tushare 指标期键仍与报告期失配（部分修复）

输入 `end_date=2025-09-30` 时，`as_of`、`data.periods` 和利润表金额现在都使用 `20250930`。EPS 1.20 及 `roe_unverified` 仍以 `2025-09-30` 为键。HTML 在 `20250930` 的 EPS 单元格显示缺值，技能按固定期键也会漏掉已有的同比操作数。指标字典应统一使用归一化报告期键。 [Tushare 期键与指标](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168-L220) · [利润表关联](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222-L246) · [HTML 按期取值](../gateway/yanzhi_gateway/report.py#L540-L554) · [技能期间规则](../skills/earnings-review/SKILL.md#L17-L26)

## P1-2 同期版本证据仍丢失，Tushare 利润表冲突仍无标记（部分修复）

Tushare 指标表现在会标记重复值冲突。上年同期 EPS 分别为 1.00 和 1.50 时，回包标记该期并只保留 1.00。利润表仍按期保留首条，营收为 900 亿和 870 亿元、归母净利润也不同的同期记录只回传第一条，`version_conflicts` 没有该期。版本停算规则因此无法覆盖利润表中这类冲突本身。 [指标表标记与去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L151-L187) · [利润表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222-L246) · [技能停算规则](../skills/earnings-review/SKILL.md#L46-L47)

东财的 900 亿和 870 亿元反例仍只回传后者。HTML 现在在表上方列出冲突期，但该期营收单元格仍作为普通值显示 `870.00 亿元`，表内看不到版本状态或另一候选值。应保留可取得的版本日期和候选值，并在受影响的期间与数值处标记未裁决状态。现有东财回归测试只断言有冲突期及合并范围。 [东财版本与回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L177-L235) · [HTML 数值与横幅](../gateway/yanzhi_gateway/report.py#L540-L565) · [现有回归测试](../gateway/tests/test_round1_fixes.py#L328-L348)

## P1-3 Tushare 原字段仍被标为合并累计（未修复）

利润表仍未请求或筛选 `report_type`。同一期替身提供 `revenue=1,000` 亿元、`total_revenue=1,200` 亿元，工具把前者标成「合并报表营业总收入（累计）」，同时声明合并范围未确认。HTML 将 1,000 亿元展示为「营业总收入」，并把收入和利润都标为累计。技能的合并范围门槛可停算金额派生，工具与 HTML 的直接值仍错标。应在核实源字段及报表类型后赋予合并累计口径，未核实的值应展示原字段及待确认口径。 [利润表请求与映射](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222-L246) · [范围声明](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L263-L280) · [字段定义](../gateway/yanzhi_gateway/crosscheck.py#L61-L71) · [HTML 标签与表注](../gateway/yanzhi_gateway/report.py#L540-L587) · [技能口径门槛](../skills/earnings-review/SKILL.md#L25)

## P1-4 配置 Tushare 后仍无可用的财报双源路径（未修复）

按实际 `auto` 路由配置测试 token，东财和 Tushare 同一标准报告期的 EPS、毛利率、净利率、资产负债率均返回相同数值。Tushare 的合并范围仍固定为未确认，工具整对拒比并返回 `unavailable`，既无 `checked`，也无逐指标、逐期间的 `skipped`。腾讯和巨潮无财报接口，新浪财报身份未验证。README 已披露源的排除条件，但仍在「已验证」下列出财报双源，并称口径不同会进入 `skipped`。应保留范围门槛，让有范围证据的指标期可进入核对，并记录其余组合的跳过原因。现有双源成功测试仅使用双方预设为合并报表的适配器替身。 [默认路由](../gateway/yanzhi_gateway/registry.py#L55-L68) · [合并范围门槛](../gateway/yanzhi_gateway/adapters/multi.py#L157-L188) · [Tushare 范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L274-L279) · [README 双源说明](../README.md#L15-L20) · [README 跳过规则](../README.md#L196) · [双源成功测试](../gateway/tests/test_sources.py#L231-L259)
