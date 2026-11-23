# 财报解读第六轮语义复核

**未通过（0 P0 / 3 P1）。** 整轮验收要求 0 P0 且 0 P1，本次语义复核已触发阻塞。逐条复核第五轮的四项 P1。禁网运行网关测试，59 项通过。下列结果使用合成上游回包、独立临时 SQLite 缓存和 `600519.SH`，调用实际 `get_financials(periods=8)` 和 `generate_report`。聊天输出约束按命令和技能文本核对。 [分级标准](TRUST-PYRAMID.md) · [第五轮语义复核](skill-earnings-r5-semantics.md) · [命令入口](../commands/earnings.md#L10-L18)

## 第五轮问题复核

| 第五轮问题 | 第六轮结果 |
|---|---|
| P1-1 Tushare 指标期键失配 | 已修复。指标表返回 `2025-09-30` 和 `2024-09-30`，利润表返回 `2025-09-30` 时，`as_of`、`periods`、EPS、`roe_unverified` 和营收使用同一套规范期键。HTML 的两期 EPS 分别显示 1.20 和 1.00。 [指标期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168-L221) · [利润表关联](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L228-L260) |
| P1-2 同期版本证据丢失 | 部分修复。Tushare 利润表现在也会标记冲突期，候选值与公告日期仍丢失。见本轮 P1-1。 |
| P1-3 Tushare 原字段错标为合并累计 | 未修复。见本轮 P1-2。 |
| P1-4 默认路由缺少可用财报双源路径 | 未修复。见本轮 P1-3。 |

## P1-1 同期冲突已标期，候选值和版本日期仍丢失

- **Tushare。** 给 `fina_indicator` 一条 `20250930` 记录和两条 `20240930` 记录，上年同期 EPS 分别为 1.00、1.50。给 `income` 上年同期营收 900 亿、870 亿元，归母净利润 450 亿、430 亿元，本期营收 1,000 亿、990 亿元，归母净利润 500 亿、490 亿元。回包的 `version_conflicts` 同时包含 `20240930` 和 `20250930`，已识别单独出现在利润表的冲突。上年同期只保留 EPS 1.00、营收 900 亿元和归母净利润 450 亿元。利润表请求字段未包含公告日期，无法追溯其他候选版本。 [指标去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L151-L188) · [利润表冲突与取值](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L224-L261)
- **东财。** 给同一 `REPORT_DATE=2025-09-30` 两条记录，`NOTICE_DATE` 分别为 `2025-10-29`、`2025-11-10`，`TOTALOPERATEREVE` 分别为 900 亿、870 亿元，其他指标相同。回包标注 `version_conflicts=["20250930"]`，仅保留 870 亿元，两条公告日期均未透出。HTML 有期级「版本冲突未裁决」横幅，正文营收仍为普通单元格 `870.00 亿元`。候选值、公告日期及冲突对应的具体字段无法从交付物恢复。技能已规定受影响期停算。 [东财版本检测与取值](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L180-L232) · [HTML 单元格与横幅](../gateway/yanzhi_gateway/report.py#L544-L568) · [技能停算规则](../skills/earnings-review/SKILL.md#L46-L47)

## P1-2 Tushare 把 `revenue` 错标为合并报表营业总收入

给同一期利润表 `revenue=100000000000`、`total_revenue=120000000000`、`n_income_attr_p=50000000000` 和 `report_type="1"`，替身按请求字段返回。适配器请求 `revenue`，未请求 `total_revenue` 或 `report_type`。工具把 1,000 亿元定义为「合并报表营业总收入（累计）」。同一回包声明合并范围未确认。HTML 把 1,000 亿元展示为「营业总收入」，并说明收入和利润为累计口径。技能会停止合并范围未确认的金额派生，工具与 HTML 的直接值仍带有未经核实的字段和期间口径。 [Tushare 利润表请求与映射](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L224-L261) · [范围声明](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L280-L299) · [指标定义](../gateway/yanzhi_gateway/crosscheck.py#L61-L71) · [HTML 财报标签与表注](../gateway/yanzhi_gateway/report.py#L544-L587) · [技能口径门槛](../skills/earnings-review/SKILL.md#L25)

## P1-3 配置 Tushare 后，默认路由仍无法完成财报双源校验

设置测试 token 后使用实际 `get_adapter("auto")`。东财和 Tushare 的 `20250930` 均返回 EPS 1.20、毛利率 90%、净利率 52%、资产负债率 20%。取数成功，东财为主源，次源 Tushare 的校验结果为 `unavailable`，理由为合并范围未确认，回包没有 `checked` 或逐指标、逐期的 `skipped`。Tushare 固定返回未确认的范围，新浪回包身份未验证，腾讯与巨潮没有财报接口。当前注册路由没有可进入财报双源比较的次源，也无法给出逐指标、逐期的排除记录。双源成功测试使用了预设合并范围的适配器替身。 [默认路由](../gateway/yanzhi_gateway/registry.py#L55-L68) · [范围门槛](../gateway/yanzhi_gateway/adapters/multi.py#L157-L188) · [Tushare 范围声明](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L294-L298) · [双源成功测试](../gateway/tests/test_sources.py#L231-L259) · [README 双源说明](../README.md#L19) · [README 跳过规则](../README.md#L196)

## P2

README 的可选次源配置与财报排除条件分处配置表和能力介绍，属于文档编排偏好。 [能力介绍](../README.md#L19) · [配置表](../README.md#L158)
