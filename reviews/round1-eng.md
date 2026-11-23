# 研值 YanZhi POC 工程审查 · Round 1

审查范围为 `gateway/yanzhi_gateway/` 的 17 个 Python 文件、`gateway/tests/` 的 4 个测试文件、README 和规划文档。涉及调用与发行的结论另对照了插件 manifest、命令、skill、fixture、样例报告和已安装依赖的相关源码。复现使用离线 fixture、模拟接口响应和只读历史缓存。

## 验证结果

- 在 `gateway` 下设置 `PYTHONPATH=.`，运行指定的 `../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`。首次为 **28 passed, 8 errors**，8 项都在 `tmp_path` 初始化时收到 `WinError 5`，原因是默认的 `%TEMP%\pytest-of-huang` 无法访问。指定新的系统临时目录 `--basetemp` 后，**36 passed in 2.35s**。两次均禁用 Python 字节码写入，未安装依赖或联网。当前工具环境无法访问指定的 PowerShell 7 启动别名，命令由工具回退的 Windows PowerShell 启动。
- 使用已安装的 MCP 2.3.0 启动独立 stdio 子进程，注入 fixture 和内存 SQLite。重新验证了 `initialize`（协议 `2025-11-25`）、`tools/list` 和行情、资料、财报、manifest 调用。5 个工具的输入 schema 符合 Python 签名。三个数据工具均要求字符串 `symbol`，财报可选整数 `periods`，默认 4，两个 manifest 工具无必填参数。
- 读到的样例 HTML 和 SQLite 历史记录用于核对当时产物。Claude Code 与 Codex 的实际安装、线上接口最新可用性、Tushare 账户权限均未实测。

## P0 · 阻断

### P0-1 · 指定了错误交易所，仍返回相同数字代码的另一证券

- **位置** `gateway/yanzhi_gateway/utils.py:13`、`gateway/yanzhi_gateway/utils.py:29`、`gateway/yanzhi_gateway/server.py:35`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:22`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:68`。
- **问题与证据** 前后缀被剥离且不做一致性校验。离线调用 `get_quote("SZ600519")` 成功返回沪市 600519 的贵州茅台 fixture，`to_ts_code("000001.SH")` 返回 `000001.SZ`。这些输入和正确交易所共享缓存键。腾讯解析器另外读取了 payload 布局中的代码索引定义，却直接将请求代码写入结果，未检查响应代码。
- **影响** 工具能为用户指定的证券静默给出另一证券的数据，报告和内容哈希仍看似有效。
- **建议修法** 解析并保留规范的证券代码与交易所，拒绝前后缀矛盾及代码与市场不匹配的输入。校验具备证券标识的上游响应，并在确认身份后入缓存。

## P1 · 应修

### P1-1 · 默认财报链路实际由新浪的两个接口供数

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:118`、`gateway/yanzhi_gateway/registry.py:53`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:89`、`gateway/yanzhi_gateway/adapters/multi.py:125`、`README.md:18`、`README.md:100`。
- **问题与证据** 财报主源调用 `ak.stock_financial_abstract`。已安装的 AKShare 1.20.65 源码 `.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py:101` 明确标为新浪财经，实际请求 `quotes.sina.cn`。备用的 `stock_financial_analysis_indicator` 也来自新浪（同文件第 235 行起）。`.yanzhi/rep-live2.db` 的财报缓存把这组比较记为 `akshare` 对 `sina`。新浪接口出错时，两条财报路径可能同时受影响。该版本的 `stock_financial_abstract` 还固定构造 `paperCode=sh{symbol}`（依赖源码第 112 行），对深市和北交所输入发出的市场前缀与请求不符，线上响应未知。
- **影响** 双接口比较可以发现差异，但当前结果不足以证明两个独立供应商一致。真实上游和财报切换能力也被 README 错标。
- **建议修法** 分开记录 SDK、实际数据提供方和接口。默认财报使用支持正确市场的独立数据提供方，对同一提供方的接口比较明确标注覆盖范围。

### P1-2 · 财报别名会把不同口径或量纲当作同一指标

