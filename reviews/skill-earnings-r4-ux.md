# 财报解读第四轮确认（UX）

**未通过。0 P0 / 3 P1。** 通过标准为整轮同时达到 0 P0 和 0 P1。

逐条核对第三轮 7 项 P1，以下仅记录仍有实际影响的问题。离线运行 58 项网关测试，全部通过。另以演示数据、模拟上游和临时 SQLite 复现边界场景。聊天输出依据命令与 skill 核对，未在宿主中生成回答。 [第三轮评审](skill-earnings-r3-ux.md) · [命令入口](../commands/earnings.md#L8-L16) · [README 使用说明](../README.md#L79-L89) · [离线配置](../README.md#L153-L175)

## P1-3 窄屏降级示例仍超出 40 列

按全宽字符占两列计算，四条示例分别占 42、33、28、41 列。累计营收的结果行和单季利润的推导行在 40 列界面仍会折行。降级条件只写「表格折行时」，渲染能力未知时缺少默认行为。 [窄屏规则与示例](../skills/earnings-review/SKILL.md#L144-L150)

## P1-5 离线演示仍可能停算，异常报告期被静默跳过

实际调用 `get_financials('600519', 8)` 返回财报截止日 `20250930`，并有可用于同比的 `20240930` 和单季推导所需的 `20250630`。返回的 `reporting_scope` 是「合并报表（演示样本）」，skill 的硬规则只指定「合并报表」，没有明确把演示值纳入门槛。按字面执行会输出「合并范围未确认」，用户仍看不到演示同比与单季结果。用临时 SQLite 回放第三轮的 `v2` 缓存载荷后，当前网关也能命中旧的行情时点 `2026-11-20T15:00:00+08:00` 和缺合并范围的字段，继续触发停算。 [演示回包](../gateway/yanzhi_gateway/adapters/fixture.py#L70-L98) · [合并范围及报告期硬规则](../skills/earnings-review/SKILL.md#L17-L25) · [缓存键与命中检查](../gateway/yanzhi_gateway/server.py#L28-L89)

模拟东财同时返回 `20251130` 和标准季末 `20250930` 时，网关选用了后者，并从回包中丢弃 `20251130`。回包没有被跳过的期间或原因，首屏仍按模板称「本次数据源返回的最新报告期」，用户无法获知为何源站更晚的日期没有出现在报告中。 [东财日期筛选](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L166-L175) · [报告期表头](../skills/earnings-review/SKILL.md#L73-L77)

## P1-7 前缀在部分故障时仍可能中断解读，清单会接受错市场后缀

以命令支持的 `SH600519` 取数，只让行情源失败。财报和资料均回 `symbol=600519`，行情错误回 `symbol=SH600519`，清单返回 `consistent=true`。skill 在部分失败分支前要求三个返回值与请求一致，没有说明按规范化证券身份核对，也没区分成功回包身份和错误回显。按字段比对会判成不一致并停止，用户可能因行情源故障失去已经取得的财报。 [命令支持格式](../commands/earnings.md#L8-L15) · [错误回显](../gateway/yanzhi_gateway/server.py#L161-L190) · [身份硬规则](../skills/earnings-review/SKILL.md#L37-L41) · [部分失败分支](../skills/earnings-review/SKILL.md#L57-L68)

在同一运行中，以 `600519.SH` 成功取财报和资料，再以 `600519.SZ` 请求行情并得到 `SYMBOL_ERROR`。用 `600519.SH` 查询清单仍得到 `consistent=true`、`problems=[]`。解析失败时按点号截取裸码抹掉了无效的市场后缀，错市场调用被计入同一证券的复现证据。 [证券标识比较](../gateway/yanzhi_gateway/server.py#L46-L51) · [清单归属检查](../gateway/yanzhi_gateway/server.py#L285-L304)
