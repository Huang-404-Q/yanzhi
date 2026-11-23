# 财报解读第四轮语义复核

**未通过（0 P0 / 4 P1）。** 逐条对照第三轮记录，复核当前技能、命令、网关、测试和 README。离线网关测试 58 项通过。下列反例用本地数据、适配器替身和实际工具回包或 HTML 渲染复现。技能的输出行为按规则文本判断。 [第三轮记录](skill-earnings-r3-semantics.md) · [命令入口](../commands/earnings.md#L10-L18)

## P1-1 Tushare 报告期归一化后，指标期键仍会失配

替身在指标表和利润表均返回 `end_date=2025-09-30`。网关把 `as_of` 和 `data.periods[0]` 都设为 `20250930`，EPS 1.20 仍以 `2025-09-30` 为键，利润表以原始日期建索引后关联不到营收。HTML 在该报告期显示缺值，技能也会按标准期键把已有操作数判为缺失。指标值字典、利润表关联和报告期列表需要共用同一规范期键。 [Tushare 指标期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168-L207) · [利润表关联](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210-L231) · [HTML 按期取值](../gateway/yanzhi_gateway/report.py#L540-L554) · [技能期间规则](../skills/earnings-review/SKILL.md#L17-L26)

## P1-2 多版本仍可被静默折叠

Tushare 指标表与利润表依然保留同一期首条记录，查询与回包缺少逐期版本证据和冲突标记。离线替身中，本期 EPS 为 2.00，上年同期两条披露分别为 1.00 和 1.50。工具仅返回 1.00，技能的版本停算规则无法触发，按被选中的基数计算为 +100.00%，按另一版本为 +33.33%。在裁决可比版本或取得重述基数前，应暂停相关同比、单季和比率。 [指标表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L151-L175) · [利润表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210-L232) · [技能停算规则](../skills/earnings-review/SKILL.md#L45-L46)

东财对不同值的重复行已输出 `version_conflicts`，但回包仍只保留选中值，HTML 也未消费冲突标记。两条三季报营收分别为 900 亿和 870 亿元的反例中，工具报告版本冲突，HTML 直接展示 870.00 亿。展示层应把版本状态绑定到受影响的报告期和数值。 [东财版本处理](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L177-L235) · [HTML 财报表](../gateway/yanzhi_gateway/report.py#L530-L584)

## P1-3 Tushare 原字段仍被贴上合并累计标签

利润表请求既未取得 `report_type`，也未筛选合并累计报表，仍将 `revenue` 和 `n_income_attr_p` 套入统一定义。替身同一期提供 `revenue=1,000` 亿元和 `total_revenue=1,200` 亿元，工具把 1,000 亿元定义为「合并报表营业总收入（累计）」，HTML 将其显示为「营业总收入」并把收入、利润统称为累计，回包同时声明合并范围未确认。技能能停算金额派生，工具与 HTML 仍会错标直接值。应以已确认的源字段及报表类型赋予累计和合并口径，其余直接值应展示原字段及待确认口径。 [Tushare 映射与范围](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210-L263) · [统一定义](../gateway/yanzhi_gateway/crosscheck.py#L61-L71) · [HTML 标签与表注](../gateway/yanzhi_gateway/report.py#L540-L575) · [技能金额门槛](../skills/earnings-review/SKILL.md#L25)

## P1-4 配置 Tushare 后仍没有可用的财报双源路径

默认 `auto` 路由中，新浪回包无法验证证券身份，腾讯和巨潮没有财报接口，唯一可能的次源 Tushare 始终声明合并范围未确认。新门槛因此将东财与 Tushare 整对排除。离线按注册路由配置 token，两源同一期四个指标均返回相同数值，实际回包为 `unavailable`，没有任何 `checked`，也未按指标和报告期记录 `skipped`。README 描述的可验证财报双源目前无法完成。应保留合并范围门槛，对具备范围证据的指标期组合逐项验证，并记录无法比较的组合及原因。 [README 双源说明](../README.md#L19) · [默认路由](../gateway/yanzhi_gateway/registry.py#L55-L68) · [新浪身份状态](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L237-L248) · [合并范围门槛](../gateway/yanzhi_gateway/adapters/multi.py#L169-L188) · [Tushare 范围状态](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L254-L263)