- **位置** `gateway/yanzhi_gateway/crosscheck.py:32`、`gateway/yanzhi_gateway/crosscheck.py:44`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:108`、`README.md:19`。
- **问题与证据** `_find_indicator` 按原始字典顺序做子串匹配。构造主源先列「每股营业收入」10、再列「营业收入」1000，次源也列「营业收入」1000，实测把每股的 10 与总额 1000 比为 99% 冲突。主源「毛利率」和次源「销售毛利率」均为 70 时仍报缺失。新浪按报告期从加权 EPS 回退到摊薄 EPS，ROE、每股净资产也分别回退到其他口径，返回同一标签。比较器同时将基本、摊薄和调整后 EPS 纳入一个别名组。
- **影响** 同一评估可误报冲突，也可把不同财务口径标为一致。README 的「口径已对齐」仅有优先取字段的实现。
- **建议修法** 每源显式映射指标 ID、单位和口径，携带逐期原始字段。按口径匹配，无法匹配时在比较结果列出原因。

### P1-3 · 校验覆盖不足或值无效时仍可返回 `ok`

- **位置** `gateway/yanzhi_gateway/crosscheck.py:12`、`gateway/yanzhi_gateway/crosscheck.py:70`、`gateway/yanzhi_gateway/crosscheck.py:96`、`gateway/yanzhi_gateway/crosscheck.py:142`。
- **问题与证据** 行情白名单缺少报告展示的 `change_pct`。同价、涨跌幅分别 +10% 和 −10% 的输入得到 `ok`，只核对了价格。财报只核对非空交集，只要某指标有一期可比，其余单边缺期不进入 `missing`。EPS 主源有两期、次源只有同值的最新一期，实测也返回 `ok`。两个比较器在计算前仅判断 `None`，`NaN` 比有限值可被计为已检查且没有冲突，行情比较已复现。
- **影响** MCP 和 HTML 的「两源一致」覆盖了没有实际核对或没有有效数值的结果。
- **建议修法** 纳入输出中的涨跌幅，按字段或「指标 × 期」记录核对与缺失，只有有限数字才计为已核对。区分完全匹配、部分覆盖、无重叠和数据无效。

### P1-4 · 主源脏数据或次源解析异常可以绕过故障转移

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:43`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:134`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:90`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:112`、`gateway/yanzhi_gateway/adapters/multi.py:27`、`gateway/yanzhi_gateway/adapters/multi.py:39`、`gateway/yanzhi_gateway/server.py:43`。
- **问题与证据** AKShare 只封装取表调用，缺失「代码」列实测抛出 `KeyError`，直接中断 `MultiSourceAdapter`，未调用可用备源。存在匹配行但「最新价」是 `NaN` 时，主源仍以 `price=None` 成功返回并可入缓存。腾讯时间字段形似 14 位但日期无效时实测抛 `ValueError`，在可选次源分支也会中断已经成功的主源结果。新浪财报的排序与 AKShare 财报的指标列选择同样位于各自的端点异常封装之外。
- **影响** 上游 schema 变化或坏响应可使多源与过期缓存兜底失效，也可让无最新价的结果遮蔽可用备源。
- **建议修法** 在适配器边界校验响应结构、证券身份、主字段和时间，把可归因的坏响应转为带接口和原因的 `AdapterError`。缺少核心数据时继续找供数源，校验次源失败时保留主源及诊断。

### P1-5 · 切到备源后立刻重试已失败源，首个不相容的比较又阻断后续候选

- **位置** `gateway/yanzhi_gateway/adapters/multi.py:27`、`gateway/yanzhi_gateway/adapters/multi.py:39`、`gateway/yanzhi_gateway/adapters/multi.py:101`、`gateway/yanzhi_gateway/adapters/multi.py:113`、`README.md:139`。
- **问题与证据** 两轮都遍历同一组源。模拟主源失败、两个备源可用，单次行情调用的计数为主源 2 次、备源各 1 次。首个返回数据的次源若为异日，代码在 `as_of_mismatch` 后直接 `break`。实测第三个同日、可比的源调用次数为 0。财报也在首个拿到结果的候选后停止，包括 `no_overlap`。
- **影响** 限流路径会再次进入主源调用，同时可能错失能提供证据的备源。
- **建议修法** 单请求复用各源的尝试结果，已失败源不立即重试。继续寻找可比源，并保留此前失败或无法比较的原因。

### P1-6 · 行情时间不能证明同一时点，日频收盘也可被展示成最新报价

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:73`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:112`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:72`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:44`、`gateway/yanzhi_gateway/crosscheck.py:28`、`gateway/yanzhi_gateway/crosscheck.py:121`、`gateway/yanzhi_gateway/report.py:204`。
- **问题与证据** 东财 `as_of` 用请求当天的上海日期，腾讯在时间缺失或格式不符时用主机当天日期，新浪不校验拼出的时间。比较器只比较字符串前 10 个字符，且允许一边日期为空时继续比较。同日 09:30 和 15:00 的同价记录实测为 `ok`。Tushare 确实保留真实交易日期，但取过去 30 天内最后一根日线。显式使用 Tushare 时，收盘价可无降级标志进入 HTML 的「最新价」。同日的日线与盘中快照也可直接相互比较。
- **影响** 周末、休市、时间缺失或跨时点采样时，报告可能暗示数据较新，或把仅日期相同的样本当作同快照。
- **建议修法** 分开记录交易日、源数据时间、获取时间及快照类型。未知时间应显式保留为未知，并按字段设置可比时差。日线价格显示为对应交易日收盘价。

### P1-7 · 缓存键漏掉来源配置，命中还会重写抓取时间

- **位置** `gateway/yanzhi_gateway/server.py:25`、`gateway/yanzhi_gateway/server.py:35`、`gateway/yanzhi_gateway/server.py:58`、`gateway/yanzhi_gateway/server.py:73`、`gateway/yanzhi_gateway/cache.py:40`、`gateway/yanzhi_gateway/registry.py:58`、`金融助手插件-调研与规划-v1.md:297`。
- **问题与证据** 键包含类别、证券、适配器名及财报期数，但所有 `auto` 来源组合共用 `multi`。两个不同次源列表的 `MultiSourceAdapter` 共用同一 SQLite 后，后者实测返回前者的次源及 `cache_hit=true`。切换 token 是否启用 Tushare 时同理。TTL 仅按写入后的秒数计算（行情 60 秒、资料 24 小时、财报 6 小时），跨日不会主动失效，降级结果也按同 TTL 缓存。缓存没有保存 `fetched_at`，相同的冷、热、过期缓存样本经注入时钟分别回传三个调用时刻。
- **影响** 配置变更后仍可读到旧的核验结论，恢复的主源在旧降级记录过期前也不会被尝试。热缓存和过期数据的溯源时间会让人误以为它们刚抓取。
- **建议修法** 键纳入来源配置和 schema 版本的非敏感指纹。按数据类别明确跨交易日失效和降级 TTL，保存原抓取时间并另记读取时间。

### P1-8 · 缓存故障能阻断实时数据，过期兜底没有年龄上限

- **位置** `gateway/yanzhi_gateway/cache.py:37`、`gateway/yanzhi_gateway/cache.py:40`、`gateway/yanzhi_gateway/cache.py:53`、`gateway/yanzhi_gateway/server.py:38`、`gateway/yanzhi_gateway/server.py:44`、`gateway/yanzhi_gateway/server.py:70`。
- **问题与证据** SQLite 读、写和解码没有故障边界。在共享内存 SQLite 中用另一连接持写事务，`get_quote` 实测抛 `OperationalError: database table is locked: cache`，未进入加载器。写入同样位于生成 envelope 之前，写失败会丢掉已经拿到的实时结果。兜底查询只读出 payload 和创建时间，且没有最大年龄，强制把缓存时间设为纪元起点后仍会在源失败时返回它。
- **影响** 多进程共用默认缓存路径时，缓存争用可使数据工具失败。长期断源时，即使数据已远超正常寿命，仍能生成带行情数字的报告。
- **建议修法** 将缓存作为可选加速层，独立处理锁、损坏条目和写入失败，保留实时成功结果。按类别设定可服务的最长过期时间，并用独立字段公开缓存年龄和状态。

### P1-9 · Tushare 吞掉可选端点错误、错标 PE 并写入用户凭证

- **位置** `gateway/yanzhi_gateway/adapters/tushare_adapter.py:27`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:60`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:83`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:157`、`gateway/yanzhi_gateway/report.py:213`。
- **问题与证据** 模拟 `daily_basic` 与 `income` 拒绝调用，响应仍为 `degraded=false`，接口标识仍为 `daily+daily_basic` 与 `fina_indicator(+income)`，具体失败原因被吞掉。Tushare `pe_ttm` 被标为 `pe_dynamic`，会在交叉校验和报告中作为动态 PE 使用。另有初始化副作用：`ts.set_token` 调用已安装 SDK 的 `.venv/Lib/site-packages/tushare/util/upass.py:16`，会把 token 明文写入用户目录下的 `tk.csv`（`.venv/Lib/site-packages/tushare/stock/cons.py:199`）。该写入在 `AdapterError` 包装之外，且 `pro_api()` 可能另取 `TUSHARE_TOKEN` 或 `TS_TOKEN`。
- **影响** 用户难以区分无数据与无权限，可能收到错标估值。只配置环境变量也会触发写入共享用户凭证文件。
- **建议修法** 直接传 `ts.pro_api(token=self.token)`，封装初始化失败。保留已成功取得的字段，注明缺失的端点与原因，区分 TTM 与动态 PE 的字段 ID 和展示文案。

