# 财报解读第六轮合规复核

**未通过 · 0 P0 / 3 P1。** 本报告复核合规一项；整轮须八项独立审查均为 0 P0 且 0 P1。按信任金字塔，仅将离线可复现的关键警示缺失、错误归属或覆盖结论计为 P1。 [验收口径](TRUST-PYRAMID.md) · [第五轮合规报告](skill-earnings-r5-compliance.md)

离线核对了命令、skill、README、网关与 HTML。网关现有 59 项测试通过；以下 P1 均通过合成供应商回包、独立 SQLite 缓存和实际报告渲染复现。聊天部分按提示词和模板静态核对，未实测宿主生成的聊天回复。

## P1-02 · 单独转发财报表会丢失来源、分歧和许可提示

以两份已验证身份且确认合并口径的合成回包取 2025 年三季报，东财销售净利率为 25%，次源为 18%。先生成一次报告写入缓存，再令财报缓存过期并让两源财报读取失败。再次调用 `build_snapshot` 和 `render_report`，财报回包为 `cache_state=stale` 且校验为 `conflict`。单独复制「财报明细」表及表题，销售净利率只显示主源的 25.00% 及报告期。东财来源、过期状态、分歧和逐源确认再分发授权的提示均留在表外。 [模块与页脚](../gateway/yanzhi_gateway/report.py#L386) · [财报表题](../gateway/yanzhi_gateway/report.py#L585) · [分歧明细](../gateway/yanzhi_gateway/report.py#L617)

聊天硬规则要求转发时保留来源、数据时点、适用状态及许可提示。模板里累计同比只提示保留工具名、期间和字段行，单季只提示保留推导口径，盈利质量表与三行结论仍依赖节外的信息。此处为模板核对结果。 [聊天硬规则](../skills/earnings-review/SKILL.md#L53) · [聊天模板](../skills/earnings-review/SKILL.md#L80)

## P1-03 · 版本冲突只标报告期，无法定位真实受影响字段

给东财适配器返回同一证券的两条 2025 年三季报，公告日期为 2025-10-25 和 2025-11-25，仅营收不同，分别为 900 亿和 870 亿元。网关数据与溯源字段均只返回冲突期 `20250930`，两条公告日期及实际受影响字段均未保留。HTML 横幅将数值未变的归母净利润、EPS 和 ROE 也列入受影响字段，同期列头和 870.00 亿元单元格仍按普通列和值渲染。 [东财识别与去重](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L180) · [HTML 财报列与横幅](../gateway/yanzhi_gateway/report.py#L542)

给 Tushare 适配器返回有效的同期指标，再模拟两条利润表记录，营收为 900 亿和 870 亿元，归母净利润为 130 亿和 120 亿元。本轮已能在数据和溯源字段中标出冲突期 `20250930`，第五轮的同期版本静默去重已修复。回包仍只留第一条金额和冲突期，未保留实际变动字段及合成回包提供的 `ann_date`。聊天能据此暂停该期派生，无法据此区分发生变动的指标。 [Tushare 利润表请求与检测](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L224) · [Tushare 返回结构](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L280) · [聊天版本规则](../skills/earnings-review/SKILL.md#L46)

## P1-04 · HTML 首屏把五项指标的核对结果概括为财报「两源一致」

通过多源适配器提供两份同为 2025 年三季报、证券身份验证与合并口径均满足的合成回包。两源的 EPS、加权 ROE、毛利率、净利率、资产负债率相同，营收分别为 870 亿和 580 亿元，归母净利润分别为 120 亿和 80 亿元。网关返回 `ok`，`checked` 只有这五个指标在该期的键，`missing` 为空。首屏财报卡显示「两源一致」「5 项在容差内一致」，未指明两家供应商、实际指标及期间，也未标出两项核心金额未参与比对。通用审计边界说明和折叠明细已出现，财报卡仍给出上述范围过宽的结论。 [可比指标](../gateway/yanzhi_gateway/crosscheck.py#L81) · [状态判定](../gateway/yanzhi_gateway/crosscheck.py#L299) · [首屏标签](../gateway/yanzhi_gateway/report.py#L93) · [首屏卡片](../gateway/yanzhi_gateway/report.py#L368) · [折叠明细](../gateway/yanzhi_gateway/report.py#L651)

## P2 · 证据摘要的解释位置及格式

首屏已有校验审计边界说明，证据摘要的详细范围和跨时稳定性说明在数据出处区。两处是否放在一起，以及调整 HTML 中直接显示的 Markdown 粗体符号，均属编辑和排版偏好。 [首屏说明](../gateway/yanzhi_gateway/report.py#L368) · [摘要说明](../gateway/yanzhi_gateway/report.py#L398)
