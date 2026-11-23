# 第三轮对抗复核

**确认 10 项 P1，未确认 P0。** 全程离线。使用本地 47 项测试、合成源回包、临时 SQLite 和报告渲染复核。上游实际发生频率和模型对第三方文字的行为未测。第二轮的比较范围及严重度沿用。

## 第二轮逐项判定

| 第二轮 | 判定 | 证据 |
| --- | --- | --- |
| R2-01 时点与畸形回包 | PARTIAL | R3-01 |
| R2-02 证券身份 | PARTIAL | R3-02 |
| R2-03 观测过期与停牌 | PARTIAL | R3-03 |
| R2-04 数值与单位 | PARTIAL | R3-04 |
| R2-05 缓存身份与结构 | PARTIAL | R3-05 |
| R2-06 并发旧值覆盖 | STILL BROKEN | R3-06 |
| R2-07 财报口径与覆盖 | PARTIAL | R3-07 |
| R2-08 可分享 HTML 注入 | FIXED | 新浪非法日期被拒绝，校验原因在报告的两个插入点均按文本转义。 |
| R2-09 诊断脱敏与不可信文字 | STILL BROKEN | R3-08 |
| R2-10 运行清单串扰 | STILL BROKEN | R3-09 |
| R2-11 工具及报告成功状态 | PARTIAL | R3-10 |

## 剩余 P1

### R3-01 时间未知时，报告仍显示「价格已核对」，畸形次源仍能打断报价