### P1-10 · 配置声明中的新浪模式无法启动，`auto` 可跳过可用的独立行情源

- **位置** `README.md:117`、`gateway/yanzhi_gateway/registry.py:13`、`gateway/yanzhi_gateway/registry.py:39`、`gateway/yanzhi_gateway/report.py:373`。
- **问题与证据** `YANZHI_ADAPTER=sina` 列在 README 和 CLI choices 中，`get_adapter("sina")` 实测抛 `ValueError`。模拟 AKShare 导入失败时，`auto` 直接返回带降级标记的 fixture，未构造腾讯和新浪的独立 HTTP 行情适配器。东财请求失败且 AKShare 已导入是另一条路径，能够进入多源。
- **影响** 文档提供了无法启动的模式。缺失可选依赖时，默认路径会在部分真实行情能力仍可用的情况下给出样例数字。
- **建议修法** 让 CLI、注册表、文档使用同一模式清单。将依赖可用性按能力降级，允许腾讯、新浪独立提供行情，演示模式由用户显式选择。

### P1-11 · 报告掩盖公司资料和财报的失败、过期与降级

- **位置** `gateway/yanzhi_gateway/report.py:180`、`gateway/yanzhi_gateway/report.py:194`、`gateway/yanzhi_gateway/report.py:224`、`gateway/yanzhi_gateway/report.py:267`、`gateway/yanzhi_gateway/adapters/fixture.py:29`、`skills/stock-snapshot/SKILL.md:12`、`README.md:21`。
- **问题与证据** 横幅只看行情的 provenance。给资料加降级原因、给财报返回错误后，两个原因都不出现在 HTML 中。财报错误会显示「未完成交叉校验／未配置第二源」，源故障被说成配置问题。显式 fixture 产生的 HTML 含 `source=fixture` 的表格字段，但实测没有演示数据横幅。聊天 skill 则把任何 `degraded=true` 都解释为演示数据，腾讯实时切换和真实过期缓存也被套用。
- **影响** 可分享报告不能明确区分实时、过期、演示数据和取数失败，且报告与聊天可能给同一份数据不同解释。
- **建议修法** 在各段显示错误、缓存状态、实际数据源和降级原因。以明确的演示模式或 `source=fixture` 标识演示数据，区分实时备用源与已过期数据。

