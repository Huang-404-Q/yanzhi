# 财报解读第五轮确认（UX）

**未通过。0 P0 / 3 P1。** 通过标准为整轮同时达到 0 P0 和 0 P1。

逐条复核 r4 的三项 P1。离线运行 59 项网关测试，全部通过，并用临时 SQLite、演示数据和模拟上游复测。聊天输出依据命令和 skill 静态核对。 [第四轮评审](skill-earnings-r4-ux.md) · [命令入口](../commands/earnings.md#L8) · [README 使用说明](../README.md#L79) · [README 离线配置](../README.md#L153)

## P1-3 渲染能力未知时仍可能输出宽表

四条短行示例实测为 34、20、23、28 列。降级规则仍以「表格折行时」为触发条件。聊天宿主未提供可用宽度或表格渲染能力时，流程可能沿用四列表格，40 列纯文本界面仍会拆行，读者难以对应本期、上年同期和变化。 [累计同比模板](../skills/earnings-review/SKILL.md#L87) · [窄屏规则](../skills/earnings-review/SKILL.md#L146)

## P1-5 非标准报告期仍被静默跳过

模拟东财同时返回 `20251130` 和 `20250930`，网关仅回传 `20250930`，回包没有被跳过的日期或筛选原因。首屏仍把所选日期称为「本次数据源返回的最新报告期」，读者无法得知源站还有一条更晚的日期因不属于标准季末而被跳过。 [东财日期筛选](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166) · [财报回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L219) · [首屏报告期](../skills/earnings-review/SKILL.md#L77)

## P1-7 带交易所前缀时，单项故障仍可能中断可用财报

以命令支持的 `SH600519` 取数并模拟行情源故障，财报和公司资料回 `symbol=600519`，行情错误回显 `symbol=SH600519`，清单为 `consistent=true`、`failures=1`。命令和 skill 要求先核对三份代码，skill 的硬规则要求不一致时停止。两处均缺少按规范化证券身份比对的说明，也未区分成功回包的身份与错误回显。按字段字面核对会触发停止，覆盖后续「行情失败时照常输出财报」的分支。 [命令入口](../commands/earnings.md#L8) · [错误回显](../gateway/yanzhi_gateway/server.py#L204) · [身份硬规则](../skills/earnings-review/SKILL.md#L37) · [部分失败分支](../skills/earnings-review/SKILL.md#L66)
