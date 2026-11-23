# 第四轮对抗复核

## 1. P0

**未发现 P0。** 沿用第三轮分级，本轮没有复现无需特殊前提即可造成大范围静默误报或不可逆动作的路径。全程离线，项目虚拟环境中的 47 项现有测试通过，并用合成回包、临时 SQLite、并发网关调用和 HTML 解析器复核下列结论。

## 2. 七项判定

| 项目 | 判定 | 证据 |
| --- | --- | --- |
| 错误证券 | 部分挡住 | 显式错市场和腾讯、新浪的错代码回包会拒绝。东财行情按六位代码绑定，未核验回包市场。东财、巨潮公司资料缺代码时仍会把其他公司的名称归给请求证券，新浪财报也会挂接无独立身份的表格。 [证券解析](../gateway/yanzhi_gateway/utils.py#L71-L87) · [东财行情与公司资料](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L48-L115) · [巨潮](../gateway/yanzhi_gateway/adapters/cninfo_adapter.py#L25-L37) · [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L151-L188) |
| 空身份行 | 部分挡住 | 东财财报和 Tushare 已剔除 `SECUCODE`／`ts_code` 为 null 的行。混入日期更新的空身份行未抢占 EPS 或收盘价，Tushare 收入表也只采用有身份的行。公司资料和新浪财报仍可采纳无身份数据，同键缓存缺 `data.symbol` 也实测命中。 [东财筛行](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L143-L156) · [Tushare 筛行](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L261-L271) · [缓存校验](../gateway/yanzhi_gateway/server.py#L46-L53) |
| 停牌 | 部分挡住 | 新浪正价且状态为 `03` 时已拒绝，缺状态仍可通过。默认路线的东财正价、零量额样本即使带停牌标记，新浪同时返回 `03`，报告仍把东财报价标为「最新价」。 [新浪状态](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L93-L107) · [东财报价](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L48-L81) · [报告价签](../gateway/yanzhi_gateway/report.py#L305-L311) |
| 负价 | 原反例已挡，仍有缺口 | 腾讯、新浪、东财的负最新价和 Tushare 的负收盘价都被拒绝。Tushare 仍可返回负开盘价和负最低价，缓存中的 `price=-10` 仍可命中并渲染。 [Tushare 日线](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L63-L98) · [缓存校验](../gateway/yanzhi_gateway/server.py#L46-L53) · [报告数值](../gateway/yanzhi_gateway/report.py#L462-L488) |
| 时点未知 | 部分挡住 | 双空时点及日期对盘中时点的等价样本均降为 `partial`，徽标提示「时点未知」，有已知主源时点时可继续找可比次源。价格仍进入 `checked`，报告仍计为「一致」。东财仍填抓取当天，Tushare 的 `20261399` 仍能输出为 `2026-13-99`。 [校验](../gateway/yanzhi_gateway/crosscheck.py#L140-L215) · [续找次源](../gateway/yanzhi_gateway/adapters/multi.py#L68-L87) · [报告摘要](../gateway/yanzhi_gateway/report.py#L200-L208) · [东财时点](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L77-L82) · [Tushare 日期](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L63-L67) |
| 缓存旧覆盖 | 未挡住 | 同键双请求均未命中，先让 14:00／100 写入，再放行 13:50／90。后完成请求返回 90，下一次命中也回退到 13:50／90。SQLite 写入条件仍比较 `created_at`。 [网关写入](../gateway/yanzhi_gateway/server.py#L100-L113) · [SQLite 更新条件](../gateway/yanzhi_gateway/cache.py#L67-L84) |
| 报告注入 | 已知 HTML 结构注入已挡住，诊断泄露仍在 | 新浪拒绝带标签的日期。公司名、校验原因和上游错误中的惰性标签在普通页和失败页都作为文本显示。合成错误 `Authorization: Bearer DEMO_ONLY_R4` 的值仍进入诊断页。模型对第三方文本的行为未测。 [新浪日期](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L124-L134) · [校验原因转义](../gateway/yanzhi_gateway/report.py#L200-L215) · [失败页](../gateway/yanzhi_gateway/report.py#L685-L702) · [错误脱敏](../gateway/yanzhi_gateway/utils.py#L114-L128) |