### P1-12 · 报告 CLI 将行情失败当作成功，还用未验证的原始股票代码组成默认路径

- **位置** `gateway/yanzhi_gateway/report.py:177`、`gateway/yanzhi_gateway/report.py:358`、`gateway/yanzhi_gateway/report.py:383`、`commands/report.md:14`。
- **问题与证据** 以 `--symbol ABC` 调用 `main`，拦截文件写入后实测生成「数据获取失败」页，仍打印 `report:`、`digest:` 并返回 0。默认输出路径由原始 `args.symbol` 构造，即使同一输入已被网关拒绝，路径构造与写入仍执行。源码没有确保该默认路径留在 `reports/`。
- **影响** 调用方能把错误页作为成功研报分享，且含路径成分的无效代码可改变默认输出位置。
- **建议修法** 生成报告前验证并规范化证券标识，用结果构造默认文件名。行情失败时向 stderr 报错并退出非零，若保留诊断页则同时给出明确的失败状态。

### P1-13 · 正常并行工作流的完成顺序会改变 digest

- **位置** `gateway/yanzhi_gateway/provenance.py:77`、`gateway/yanzhi_gateway/provenance.py:90`、`gateway/yanzhi_gateway/server.py:87`、`commands/stock.md:11`、`skills/stock-snapshot/SKILL.md:25`、`README.md:22`。
- **问题与证据** manifest 按调用完成时的追加顺序哈希列表。三个真实 stdio 子进程用同一 fixture，固定顺序冷、热缓存的 digest 都以 `936bf33fad52` 开头，命中分别全 false 与全 true。逆序冷缓存为 `ca96e14c02c5`。另在两个进程中以相同参数和相同提交顺序并发请求行情、资料，只交换两个适配器响应的延迟，实际完成顺序颠倒，digest 分别以 `e7200e5e90ea` 和 `0b2dd88a2e37` 开头。
- **影响** `cache_hit` 排除逻辑有效，跨进程固定顺序的稳定性成立。插件文档推荐的并行路径下，即使数据完全相同也无法保证 digest 一致。冷热缓存还可能影响完成顺序。
- **建议修法** 定义调用的逻辑顺序或对同一批并行调用的稳定字段排序，保留重复调用。另保留真实事件顺序，用于诊断。

