# 第一轮对抗与故障模式审查

**结论：P0 0 项，P1 13 项，P2 6 项。** 优先修复证券身份绑定、行情时间与交易状态校验、跨源涨跌幅校验和缓存防回退。默认行情链路能把错误标的、旧价或互相矛盾的涨跌幅包装成带来源、时间和摘要的正常结果。

P0 指无需特殊前提即可大范围静默误报或导致不可逆动作。本轮未确认此类路径。P1 指可静默误报、给出失真的校验结论，或存在有条件的信任边界问题。P2 指用户通常能看到失败或异常，但服务、演示或复现行为仍会误导。

离线验证使用仓库现有的 Python 3.13、MCP 2.3.0、本地 stdio、临时 SQLite 和内存数据。现有 36 个测试全部通过。下文标明离线复现或静态判断。重定向与提示注入检查限于代码和数据流。

## P0

无已确认项。

## P1

### P1-01 证券身份未绑定，错误标的可挂在请求代码下

- **位置** [utils.py:13–26](../gateway/yanzhi_gateway/utils.py#L13-L26)、[tencent_adapter.py:21–36](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L21-L36)、[tencent_adapter.py:53–71](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L53-L71)、[sina_adapter.py:40–59](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L40-L59)。
- **触发（离线复现）** 带市场的请求进入归一化后丢失市场，`000001.SH` 与 `000001.SZ` 得到相同键。腾讯响应内的代码与请求不符时，已定义的 `I_CODE` 无人校验。新浪也未绑定响应变量名中的市场和代码。
- **用户实际看到** MCP 的 `data.symbol` 与溯源仍写请求的代码，HTML 标题显示返回名称和请求代码，配上另一标的的正常价格。上游拿错证券会污染缓存，后续命中继续返回同一结果。
- **修法** 保留并校验交易所，使用市场和代码组成的规范身份。对照响应变量名和响应代码，禁止以请求代码给未经验证的数据署名。对身份不一致返回可继续故障转移的源错误。

### P1-02 抓取日期冒充行情日期，历史价格可以显示为今日

- **位置** [akshare_adapter.py:41–81](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L41-L81)、[tencent_adapter.py:112–117](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L112-L117)、[sina_adapter.py:72–78](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L72-L78)、[tushare_adapter.py:41–95](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L41-L95)、[report.py:259–263](../gateway/yanzhi_gateway/report.py#L259-L263)。
- **触发（离线复现及静态检查）** 腾讯时间为空或格式不符时填本机今天。新浪两项时间为空但末尾仍有状态字段时返回 `T+08:00`。AKShare 一律写当前北京时间日期，周末、节假日或源回放旧行情时也如此。Tushare 取最近 30 天最后一根日线，返回交易日，却未标明报价种类。
- **用户实际看到** 腾讯旧价可带今天的「数据时间」，新浪可能显示 `T+08:00` 而无异常标记。AKShare 刚抓取的旧快照可显示为今天的「最新价」。Tushare 会把上次收盘值放在同一个「最新价」位置，日期虽可见，但没有收盘价标签。
- **修法** 分开记录源观测时间、交易日、抓取时间和时间精度。缺失或非法的源时间标记未知，照交易会话判定历史价和有效期。报告与 MCP 明确区分盘中价、收盘价、最后可用价和未知时点。

### P1-03 无价格的主源占住结果，停牌与真正的零成交混在一起

- **位置** [akshare_adapter.py:48–81](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L48-L81)、[tushare_adapter.py:68–95](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L68-L95)、[tencent_adapter.py:53–85](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L53-L85)、[sina_adapter.py:40–71](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L40-L71)、[multi.py:22–59](../gateway/yanzhi_gateway/adapters/multi.py#L22-L59)、[report.py:194–216](../gateway/yanzhi_gateway/report.py#L194-L216)。
- **触发（离线复现）** 让 AKShare 的目标行价格为空串、非数字或零，备用源仍有价格。AKShare 依然成功，备用源只作核对。腾讯和新浪拒绝零价和过短的报文。价格为正且成交量为零时仍正常返回，代码未区分停牌、尚未成交和普通交易。
- **用户实际看到** MCP 正常返回 `price: null` 或 `0`，报告大字显示「—」或「0.00」，没有降级说明。备用源可给有效价格，但不会填到主报价。停牌携带最后价时，页面仍可显示「最新价」，显示成交额为零，且行情表没有成交量或交易状态行。
- **修法** 明确必填价格与可选字段的验证规则。无可交易价格时使用明确状态和原始原因；有经验证的备用报价时切换并标注降级。保留真实零量，将停牌、尚未成交、缺失和异常独立编码。

### P1-04 相反的涨跌幅可与「两源一致」同时显示

- **位置** [crosscheck.py:11–29](../gateway/yanzhi_gateway/crosscheck.py#L11-L29)、[crosscheck.py:113–177](../gateway/yanzhi_gateway/crosscheck.py#L113-L177)、[multi.py:38–59](../gateway/yanzhi_gateway/adapters/multi.py#L38-L59)、[report.py:259–273](../gateway/yanzhi_gateway/report.py#L259-L273)。
- **触发（离线复现）** 两源价格都是 100，主源涨跌幅 −9.99%，次源 +9.99%，主源只有日期而次源有当日的具体时刻。比较只切日期前缀，字段集合没有 `change_pct`，且多源在首个取得响应的次级源后停止核对。
- **用户实际看到** 报告高亮显示「-9.99%」并同时显示「两源一致」「1 个字段两源一致」。接近涨跌停时，方向本身就可能被误读。若当日第一备用源时间不可比，后续可比源也不会补上。
- **修法** 只比较同一标的、交易会话及允许时差内的报价。对 `change_pct` 校验两源并校对与昨收的关系，对缺少时间精度的比较降级。输出逐字段覆盖状态，并继续寻找可比的次级源。涨跌停用权威状态或经过验证的规则字段表达。

### P1-05 数值缩放、字段关系和估值口径缺少端到端约束

- **位置** [utils.py:41–51](../gateway/yanzhi_gateway/utils.py#L41-L51)、[tencent_adapter.py:64–109](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L64-L109)、[sina_adapter.py:146–149](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L146-L149)、[akshare_adapter.py:52–81](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L52-L81)、[tushare_adapter.py:68–95](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L68-L95)、[report.py:82–110](../gateway/yanzhi_gateway/report.py#L82-L110)、[report.py:204–216](../gateway/yanzhi_gateway/report.py#L204-L216)。
- **触发（离线复现及静态检查）** 腾讯接受有限负价、极大有限数和高低价倒置。极大型市值经单位缩放成为无穷，比较公式遇到无穷与有限数时得到 NaN 并落到「一致」。成交额/成交量映射错位但仍是合法数值时，没有均价或量额关系校验。AKShare 直接透传成交量且未给字段单位，不能据本仓库独立确认与其他源的「股」同口径。Tushare 将 `pe_ttm` 写入 `pe_dynamic`。
- **用户实际看到** 离线样例显示负价、反转的最高/最低价和「inf 亿」。同一非有限数在 MCP stdio 上是成功结果，结构化市值是 `null`，文本块含 `Infinity`。量额错位或单位漂移可显示成带「万」「亿」的普通成交额。Tushare 的 TTM PE 在报告被标为「市盈率(动)」。微小负涨跌幅还会显示为「-0.00%」。
- **修法** 按源和字段声明原始单位及规范单位，缩放和派生计算后再次验证有限性及范围。对负价格、负量额、倒置 OHLC、量额矛盾和异常隐含均价给出字段级状态。保留可为负的利润、变化量与适用的估值指标。给 TTM 单独字段与标签，序列化时拒绝非有限值。

### P1-06 多源配置共享缓存命名空间

- **位置** [server.py:25–43](../gateway/yanzhi_gateway/server.py#L25-L43)、[server.py:125–139](../gateway/yanzhi_gateway/server.py#L125-L139)、[multi.py:14–20](../gateway/yanzhi_gateway/adapters/multi.py#L14-L20)、[registry.py:50–63](../gateway/yanzhi_gateway/registry.py#L50-L63)、[cache.py:13–17](../gateway/yanzhi_gateway/cache.py#L13-L17)。
- **触发（离线复现）** 两种源组合使用同一缓存文件，前一组合填充 `multi` 的 key，后一组合在 TTL 内读取。默认配置中 MCP 与 CLI 共享文件，增加 Tushare 或变更源配置时仍使用 `multi` 名称。单源 `tencent`、`fixture` 等名称已有隔离，财报 `p<n>` 也按归一化后的 N 分键。现有工具没有 `as_of` 参数，最新行情快照按同一个 key 存取。
- **用户实际看到** 离线第二套配置原本可报 102，但仍返回前一组合的 101 和前一组合的校验结果。HTML 只提示命中缓存，来源可能是当前配置已经移除的提供方。财报配置差异可延续 6 小时，公司信息可延续 24 小时。
- **修法** 缓存身份包含规范证券、数据种类、查询参数、适配器配置指纹、字段口径及 schema 版本。历史时点查询若引入，应把请求时点纳入 key。最新快照仍以稳定 key 存储，依据观测时间判断可否重用和覆盖。

### P1-07 过期兜底无上限，报告遗漏非行情过期状态

- **位置** [cache.py:40–62](../gateway/yanzhi_gateway/cache.py#L40-L62)、[server.py:38–85](../gateway/yanzhi_gateway/server.py#L38-L85)、[report.py:180–202](../gateway/yanzhi_gateway/report.py#L180-L202)、[report.py:224–244](../gateway/yanzhi_gateway/report.py#L224-L244)、[stock-snapshot SKILL.md:10–17](../skills/stock-snapshot/SKILL.md#L10-L17)。
- **触发（离线复现）** 由过期条目兜底，或源重新返回一份很旧的报价。TTL 按写入时刻计算，没有依据 `as_of` 校验。过期兜底无最长年龄，返回时又将 `fetched_at` 写成当前时间。报告只为行情读取 `degraded` 与原因。对话规则将所有降级一律描述成演示数据。
- **用户实际看到** 旧行情兜底在 HTML 有明确降级提示，MCP 也保留历史 `as_of`，但 `fetched_at` 看起来是刚抓取。财报或公司资料过期时，HTML 仍排成正常表格，出处至多显示「缓存 是」，源失败原因不可见。刚抓到的旧源数据可以连降级标记都没有。
- **修法** 保存原始取得时刻，把本次提供时刻放进独立字段。按数据种类和交易时段设置过期阈值及兜底硬上限。每个区块显示年龄、陈旧原因及可用性；对话按真实情况区分示例、历史快照和实时备源。

### P1-08 缓存内容没有读取校验，复现哈希不能证明来源可信

- **位置** [cache.py:20–35](../gateway/yanzhi_gateway/cache.py#L20-L35)、[cache.py:40–74](../gateway/yanzhi_gateway/cache.py#L40-L74)、[server.py:73–87](../gateway/yanzhi_gateway/server.py#L73-L87)、[provenance.py:46–58](../gateway/yanzhi_gateway/provenance.py#L46-L58)。
- **触发（静态判断）** 共享缓存文件由另一写入者修改，或遗留旧版或损坏的行。读取只反序列化 JSON，未核对数据形状、证券身份、可信来源和时间。TTL 为负值或写入时钟在未来时，也可能持续命中。
- **用户实际看到** 字段形状仍合法时，成交额、价格或来源文字可正常出现在工具和报告里，附一个为当前内容新算出的摘要。非法 JSON 或缺少必需键则会转成难辨识的工具崩溃或报告失败，无法自动重新加载源。
- **修法** 缓存读取时验证 schema、键与身份、时间区间、单位和字段状态。坏条目隔离后重新抓取。限制缓存文件写权限和共享范围。有独立可信校验需求时，将认证材料置于缓存文件的写入边界之外。界面称现有哈希为内容指纹。

### P1-09 并发同键更新允许旧观测覆盖新观测

- **位置** [server.py:35–71](../gateway/yanzhi_gateway/server.py#L35-L71)、[cache.py:64–76](../gateway/yanzhi_gateway/cache.py#L64-L76)、[report.py:153–168](../gateway/yanzhi_gateway/report.py#L153-L168)。
- **触发（离线复现）** 两个调用同时未命中同一 key。14:00 的 100 先写完，随后 13:50 的 90 写入。SQLite 完整提交了两次更新，最后一次 `INSERT OR REPLACE` 不比较观测时刻。报告进程和 MCP 使用相同缓存配置时同样成立。
- **用户实际看到** 首个结果为 100，稍后请求及共享报告读出 90，被标成刚写入的缓存，没有数据倒退警告。慢请求还会给旧观测重置 TTL。
- **修法** 以可信 `as_of` 或提供方版本为条件原子更新，明确处理时间相同以及时间未知的顺序。进程内合并同键并发加载。读取、刷新和向客户端返回时统一应用同一版本策略。

### P1-10 财报比较会把不同定义和未覆盖期算入成功叙述

- **位置** [crosscheck.py:32–110](../gateway/yanzhi_gateway/crosscheck.py#L32-L110)、[sina_adapter.py:107–143](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L107-L143)、[tushare_adapter.py:141–172](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L141-L172)、[report.py:268–269](../gateway/yanzhi_gateway/report.py#L268-L269)。
- **触发（离线复现及静态检查）** 仅最近一期的「净利润」与另一源「归母净利润」数值相等，主源还有次源缺失的一期。子串按输入顺序取第一个匹配，只比较非空交集。新浪可用摊薄 EPS 回退并放进「基本每股收益」；Tushare 重复财报期还可在构造字典时覆盖其中一版。
- **用户实际看到** 财报卡片显示「两源一致」「1 个字段两源一致」，同时列出未经核对的更早财报期。含少数股东损益的利润可被当成与归母口径相同，摊薄 EPS 可以带着基本 EPS 的标签。
- **修法** 以确切指标 ID、度量单位、合并范围、累计/单季口径及修订版为匹配条件。逐指标逐期报告覆盖率，缺项显示为部分核对。保留 EPS 的真实口径，重复报告期按明确披露或修订时间选版。

### P1-11 不受信的行情和报错文字进入模型上下文

- **位置** [akshare_adapter.py:93–108](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L93-L108)、[cninfo_adapter.py:25–43](../gateway/yanzhi_gateway/adapters/cninfo_adapter.py#L25-L43)、[server.py:44–56](../gateway/yanzhi_gateway/server.py#L44-L56)、[server.py:91–96](../gateway/yanzhi_gateway/server.py#L91-L96)、[stock-snapshot SKILL.md:24–54](../skills/stock-snapshot/SKILL.md#L24-L54)、[report.py:78–79](../gateway/yanzhi_gateway/report.py#L78-L79)、[report.py:224–232](../gateway/yanzhi_gateway/report.py#L224-L232)、[report.py:250–258](../gateway/yanzhi_gateway/report.py#L250-L258)。
- **触发（静态判断，HTML 转义经离线验证）** 上游名称、行业、指标标签或异常详情携带超长、多行或类似指令的文字。工具响应将原始文本交给客户端，技能又把其中的字段纳入标题和 Markdown。普通 HTML 名称和行业在内置报告中会被实体转义。当前没有新闻或公告正文工具。
- **用户实际看到** 网页显示标签的字面文本，对话却可能把来源文本误排成正文或误当任务指示，取决于宿主。未验证模型遵循外部文字或改写数字。将来若引入正文，原始文本影响面会扩大。
- **修法** 名称和行业限制长度、规范换行和控制字符。错误使用可信枚举和简短消息，原文留诊断日志。把上游文字显式当作带来源的引用数据，Markdown 与 HTML 分别做上下文转义。未来新闻与公告只给模型所需摘录，输出数值与结构化凭据核对，正文内容不参与决定工具权限。

### P1-12 自动重定向可越过行情域的出站边界

- **位置** [tencent_adapter.py:43–51](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L43-L51)、[sina_adapter.py:30–38](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L30-L38)。默认行为依据机器上 CPython 3.13 标准库的 `urllib.request.HTTPRedirectHandler`。
- **触发（静态判断）** 初始 URL 固定。若可信上游或其代理异常返回指向非预期网络的重定向，默认 opener 跟随可接受的跳转，应用未检查目标主机、解析地址或最终 URL。仅输入股票代码无法选择请求主机。
- **用户实际看到** 跳转失败时只看到行情源失败、备用行情或过期兜底。若跳转后内容仍被解析成行情，溯源还显示硬编码的腾讯或新浪端点。未做网络跳转验证。
- **修法** 默认禁止跨域重定向；如确需跳转，对每跳实施 HTTPS/域名允许列表、实际连接地址约束和可信出站代理策略。阻断私有、环回及其他不应访问的网络，对最终来源独立审计。

### P1-13 业务失败在 MCP 协议上仍是成功

- **位置** [server.py:91–139](../gateway/yanzhi_gateway/server.py#L91-L139)、[provenance.py:77–88](../gateway/yanzhi_gateway/provenance.py#L77-L88)。
- **触发（真实本地 stdio 复现）** 使用无效股票代码，或所有适用源失败且无可用缓存。工具正常返回 `error/symbol/hint` 字典。在 MCP 2.3.0 客户端中，调用解码为 `isError=false`，结构化结果无 `data`，运行清单记录数为 0。
- **用户实际看到** 只按 `isError` 判断的宿主会把调用显示为成功，继而空表、跳过数据或触发自己的默认值逻辑。会检查应用字段的客户端可以显示错误。未观察到客户端实际补造数字。
- **修法** 用 MCP 工具执行错误 `isError=true` 或 SDK 的 `ToolError` 表达预期失败，保留稳定错误码和安全消息。成功响应使用明确的 `data + provenance` 架构。报告用独立内部取数接口保留明确的失败状态。

## P2

### P2-01 畸形日期和结构异常可绕过故障转移

- **位置** [tencent_adapter.py:53–66](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L53-L66)、[tencent_adapter.py:112–117](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L112-L117)、[sina_adapter.py:30–49](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L30-L49)、[akshare_adapter.py:43–50](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L43-L50)、[multi.py:27–49](../gateway/yanzhi_gateway/adapters/multi.py#L27-L49)。
- **触发（离线复现及静态检查）** 腾讯时间字段形状正确但日期越界，`strptime` 抛出的 `ValueError` 超出 `AdapterError` 边界，即便腾讯只作次级核对也会打断调用。AKShare 缺「代码」列时同类问题。新浪和腾讯对过短字段返回源错误，带原始换行的名称可导致整条记录无法匹配，GBK 错字则可变成替换字符继续返回。
- **用户实际看到** 主源已经有报价，仍可能遇到 MCP 执行失败、CLI 回溯或无报告。无法解码的名称单独出现时，可能只见「�」并无数据质量提示。
- **修法** 在适配器边界校验结构、身份、时间及字符集，将预期解码和模式变化归为 `AdapterError`。次级核对失败应保留已验证的主结果，并标明核对失败。坏名称标记缺失或使用经验证的参考名称。

### P2-02 响应预算缺失，慢源可拖延已取得的数据

- **位置** [tencent_adapter.py:43–51](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L43-L51)、[sina_adapter.py:30–38](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L30-L38)、[multi.py:27–59](../gateway/yanzhi_gateway/adapters/multi.py#L27-L59)、[report.py:153–168](../gateway/yanzhi_gateway/report.py#L153-L168)。
- **触发（DNS 离线模拟，其余为静态判断）** 两个 urllib 适配器整包 `read()`，未设字节上限。10 秒套接字超时不是读取完整响应的硬期限，也不约束系统 DNS 完成时间。多源顺序等待，备用源可在故障转移过程和交叉校验阶段各调用一次。模拟 DNS 失败在两个适配器都转换成 `AdapterError`。
- **用户实际看到** 超大响应可能导致进程耗尽内存，连续慢读或缓慢解析可让调用等很久，已有主报价也要等校验结束。DNS 明确失败时看到备用源、带标记的过期行情或工具错误，取决于数据可用性。
- **修法** 限制读入字节并分块读取，设置包含 DNS、连接、读取和校验的端到端截止时间。为次级核对留有限预算，复用单次调用中已知的失败结果。用可识别原因呈现超时和校验缺失。

### P2-03 SQLite 锁争用可丢弃已成功取到的行情

- **位置** [cache.py:20–38](../gateway/yanzhi_gateway/cache.py#L20-L38)、[cache.py:64–76](../gateway/yanzhi_gateway/cache.py#L64-L76)、[server.py:58–71](../gateway/yanzhi_gateway/server.py#L58-L71)、[report.py:153–161](../gateway/yanzhi_gateway/report.py#L153-L161)、[stock.md:10–13](../commands/stock.md#L10-L13)。
- **触发（离线复现）** 临时数据库由独立写事务占用，MCP 并发请求行情和公司资料，两次均到达写缓存步骤。正常情况下 SQLite 会串行化短事务，持锁超过约 5 秒时连接抛 `OperationalError`。报告使用同一个写路径。
- **用户实际看到** 两个 MCP 调用均标成 `isError=true`，清单为 0 条。报告取到了有效 fixture 行情仍在约 5 秒后中止，未生成页面。锁释放后取数恢复。
- **修法** 让已验证的源结果在可识别的缓存写失败时照常返回，附缓存故障状态。确保短事务、确定地关闭连接、设置有限重试和跨进程锁测试。根据部署条件评估 WAL，仍需单独处理写者互斥。

### P2-04 全局运行清单互相串扰，摘要受完成顺序影响

- **位置** [server.py:19–23](../gateway/yanzhi_gateway/server.py#L19-L23)、[server.py:86–87](../gateway/yanzhi_gateway/server.py#L86-L87)、[server.py:142–152](../gateway/yanzhi_gateway/server.py#L142-L152)、[provenance.py:71–113](../gateway/yanzhi_gateway/provenance.py#L71-L113)、[stock.md:10–13](../commands/stock.md#L10-L13)。
- **触发（顺序差异离线复现，串扰为静态判断）** 同一组底层调用反向完成便产生不同摘要。两次速览交错使用同一服务时，后一次 reset 会清除先前记录，之后的成功调用仍写入同一清单。财报记录也只带 symbol，漏掉 periods。
- **用户实际看到** 两次使用同样数据的速览可能给出不同摘要。交错分析的摘要及条目可能包含别的标的或遗漏当前调用，与画面中的数字看似关联却不能复跑。
- **修法** 按运行 ID 隔离清单，记录规范后的完整参数、调用状态和版本。生成摘要时对确定的快照使用稳定顺序，保留单独的实际完成顺序供诊断。

### P2-05 演示成交量量纲不自洽，显式 fixture 报告缺少醒目提示

- **位置** [600519.json:2–20](../gateway/fixtures/600519.json#L2-L20)、[fixture.py:29–38](../gateway/yanzhi_gateway/adapters/fixture.py#L29-L38)、[registry.py:16–17](../gateway/yanzhi_gateway/registry.py#L16-L17)、[report.py:194–216](../gateway/yanzhi_gateway/report.py#L194-L216)。
- **触发（离线复现）** 用显式 fixture 生成演示。成交额 4,621,000,000 除以输出量 31,245，隐含均价为 147,895.66，高于当日最高 1,492.80 近百倍。若 31,245 的原意是手，先乘 100 后均价约 1,478.96。
- **用户实际看到** MCP 下游按其他行情统一口径「股」解释时，演示成交量会小约百倍。HTML 不显示成交量，显示「最新价 1,480.50」和来源 fixture，但显式 fixture 的报告没有演示横幅。自动缺依赖时选 fixture 的路径已有降级标记。
- **修法** 先确认原始量纲，统一 fixture 的单位和合理性校验。任何 fixture 来源均在 HTML 和 MCP 明示演示状态，给成交量写入单位字段。

### P2-06 报告失败页仍以成功退出，部分失败原因不展示

- **位置** [report.py:171–184](../gateway/yanzhi_gateway/report.py#L171-L184)、[report.py:305–309](../gateway/yanzhi_gateway/report.py#L305-L309)、[report.py:358–393](../gateway/yanzhi_gateway/report.py#L358-L393)、[report.md:14–21](../commands/report.md#L14-L21)。
- **触发（离线复现及静态检查）** 用无效股票代码生成 HTML，行情错误转成「数据获取失败」页，CLI 仍输出路径与摘要并返回 0。若只有公司资料或财报错误，报表将它们变成空数据而不展示原始失败状态。
- **用户实际看到** 命令宿主可能发回一个看似已完成、可分享的报告链接，打开才见到失败页。部分错误时，页面显示占位符或「暂无可用财报数据」，用户无法区分源请求失败和确实无资料。
- **修法** CLI 用失败退出码区分主报价不可用，可选择保留诊断页。部分成功报告按区块展示明确的缺失原因与安全错误码，宿主依据机器可读状态汇报。
