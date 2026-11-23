# 财报解读第五轮合规复核

**未通过，0 P0 / 3 P1。** 通过标准为 0 P0 且 0 P1。已离线复核 R4 的三项 P1、当前 skill、命令、网关、测试与 README。网关现有 59 项测试通过。聊天输出按指令和模板静态核对，网关与 HTML 用合成回包复现。 [R4 合规审查](skill-earnings-r4-compliance.md)

## P1-02 · 单独转发财报表或摘要仍会丢失证据与许可提示

聊天硬规则要求复制时同时保留来源、数据时点、适用状态和再分发提示。累计同比模板的独立转发提示只指向工具、期间和字段行，单季转发行只有推导口径，盈利质量表没有随表提示，三行结论也依赖节外说明。HTML 合成样例中，财报来自过期缓存，同期销售净利率两源分别为 25% 和 18%。单独截取财报表及表题只见 25%，缺失供应商、过期与分歧标记以及逐源确认再分发授权的提示。 [聊天转发规则](../skills/earnings-review/SKILL.md#L54) · [聊天模板](../skills/earnings-review/SKILL.md#L80) · [HTML 模块状态](../gateway/yanzhi_gateway/report.py#L384) · [HTML 财报表题](../gateway/yanzhi_gateway/report.py#L582) · [HTML 页脚](../gateway/yanzhi_gateway/report.py#L401)

## P1-03 · 财报版本冲突仍无法定位到受影响字段

合成东财 2025 年三季报同期两条记录，营收分别为 900 亿和 870 亿元。回包只保留冲突期及选中值，丢失可用的公告日期及受影响字段。HTML 的表外横幅标明该期冲突未裁决，同期列头和 870 亿元单元格仍按普通数值展示。合成 Tushare 利润表同期两条记录，营收及归母净利润均不同，去重后只返回第一条，数据和溯源字段中的 `version_conflicts` 均为空。聊天 skill 因此无法对该期利润表数据标出冲突。 [东财版本检测与去重](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L177) · [Tushare 利润表去重](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222) · [Tushare 冲突字段来源](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L173) · [HTML 列头、单元格及横幅](../gateway/yanzhi_gateway/report.py#L542) · [聊天版本规则](../skills/earnings-review/SKILL.md#L46)

## P1-04 · HTML 首屏仍夸大双源校验覆盖范围

合成两家供应商同为 2025 年三季报的回包，五项可比指标相同，营收分别为 870 亿和 580 亿元。网关返回 `ok`，营收和归母净利润均未进入 `checked` 或 `missing`。HTML 首屏仍显示「财报校验」「两源一致」「5 项在容差内一致」，未就地给出比对供应商、实际字段和期间，也未注明营收和归母净利润未参与。证据摘要在首屏首次出现，其记录范围和审计边界在页尾才说明。 [财报可比字段](../gateway/yanzhi_gateway/crosscheck.py#L81) · [状态判定](../gateway/yanzhi_gateway/crosscheck.py#L299) · [HTML 首屏](../gateway/yanzhi_gateway/report.py#L367) · [折叠核对明细](../gateway/yanzhi_gateway/report.py#L637) · [HTML 摘要说明](../gateway/yanzhi_gateway/report.py#L396)