### P1-14 · Manifest 无法复跑全部调用，也无法识别报告关键状态变化

- **位置** `gateway/yanzhi_gateway/server.py:87`、`gateway/yanzhi_gateway/server.py:91`、`gateway/yanzhi_gateway/server.py:125`、`gateway/yanzhi_gateway/provenance.py:46`、`gateway/yanzhi_gateway/provenance.py:61`、`gateway/yanzhi_gateway/report.py:239`、`README.md:9`、`README.md:90`。
- **问题与证据** 财报只记录 `symbol`，省略 `periods`。分别请求 4 和 12 期，fixture 都只返回 4 期，两份 manifest 的参数和完整 digest 实测相同。失败走 `_error` 且无记录，全部失败与零调用得到同一空清单摘要。数据、来源、代码和 `as_of` 相同，即使接口、单位、交叉校验或是否过期不同，内容哈希和相应 digest 仍相同。HTML 的数据出处表还省略接口、获取时刻和指标口径，只展示摘要前 12 位。
- **影响** 摘要能证明所定义的成功数据指纹相同，无法证明调用参数、降级状态、校验结论、分析文本或 HTML 完整可复现。规划第 175 行要求的模型、prompt 版本、数据快照回放当前也没有实现。
- **建议修法** 明确摘要覆盖范围，记录完整有效参数、失败及可回放的数据快照引用。若要验证交付结果，再对接口、单位和比较状态等业务元数据做稳定指纹。HTML 暴露工具、接口、源数据时间、原抓取时间和口径。

## P2 · 建议