- **离线复现。** 同价的仅日期与盘中时点、以及两边时点都空的报价，走多源、网关和报告后都显示绿色「价格已核对」。仅日期将总体状态降为 `partial`，但 `checked` 仍包含 `price`。两个空时点、其他字段也完全一致时直接返回 `ok`。技能又把 `partial` 的已比较项表述为「一致」。只到时点不明的次源时，多源还会提前停止寻找后续可比源。
- 腾讯空时点和越界的 14 位时点均已保留为空，坏时点不再回填当天或抛出异常。东财的 `df["代码"]` 位于 SDK 异常捕获之外，缺列回包抛 `KeyError`，即使有可用腾讯报价也无法完成取数。财报有同类必需列访问。
- **修复方向。** 未知时点不计入盘中价格覆盖，继续寻找可比源。适配器将必需列及必需日期的解析失败转换为 `AdapterError`。 [crosscheck.py](../gateway/yanzhi_gateway/crosscheck.py#L109-L205) · [multi.py](../gateway/yanzhi_gateway/adapters/multi.py#L43-L91) · [report.py](../gateway/yanzhi_gateway/report.py#L421-L430) · [akshare_adapter.py](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L39-L52)

### R3-02 有行情和财报仍可被归给未经证实的证券

- **离线复核。** 腾讯检查变量市场、代码及内部代码，新浪直连行情检查变量市场、代码。显式错交易所和常见指数 `000001.SH`、`399001.SZ` 会拒绝。无市场的 `000001` 按深市股票解释。东财行情按代码匹配，但本机 AKShare 的行情表未保留上游市场字段。东财公司资料或巨潮公司资料缺身份值时可以接受其他公司的名称并赋予请求代码。
- 东财财报在一行 `SECUCODE` 正确、另一行为空时让两行都通过，合成的空身份行若日期最新可成为 1 期请求的唯一 EPS。Tushare 日线已拒绝缺失或不符的 `ts_code`，但 `daily_basic` 仍收下无代码、错交易日的 21 倍 TTM，`income` 仍收下无代码的收入。财务指标对非空代码做集合校验，同样放行混入的空身份行。新浪 SDK 财务指标表不携带证券身份，适配器直接归到请求代码，作为次源时会给主表提供未经证实的比对证据。
- **修复方向。** 每条实际使用的行必须拥有可验证的市场、代码及适用的交易日或报告期。无身份的可选补充数据应舍弃，并记录覆盖缺口。 [utils.py](../gateway/yanzhi_gateway/utils.py#L33-L87) · [akshare_adapter.py](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L44-L80) · [akshare_adapter.py](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L98-L186) · [cninfo_adapter.py](../gateway/yanzhi_gateway/adapters/cninfo_adapter.py#L22-L35) · [sina_adapter.py](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L145-L229) · [tushare_adapter.py](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L59-L109) · [tushare_adapter.py](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L162-L237)

### R3-03 旧观测仍能显示为最新价，正价停牌状态丢失

- **离线复现。** 新浪回包同时带正价格、零量额和状态槽 `03`，网关保留价格但丢弃状态，报告显示「最新价」。东财盘面没有源时点，仍用抓取当天填 `as_of`。将 2025 年观测写入缓存、模拟在 90 秒后源失败，旧观测照常返回，降级显示的是缓存写入年龄。初次拿到该旧观测时也直接使用「最新价」。腾讯坏时间保留为空、真实降级与演示的技能文案分开，均已落实。
- **修复方向。** 独立记录抓取与源观测时间，保留源交易状态，按观测时点与市场会话给出最新、收盘或最后可用等相应标签和缓存边界。 [sina_adapter.py](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L95-L135) · [akshare_adapter.py](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L55-L83) · [server.py](../gateway/yanzhi_gateway/server.py#L69-L113) · [report.py](../gateway/yanzhi_gateway/report.py#L306-L343)

### R3-04 Tushare 仍显示非法价格，市值换算可产出无穷值

- 腾讯、新浪、东财的最新价负数及 `high < low` 已拒绝，东财成交量已换算成股，报告会显示腾讯 PE 口径待确认。Tushare 仍可返回 `close=-10, high=1, low=2`，HTML 会按「收盘价」和最高、最低展示。空价、零价和畸形交易日也未在日线适配器挡住。腾讯等源的 `_scale` 只检查乘法前的数值，`1e308` 的市值乘换算因子可生成无穷并渲染成 `inf 亿元`。
- **修复方向。** 在装配报价后统一验证有效正价、OHLC 和所有已换算字段的有限性，在匹配到 Tushare 日线后验证交易日。 [tushare_adapter.py](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L59-L111) · [tencent_adapter.py](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L127-L129) · [report.py](../gateway/yanzhi_gateway/report.py#L123-L141)

### R3-05 缓存仍跨配置串用，也可接受坏结构或让合法缓存失效

- 版本、源名顺序和环境令牌摘要已入键。同名实例的实际配置和类未入键，同一环境内两个显式构造不同令牌的 Tushare 实例以及同名其他类都得出相同指纹。
- 坏 JSON 可以回源，有明确错误 `data.symbol` 的行会拒绝。有效 JSON 下仍可命中缺证券代码、未配置的来源和非法时点的报价，并为请求证券生成溯源；缺 `endpoint` 的行通过前置校验后抛 `KeyError`，不回源；`p1` 键内放入四期数据仍原样返回。反向也有正常数据误判。服务给 Tushare 传 `600519.SH`，该源回填同样的带市场字符串，读取却要求 `600519`，所以正常 Tushare 结果连续调用不命中，也不能用于过期兜底。
- **修复方向。** 用适配器的实际配置身份分键，写入和读取统一采用规范证券身份。按工具、参数、源白名单、完整溯源及类型校验，异常行按未命中处理。 [server.py](../gateway/yanzhi_gateway/server.py#L33-L56) · [server.py](../gateway/yanzhi_gateway/server.py#L76-L131) · [cache.py](../gateway/yanzhi_gateway/cache.py#L91-L101) · [tushare_adapter.py](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L22-L26)

### R3-06 后完成的旧行情仍可覆盖新行情

- SQLite 新增的条件比较 `created_at`，该值在写缓存时取系统时钟。让两个请求同键未命中，14:00 的 100 先写入，13:50 的 90 后写入，旧行情更新 TTL 并成为下一次缓存命中的结果。即使旧写入被拒绝，当前请求也会直接返回自己构造的报价。
- **修复方向。** 比较可信观测时点或源版本，原子更新。落败请求读取胜出值，明确定义同一时点与未知观测的处理。 [cache.py](../gateway/yanzhi_gateway/cache.py#L67-L84) · [server.py](../gateway/yanzhi_gateway/server.py#L100-L131)

### R3-07 财报口径仍能被误判一致，新浪回退指标无声消失

- 定义字符串相同就比较数值。EPS 两边同为 1，一边单位元/股、累计，另一边分/股、单季，仍能得到 `ok`。实际源将定义字符串取自同一个常量表，即使新浪的报表范围只写「以源站为准」。同一报告期重复行仍没有可验证的披露版本选择。单侧空值已计为未覆盖，表注已改为「参与双源核对」。
- 新浪为摊薄 EPS 和普通 ROE 新增独立 ID 后，`_has_data` 却直接以 `eps_diluted`、`roe_simple` 查原始列。只返回「摊薄每股收益(元)」时，结果不含 EPS；原标签错用变成指标丢失。
- **修复方向。** 只有双方可验证的单位、报告范围、期间口径及版本兼容时才比较。回退映射需要独立的原始列名和发布 ID。 [crosscheck.py](../gateway/yanzhi_gateway/crosscheck.py#L208-L278) · [sina_adapter.py](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L39-L65) · [sina_adapter.py](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L189-L230)

### R3-08 可分享报告的错误详情仍可能暴露认证值

- 让模拟源抛出含 `Authorization: Bearer DEMO_ONLY_R3` 的错误。正则只替换 `Bearer`，测试标记仍进入用户可分享的全失败诊断页。影响前提是上游异常文本含认证值。报告与聊天仍会接收第三方文字，已有技能明确把它视为数据，未观察到模型被影响。第二轮日期触发的 HTML 结构注入已修。
- **修复方向。** 面向工具调用端和分享页的错误使用受控错误码及固定原因，去除来自上游的认证头及其完整值。 [utils.py](../gateway/yanzhi_gateway/utils.py#L114-L128) · [server.py](../gateway/yanzhi_gateway/server.py#L136-L145) · [report.py](../gateway/yanzhi_gateway/report.py#L681-L700)

### R3-09 并行速览仍共用一个运行清单

- A 重置并取得行情，B 重置后两次分析交错调用，B 的运行 ID 可同时包含 A、B 标的；A 的首次行情记录已被清除。MCP 工具及 HTML 的 `build_snapshot` 都调用同一全局清单。用户看到的数字和报告附带的审计摘要可能归到不同运行。
- **修复方向。** 读写清单及生成报告时均绑定调用所属的运行 ID。 [server.py](../gateway/yanzhi_gateway/server.py#L26-L29) · [server.py](../gateway/yanzhi_gateway/server.py#L130-L143) · [server.py](../gateway/yanzhi_gateway/server.py#L238-L248) · [report.py](../gateway/yanzhi_gateway/report.py#L218-L235) · [provenance.py](../gateway/yanzhi_gateway/provenance.py#L101-L115)

### R3-10 MCP 仍把明确业务失败标为工具成功

- 错市场和全源失败仍由工具返回带 `error_code` 的普通字典；只检查 `isError` 的宿主会把失败算为成功。财报全为空值现在会降级为缺失。全模块成功返回空内容时，诊断页仍不会逐项列出缺失模块。
- **修复方向。** 在 MCP 边界将明确失败映射为工具错误，保留结构化错误码及清单记录；诊断页列出空模块。 [server.py](../gateway/yanzhi_gateway/server.py#L136-L205) · [report.py](../gateway/yanzhi_gateway/report.py#L238-L270) · [report.py](../gateway/yanzhi_gateway/report.py#L681-L700)

腾讯和新浪的直连行情都在读入 `2,000,001` 字节时拒绝，第二轮的直连响应体上限仍有效。东财、巨潮、通过 SDK 的新浪财报和 Tushare 未套用该字节限制。对安装版本的静态检查显示东财默认行情仍拉取全市场分页，整条链路没有截止时间，故障转移后可重复查询失败源。未做慢响应实测，未将此单独计入 P1。
