# 第四轮金融数据复核

## (1) P0

**还有 P0-1。** 新浪财报回包没有可核验的证券身份，网关直接写入请求代码。离线复现了无身份的 EPS 99 被当作 600519 的回退财报，以及无身份的匹配值被计入双源证据。同一身份问题也能经旧版东财缓存延续。合成旧版 `v1` 缓存后，MCP 直接命中并返回修复前可写入的 EPS 99。 [第三轮报告](round3-data.md) · [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L151) · [本机 AkShare 解析器](../.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py#L282) · [多源财报](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [缓存版本与校验](../gateway/yanzhi_gateway/server.py#L30)

## (2) 指定复核项

- **东财财报空身份行已剔除。** 新回包中的 `SECUCODE=None` 在提取前过滤，复现中仅保留正确代码的半年报 EPS 2.1。空串和纯空白字符串会触发整批拒收。 [东财适配器](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L145)
- **Tushare `daily_basic` 同日约束成立。** 首个通过证券身份校验的候选行必须与收盘日的 `trade_date` 完全相同才会附加估值等字段。首行异日或日期缺失时字段留空，即使后面还有同日行。 [Tushare 适配器](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L72)
- **新浪回退列已修，显式停牌被拒绝。** 摊薄 EPS 和普通 ROE 从实际列名取值，分别输出为 `eps_diluted` 和 `roe_simple`。状态 `03` 和其他非空非 `00` 值会拒绝，状态缺失或为空时仍可返回 `intraday`。 [回退列](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L207) · [行情状态](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L93)
- **时点未知仅部分降级。** 一侧只有日期或两侧都缺时点时，一致结果降为 `partial` 并附 `time_note`，HTML 的价格标记变灰，多源继续尝试下一源。字段仍计入 `checked`，数值差异仍可产生 `conflict` 并提前结束多源核对。 [比较器](../gateway/yanzhi_gateway/crosscheck.py#L140) · [多源行情](../gateway/yanzhi_gateway/adapters/multi.py#L77) · [价格标记](../gateway/yanzhi_gateway/report.py#L421)
- **Flow 5 秒规则只对可计算时差的回包成立。** 同日且两侧有可解析时点时，恰好 5 秒仍比较成交量、成交额和换手率，5.001 秒及 30 秒均跳过这三项，超过默认 300 秒跳过整组。任一侧时点未知时仍可比较这三项并触发冲突。 [比较器](../gateway/yanzhi_gateway/crosscheck.py#L140)

现有 47 个测试通过，上述边界使用受控回包和临时缓存离线验证。