### P2-1 · 成交量单位缺少一致性证据，样例数据已能看出量纲矛盾

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:61`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:78`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:64`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:80`、`gateway/fixtures/600519.json:11`、`gateway/tests/test_sources.py:39`。
- **问题与证据** 腾讯样例测试实证手 × 100、万元 × 10,000、亿元 × 100,000,000，新浪样例测试实证股和元直接保留。离线 Tushare stub 的 4 手、25 千元、30 万元分别产出 400 股、25,000 元、300,000 元，只验证本地算式。东财直接转发「成交量」，没有字段单位。**疑似** 该列为手，与股比较时会差 100 倍。本地依赖源码可证实没有缩放，可用历史缓存的报价源均为腾讯或 fixture，未取得能独立证明东财源单位的原始样本。fixture 的成交额除以成交量为 147,895.66 元，日内最高价为 1,492.80 元。如果样例成交量按手并乘 100，结果为 1,478.96 元/股，落在样例日内高低区间。
- **影响及建议修法** 样例无法作为统一股数的可信测试向量。保留逐源单位标注，用原始响应样本确认东财单位后统一换算，以成交额／股数与价格区间做合理性复核。

### P2-2 · 单一相对容差不适合接近零的百分比字段

- **位置** `gateway/yanzhi_gateway/crosscheck.py:11`、`gateway/yanzhi_gateway/crosscheck.py:83`、`gateway/yanzhi_gateway/crosscheck.py:150`、`gateway/tests/test_sources.py:90`。
- **问题与证据** 差异按 `abs(a-b)/max(abs(a),abs(b),1e-9)` 算。换手率 0.01% 对 0.02% 只有 0.01 个百分点差异，实测却报 50% 相对差异并触发冲突。现有测试确认普通价格使用这一分母，未覆盖接近零、负数和阈值边界。
- **建议修法** 结合指标精度设置百分点或绝对容差，并保留相对差异值。补齐零附近、负值、阈值等样例。

### P2-3 · 文本缺失值可漏出非标准 JSON，财报展示用名称猜单位

- **位置** `gateway/yanzhi_gateway/adapters/cninfo_adapter.py:27`、`gateway/yanzhi_gateway/adapters/cninfo_adapter.py:53`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:54`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:162`、`gateway/yanzhi_gateway/provenance.py:23`、`gateway/yanzhi_gateway/cache.py:71`、`gateway/yanzhi_gateway/report.py:120`。
- **问题与证据** 数字 helper 可把 `NaN/Inf` 清为 `None`，文本和日期字段绕过了该逻辑。模拟巨潮给出缺失简称、行业、日期，实测结果含裸 `NaN`、字符串 `"nan"`，同时因 `NaN` 为真值而没有回退到全名。严格 JSON 序列化实测拒绝此结果，本地 hash 和缓存默认允许写出 `NaN`。HTML 用名称是否包含「率」「比例」猜百分比，例如 `总资产周转率` 一律被追加 `%`，该字段确实存在于历史财报缓存，代码未读取上游口径。
- **建议修法** 在适配器出口统一正规化缺失值，再严格校验 JSON。保留数值类型和单位元数据并据此格式化，区分次数、百分点、元和元/股。

### P2-4 · 并发刷新可把刚写入的缓存标为过期，SQLite 连接未显式关闭

- **位置** `gateway/yanzhi_gateway/cache.py:24`、`gateway/yanzhi_gateway/cache.py:42`、`gateway/yanzhi_gateway/cache.py:53`、`gateway/yanzhi_gateway/cache.py:65`、`gateway/yanzhi_gateway/server.py:43`。
- **问题与证据** 首次 miss 和失败后的二次查询之间可发生另一个写入，`get_stale` 不检查 TTL。用 SQLite 模拟这一交错，实测返回 `serving cached data 0s old. Treat numbers as stale.`，而该条记录可立即正常命中。`with self._conn()` 管理事务但不负责关闭连接，Python 3.13 探针观测到 `unclosed database` ResourceWarning。
- **建议修法** 失败后以一次读事务取回 payload、年龄、TTL，并据实际年龄决定可复用或过期。显式关闭各次短连接。需要控制重复刷新时可加同键合并，同时尊重数据时间，避免较慢响应覆盖较新的报价。

