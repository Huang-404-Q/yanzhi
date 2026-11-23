# 财报解读第六轮确认 · Prompt

**未通过。0 P0，3 P1。** 整轮通过条件为 0 P0 且 0 P1，本报告只覆盖 Prompt 审查。断网运行 `gateway/tests`，59 项全部通过。另用本地 fixture、模拟上游回包和字面替换逐条复核第五轮。宿主模型输出未经实测。 [分级标准](TRUST-PYRAMID.md) · [第五轮报告](skill-earnings-r5-prompt.md)

## 可复现的 P1

### P1-01 · 工具回包把指标关联到错误或不完整的源字段（r5 P1-03）

用东财模拟回包 `SECUCODE=600519.SH`、`REPORT_DATE=2025-09-30`、`TOTALOPERATEREVE=123` 调用财报适配器。`revenue.values["20250930"]` 为 `123`，`source_column` 返回中文标签「营业总收入」，回包没有实际列名 `TOTALOPERATEREVE`。同时模拟 Tushare 的 `income.n_income_attr_p` 和 `fina_indicator.netprofit_margin`，两项都只能引用同一个 `fina_indicator(+income)`，指标对象没有各自的端点。按模板的「字段名／字段映射」交付时，无法用回包定位实际源列或分清端点。应逐指标返回实际端点和列名，并在直接值及派生操作数处引用。 [东财字段映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L17) · [东财指标回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L201) · [Tushare 指标与端点](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L190) · [报告模板](../skills/earnings-review/SKILL.md#L81)

### P1-02 · 复现区会误述失败清单，且未明确拒绝重复调用（r5 P1-04）

用同一个 `run_id` 调用财报、行情、资料。让财报适配器抛出 `AdapterError`，其余两项由 fixture 正常返回。清单实际记录 `get_financials=error`、`get_quote=ok`、`get_profile=ok`，并返回 `consistent=true`、`complete=false`、`failures=1`、`tool_calls=3`。技能却要求复现区写「清单仅记录了失败的财报调用」，与清单事实矛盾。 [失败分支](../skills/earnings-review/SKILL.md#L65) · [网关失败记录](../gateway/yanzhi_gateway/server.py#L212) · [清单状态](../gateway/yanzhi_gateway/provenance.py#L199)

另用全成功 fixture 比较标准三次调用与追加一次行情的运行。后者仍满足同一证券、三类调用齐全、财报 `periods=8`、至少三条、无失败，但 `tool_calls=4` 且两个摘要均与标准运行不同。重复两次行情而漏财报、财报只取 4 期也能得到 `consistent=true`、`complete=true`，技能已有的调用类型和参数检查可拒绝这两种情况。复现区应按实际状态说明清单，并要求恰好三条逐项匹配，含规范化证券、参数和调用状态。清单未取得时也应明确标记复现信息不可用。 [技能检查](../skills/earnings-review/SKILL.md#L65) · [快捷命令](../commands/earnings.md#L12) · [清单匹配规则](../gateway/yanzhi_gateway/server.py#L321)

### P1-03 · 无代码的公司资料通过身份检查，可给财报冠错公司名（r5 P1-05 延伸）

请求 `600519`。模拟东财财报回包携带 `SECUCODE=600519.SH`，行情带 `代码=600519` 且省略名称。资料回包只给 `股票简称=Different Sample Co` 和 `行业=Synthetic`，省略 `股票代码`。实际调用三个网关工具后，六个 `data.symbol`／`provenance.symbol` 均为 `600519`，三个回包都标 `identity_verified=true`、`degraded=false`，资料仍保留该名称。财报身份真实通过了模拟源代码核对，资料身份则由请求代码补齐。当前前置检查与标题规则因此允许把无法归属的公司名用于财报标题。资料缺少身份凭据时应标为未验证，财报标题只能使用已核实名称或代码。 [资料适配器](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L95) · [身份默认值](../gateway/yanzhi_gateway/adapters/base.py#L13) · [网关写入身份状态](../gateway/yanzhi_gateway/server.py#L160) · [技能身份与标题规则](../skills/earnings-review/SKILL.md#L37)

## 第五轮逐项复核

| 第五轮项 | 第六轮结果 |
|---|---|
| P1-01 参数插值 | P2。用含换行和反引号的普通测试标记做字面替换，可在正文产生新标题。未实测宿主如何展开和处理该输入，未复现错误取数、结论或警示丢失。 |
| P1-02 指标和期间校验 | 期键问题已修复。模拟 `2025-09-30`、`2024-09-30`，七个指标统一使用 `20250930`、`20240930`，EPS 按标准键取得 `3`、`2`。ROE 仍仅为 `roe_unverified`，硬规则禁止填入加权 ROE 行。固定行补充精确 ID 和缺项示例属 P2。 [归一化与取值](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168) · [口径规则](../skills/earnings-review/SKILL.md#L48) |
| P1-03 逐项证据 | 错误或不完整的源字段仍可复现，见本轮 P1-01。摘要、表格和窄屏的引用摆放属 P2。 |
| P1-04 复现清单 | 失败清单的描述与实际工具回包矛盾，额外调用仍存在门槛歧义，见本轮 P1-02。 |
| P1-05 证券标识 | 解析器拒绝 `SH.000001` 与 `000001.SS`，裸 `000001` 解析为 `000001.SZ`。合法 `SH600519` 的三个成功回包均返回裸码 `600519`。宿主是否误截或按字面拒绝仍未实测，记 P2。实际回包身份漏检见本轮 P1-03。 [证券解析器](../gateway/yanzhi_gateway/utils.py#L33) · [快捷命令提取规则](../commands/earnings.md#L8) |