### P2-5 · Tushare 财报可返回重复报告期

- **位置** `gateway/yanzhi_gateway/adapters/tushare_adapter.py:141`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:151`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:162`、`gateway/yanzhi_gateway/report.py:327`。
- **问题与证据** 模拟上游同一 `end_date` 有两行、之后还有上一期，要求两期时实测返回两个相同日期，指标字典保留最后写入该键的值，HTML 会显示重复列。利润表虽去重，但按原始行顺序留第一条，缺少公告日期、版本或报告类型约束。
- **建议修法** 先按明确报告版本规则选出每个报告期的一份记录，再裁剪期数。对利润表使用相同规则并保留版本依据。

### P2-6 · Fixture 的普通 wheel 发行路径缺少数据文件

- **位置** `gateway/pyproject.toml:24`、`gateway/yanzhi_gateway/adapters/fixture.py:10`、`gateway/yanzhi_gateway/adapters/fixture.py:20`、`README.md:131`。
- **问题与证据** wheel 目标仅声明打包 `yanzhi_gateway`，fixture 放在包外的 `gateway/fixtures`。代码假定存在源码签出的目录布局，普通 wheel 安装的默认查找目录将变成包上层的 `fixtures`。当前测试和 stdio 验证走源码路径。该结论基于轮子配置和文件路径，本次没有实际构建 wheel。
- **建议修法** 将示例 JSON 作为包数据并通过 `importlib.resources` 读取，在安装产物上验证离线模式。

### P2-7 · MCP 参数与失败状态的可发现性不足

- **位置** `gateway/yanzhi_gateway/server.py:91`、`gateway/yanzhi_gateway/server.py:125`、`gateway/yanzhi_gateway/server.py:143`。
- **问题与证据** 实测 `tools/list` 正常，但 `periods` schema 只声明整数和默认 4，未公开服务器静默裁剪到 1–12 的行为。非法股票代码的 MCP 调用实测 `isError=false`，业务错误只在 `structuredContent.error` 中。仅看协议层状态的客户端会判为成功。另外，`reset_run_manifest` 在同一进程中清理全局列表，没有 run ID，若多次分析交叠，可相互清空或混入调用。
- **建议修法** 在 schema 和工具说明中公开范围与业务失败约定，给分析运行显式 ID 或定义单运行约束。

### P2-8 · README 计数和跨端声明超出已有验证

- **位置** `README.md:11`、`README.md:17`、`README.md:18`、`README.md:24`、`README.md:26`、`README.md:143`、`.mcp.json:8`、`金融助手插件-调研与规划-v1.md:353`。
- **问题与证据** 网关实现有 AKShare、腾讯、新浪、巨潮、Tushare 五个在线适配器候选，README 状态条漏了巨潮。当前仓库为 36 项通过，README 的 28 和规划记录的 20 属于先前数量。三份 manifest 和单一 MCP 配置齐全。README 开头称双端均能装，后文又明确 Codex 未实装，且共享 MCP 启动和报告命令都绑定 `${CLAUDE_PLUGIN_ROOT}`。
- **建议修法** 更新测试数与来源清单。首屏写清已核实的是多端骨架，实际宿主安装与命令发现以各端验收记录为准。

## README 逐条核对

| README 声明 | 审查结论与证据 |
|---|---|
| 第 9 行，每个数字来自工具，带来源、接口、数据时间 | **部分成立。** HTML 直接读取网关 envelope，skill 第 10–11 行明确约束聊天输出。行情表能定位 source 和 `as_of`，资料和财报主要靠工具级溯源表。报告省略接口、实际抓取时间和口径，网关本身没有约束模型是否遵守 skill 的机制。见 P1-6、P1-7、P1-14。 |
| 第 10、22、89–90 行，稳定 hash、全调用 manifest、冷热复跑一致 | **有条件成立。** `test_core.py:26`、`:30`、`:37`、`:47` 分别覆盖键顺序、抓取时间和单调用 digest。实际 stdio 三进程离线复验证明固定顺序的冷热一致，也证明并行时换完成顺序则不一致。失败、财报期数和关键状态遗漏。见 P1-13、P1-14。 |
| 第 11、17、26、143 行，一份插件、两端骨架、Codex 尚未实装 | **骨架成立，实际双端安装未验证。** 根 `plugin.json`、`.claude-plugin/plugin.json`、`.codex-plugin/plugin.json`、单一 `.mcp.json` 均存在。当前 stdio 验证直接启动网关，未验证宿主变量解析和插件安装。见 P2-8。 |
| 第 18 行，单网关、四适配器、fixture 和 SQLite 缓存 | **主体成立，清单漏巨潮。** `server.py:19`、`registry.py:53`、`test_core.py:58`、`:104`。五个真实适配器候选中 Tushare 可选，另有 fixture。财报主接口的真实供应商为新浪。 |
| 第 19 行，行情和财报双源逐字段比对，口径已对齐 | **部分成立且存在反例。** `test_sources.py:82`、`:99`、`:141`、`:157`、`:193` 支持特定路径和状态。实际还可返回 `no_overlap`。财报默认两接口同供应商，覆盖、口径与时间限制见 P1-1 至 P1-3、P1-6。 |
| 第 20 行，东财失败切备用源，强制标降级与原因 | **适用路径成立。** `test_sources.py:132` 验证行情备援，`reports/600519-live.html:69` 是当时东财到腾讯的降级样例。巨潮只提供资料，腾讯只提供行情，新浪提供行情与财报。解析异常和依赖缺失路径有反例，逐段 HTML 降级也有遗漏。见 P1-4、P1-5、P1-10、P1-11。 |
| 第 21、63–69 行，自包含 HTML、有来源、双源状态、降级和复现摘要 | **自包含及基本栏目成立。** `report.py:247` 内嵌样式，`test_report.py:14`、`:26`、`:42`、`:74`、`:95` 验证 fixture、转义、冲突、错误页及财报。真实逐段降级和来源字段覆盖有限，CLI 成功状态有反例。见 P1-11、P1-12、P1-14。 |
| 第 23、139 行，全部实时源失败后回退过期缓存并标记 | **适用路径成立。** `test_core.py:58`、`:65`、`:74` 证明 TTL 与已标记过期回退。源加载器须抛 `AdapterError` 且同键已有条目，缓存错误、无上限过期及并发刷新见 P1-4、P1-8、P2-4。限流历史见样例 HTML，首次恢复时间未独立验证。 |
| 第 24 行，28 项测试通过，stdio 握手与 tools/list 已验证 | **当前 36 项通过，握手与五个工具已重新验证。** 见验证结果。README 数量需更新。 |
| 第 26 行，暂无回测、更多 skills、Codex 安装实测 | **与审查范围内产物相符。** 仅有 `stock-snapshot` skill、行情／资料／财报及 manifest 工具，找不到回测执行入口或 Codex 安装验收证据。 |
| 第 46、117–119 行，uv 自动装依赖、模式清单、token 及缓存路径 | **静态配置部分成立。** `.mcp.json:4` 使用 `uv run --project`，本次未实际同步依赖。缓存路径跟随环境变量或 `~/.yanzhi/cache.db`（`cache.py:13`）。Tushare token 会加入已构造的 auto 列表，免费账户可用端点范围未实测，`sina` 显式模式有启动反例。 |
| 第 140–142 行，非官方免费行情源用途、跨日拒绝、fixture 标注 | **部分成立。** 默认腾讯和新浪可充当备源或比较源，也能成为一次调用的唯一可用来源。`test_sources.py:99` 验证不同日期字符串不比较，未覆盖未知或误标时间。同日快照边界见 P1-6。显式 fixture 在 HTML 中标出来源但缺少演示提示，见 P1-11。 |

规划文档第 6–8 节的逐字复跑、更多 A 股数据、成本目标和其他交付物是后续验收目标。第 9 节的跨日失效与当前 TTL 行为有直接差异。第 13 节关于排除 `cache_hit` 的修复得到验证，关于任意复跑及限流链路的表述需保留前述条件。
