# 研值 YanZhi 工程审查 · Round 2

**第二轮仍有 1 项 P0、10 项 P1。** 最优先修复证券身份与行情时间比较。离线复现中，东财财报可将其他发行人的指标写入请求证券的缓存。同日的东财日期与腾讯或新浪的带时区时间戳进行校验时，行情工具会抛出异常。

范围为网关 17 个 Python 源文件、5 个测试模块及 README。逐条回查第一轮 23 项发现，另复核 README 的主要声明。审查期间有并行更新，结论和行号以最后一次测试时的源码为准。下文 Python 文件路径以 `gateway/yanzhi_gateway/` 为基准，测试路径以 `gateway/` 为基准。

## 验证

- 在 `gateway` 下设置 `PYTHONPATH=.`，运行 `../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`。默认临时目录报 `WinError 5`，结果为 **34 passed, 9 errors**。仅用 `PYTEST_DEBUG_TEMPROOT` 指向独立系统临时目录后，同一命令 **43 passed**。最新源码在 fixture 初始化和内存缓存配置下复跑为 **43 passed in 1.08s**。
- 离线探针使用模拟上游报文和 DataFrame、内存 SQLite、受控线程交错及拦截写入的 CLI 调用。另使用真实 MCP stdio 子进程和 fixture 验证协议 `2025-11-25`、5 个工具及失败入账。上游端点、账户权限、宿主安装和 wheel 安装未联网或实装验证。
- 工具环境访问指定的 PowerShell 7 启动别名时被拒绝，实际 shell 为 Windows PowerShell 5.1。测试禁用 Python 字节码和 pytest 缓存。

## 第一轮逐项回查

| 第一轮发现 | 状态 | 当前证据 |
|---|---|---|
| P0-1 错配市场与上游证券身份 | **PARTIAL** | 显式市场错配及 B 股被拒，腾讯核对报文头和正文代码，新浪核对报文头，巨潮在有返回代码时核对。深证指数仍可通过，东财和 Tushare 仍有带身份字段却忽略的路径。`utils.py:53–78`、`adapters/tencent_adapter.py:62–77`、`adapters/sina_adapter.py:65–74`、`adapters/cninfo_adapter.py:27–32`。见 R2-P0-1。 |
| P1-1 两个新浪财报接口被称为独立来源 | **FIXED** | 主源改为真实东财端点 `stock_financial_analysis_indicator_em`，传 `600519.SH` 形态的规范证券，返回源 `eastmoney`、端点保留 AKShare 函数。备用仍是新浪。已安装 AKShare 的 `stock/issue/stock_finance_sina.py:201–232` 证实主源请求 `datacenter.eastmoney.com` 并按 `SECUCODE` 过滤。`adapters/akshare_adapter.py:125–133,170–174`、`adapters/sina_adapter.py:121–134`。 |
| P1-2 财报别名混合口径 | **PARTIAL** | 比较改用 canonical ID 和 `definition`。新浪在整列层面选择，fallback 的 definition 会触发 `skipped`。新浪摊薄 EPS 仍标为基本 EPS，Tushare 仍把 `roe` 标为加权 ROE，比较器也未核对单位。`crosscheck.py:198–226`、`adapters/sina_adapter.py:156–175`、`adapters/tushare_adapter.py:139–168`。见 R2-P1-3。 |
| P1-3 缺覆盖或无效值仍判一致 | **PARTIAL** | 行情新增 `change_pct`，同价、涨幅相反实测报冲突。财报能识别报告期键缺失，键存在但值为空仍漏记。两个比较器仍可将 NaN 记为一致。`crosscheck.py:14–17,155–183,228–271`。见 R2-P1-2。 |
| P1-4 脏数据和解析异常绕过转移 | **PARTIAL** | 东财空价与零价现抛 `AdapterError`，NaN 最新价探针成功切到腾讯。东财缺「代码」列、腾讯非法 14 位时间、财表混有非法日期仍会绕过备源。`adapters/akshare_adapter.py:43–55,137–146`、`adapters/tencent_adapter.py:129–134`、`adapters/multi.py:43–49,118–124`。见 R2-P1-4。 |
| P1-5 重试失败源且过早停止比较 | **NOT FIXED** | A 失败、B/C 成功时调用数仍是 2/1/1。B 异日或无可比财报时，C 从未被调用。`adapters/multi.py:43–76,118–145`。见 R2-P1-5。 |
| P1-6 时间与报价类型 | **PARTIAL** | 增加 300 秒阈值，HTML 将 Tushare 价格标为收盘价，日线与盘中类型不同会剔除价格字段。东财日期与腾讯或新浪的同日带时区时间戳比较会崩溃。东财和腾讯缺时间时仍填当天日期，只有一侧有时间仍可能报一致。`crosscheck.py:95–150`、`adapters/akshare_adapter.py:78`、`adapters/tencent_adapter.py:129–134`、`adapters/multi.py:23–26`、`report.py:301–302`。见 R2-P1-1。 |
| P1-7 缓存来源键与抓取时间 | **PARTIAL** | 键包含规范证券、类别、按顺序排列的源名称、财报有效期数。SQLite 探针见 `p2`、`p12` 分键，`SH600519` 与 `600519.SH` 共键。热命中和过期兜底保留首抓时间，另记 `returned_at`。同名不同配置、schema 版本、跨日与降级 TTL 仍未处理。`server.py:26–39,80–108,162–174`。见 R2-P1-6。 |
| P1-8 缓存故障及 stale 上限 | **PARTIAL** | 上限为行情 24 小时、资料 7 天、财报 30 天。实际 SQLite 探针中，行情行龄 86,399 秒返回 stale，86,401 秒返回 `SOURCE_ERROR`。锁与解码错误仍可中断取数，写锁还会丢弃实时结果。`server.py:26–27,57–92`、`cache.py:40–76`。见 R2-P1-6。 |
| P1-9 Tushare 可选端点、估值与凭证 | **PARTIAL** | 直接 `pro_api(token=self.token)` 并封装初始化，不再调用会落盘的 `set_token`。估值使用 `pe_ttm`，HTML 显示 TTM。`daily_basic`、`income` 拒绝时仍静默，端点仍声称包含它们，`degraded=false`。`adapters/tushare_adapter.py:28–43,65–102,172–208`、`report.py:462–463`。见 R2-P1-4。 |
| P1-10 新浪模式无法启动，auto 跳过可用源 | **NOT FIXED** | `--adapter sina` 进入注册表的未知模式分支，真实 CLI 子进程退出 1 并打印 traceback。模拟 AKShare 缺失，auto 仍返回带降级标识的 fixture，未构建独立行情源。`registry.py:13–63`、`report.py:683–703`、`README.md:134`。见 R2-P1-5、R2-P1-9。 |
| P1-11 报告隐藏资料、财报失败与演示状态 | **PARTIAL** | HTML 各模块显示错误和缓存状态，分别列降级原因；fixture 有标题、横幅、默认文件名标识。行情或财报失败时，顶部校验卡仍给出「未配置第二源」，和下方具体失败原因并列。聊天 skill 不在本轮范围。`report.py:284–315,358–377,431–446,708–711`、`tests/test_round1_fixes.py:105–112`。见 R2-P1-9。 |
| P1-12 CLI 错误页返回成功及默认路径使用原始输入 | **FIXED** | 证券预校验后才构造文件名。离线实测三段成功为 0，报价失败但其余有数据为 1，三段失败写诊断页并返回 2，无效证券返回 2 且不写文件。无效输入目前打印到 stdout，其他异常导致的退出码混淆见 R2-P1-9。`report.py:697–725`。 |
| P1-13 摘要依赖完成顺序 | **FIXED** | 双摘要对完整摘要行按规范 JSON 排序，重复调用保留。交换相同参数但证据不同的两条记录，两个摘要都相同；重复一条则摘要变化。`entries` 仍保留完成顺序。此结论以同一批已入账记录为前提，跨运行与并发导出见 R2-P1-8。`provenance.py:149–187`、`tests/test_round1_fixes.py:66–92`。 |
| P1-14 调用参数、失败及验证状态缺失 | **PARTIAL** | 成功入账规范代码及有效期数，处理到的失败入账错误类型。空运行与一个已入账失败的双摘要不同，stale 可改变证据摘要而保留数据摘要。未捕获的异常仍从清单消失，实际失败原因、接口、单位、已检查字段和次源时点等关键信息仍未被证据摘要覆盖。HTML 摘要只显示 12 位。`server.py:94–123,162–177`、`provenance.py:71–97,134–187`、`report.py:324–326,643–659`。见 R2-P1-4、R2-P1-7。 |
| P2-1 成交量单位 | **PARTIAL** | 东财新增「手」标注，腾讯、新浪、Tushare 输出股。未转换的数值仍直接参加同一字段的对比，模拟同一笔成交的 100 手和 10,000 股产生 99% 冲突。`adapters/akshare_adapter.py:65,83`、`adapters/tencent_adapter.py:94,111`、`adapters/sina_adapter.py:95,113`、`adapters/tushare_adapter.py:86,102`、`crosscheck.py:155–174`。见 R2-P1-2。 |
| P2-2 近零百分比相对容差 | **NOT FIXED** | 同一相对差公式仍适用百分比字段。换手率 0.01% 对 0.02% 的算式仍得 50% 相对差，阈值 5%。`crosscheck.py:22–23,164–174`。 |
| P2-3 缺失文本和财报单位展示 | **PARTIAL** | 文本经过清理，财报改按 canonical ID 查单位，移除了按名称猜百分比。`clean_text(float('nan'))` 仍出字符串 `nan`，巨潮简称的 `or` 位于清理前，日期同样会变 `nan`。缓存和哈希序列化仍允许裸 `NaN`。HTML 表头用上游 metadata，格式化却用全局单位。`utils.py:94–100`、`adapters/cninfo_adapter.py:34–39,60–64`、`cache.py:71`、`provenance.py:30–35`、`report.py:179–192,523–529`。 |
| P2-4 新写缓存被标为 stale，连接未关闭 | **NOT FIXED** | `get_stale()` 不读取 TTL，二次读取仍可将并发刷新记录标为 stale。短连接仍只有事务上下文，无显式关闭。`cache.py:24,42,53–65`、`server.py:57–78`。 |
| P2-5 财报报告期重复及版本选择 | **PARTIAL** | Tushare 与东财、新浪均在截断前按日期去重，仍用 `keep='first'`，未定义同报告日的修订版、公告时间和报表类型优先级。`adapters/tushare_adapter.py:148–150,176–177`、`adapters/akshare_adapter.py:145–148`、`adapters/sina_adapter.py:150–153`。 |
| P2-6 fixture 未随普通 wheel 发行 | **NOT FIXED** | 打包目标仍仅 `yanzhi_gateway`，默认 fixture 查找仍指向包外 `fixtures`。静态核对配置，未构建 wheel。`gateway/pyproject.toml:24–25`、`adapters/fixture.py:11,18–26`。 |
| P2-7 MCP 参数、失败与并发运行 | **PARTIAL** | 失败有 `error_code` 并入账，manifest 给出失败数。实际 stdio 中错配证券仍 `isError=false`，业务层 `SYMBOL_ERROR`。`tools/list` 只给出整数与默认 4，请求 20 实际按 12 入账。运行归属仍为进程全局。`server.py:22–24,115–123,162–190`。见 R2-P1-8。 |
| P2-8 README 数量、来源与双端承诺 | **PARTIAL** | README 已列巨潮和 43 项，和本轮实测相符。首屏仍称双端都能装，安装段仍说明 Codex 未实机验证及根变量待验。`README.md:11,17–26,37–44,177`。 |

## P0

### R2-P0-1 · 错误证券与错误证券类型仍可按请求身份入账

- **复现** 本地依赖 `akshare/index/cons.py:174` 将 `399001` 列为深证成指。`get_quote('SZ399001')` 接受代码一致的模拟腾讯报文，按 A 股行情处理并写 `quote:399001.SZ:tencent`。另请求 `600519`，东财财报 stub 返回 `SECUCODE=000001.SZ`、EPS 123，网关成功以 `600519` 发布并写 `financials:600519.SH:akshare:p4`。Tushare `daily` 返回 `ts_code=000001.SZ` 的收盘价 77，也被发布为 `600519.SH`。
- **原因及影响** 解析器用首位推断证券类别与市场，接受 399 指数段。东财财报、东财资料及 Tushare 各端点未验证实际返回身份，直接填请求代码。在报告、内容哈希与缓存中，错误发行人的财务数值看起来属于请求证券。`utils.py:53–78`、`adapters/akshare_adapter.py:90–115,125–172`、`adapters/tushare_adapter.py:52–79,105–119,138–189`、`server.py:80–111`。
- **修复方向** 验证受支持的股票代码段及证券类型。对上游具备身份字段的端点逐行校验代码与市场，过滤或拒绝错行，确认主字段及身份后再缓存。对同请求的可选端点核对同一证券及日期。

## P1

### R2-P1-1 · 新的时点比较会中断同日行情

`datetime.fromisoformat('2026-11-23')` 得到无时区的零点，腾讯和新浪返回含 `+08:00` 的时间。同日通过日期比较后直接相减。离线输入日期和同日 `10:00:00+08:00` 实测 `TypeError`，即使主源报价已成功也无法返回或记账。单边无时间且同价仍实测 `ok`，腾讯坏格式回填当天、东财始终填请求当天也仍存在。区分真实交易日、盘中时点、获取时点与未知值；仅对双方明确带时区的快照计算时差，不能确认时点时显式标示覆盖限制。`crosscheck.py:95–150`、`adapters/akshare_adapter.py:74–80`、`adapters/tencent_adapter.py:129–134`、`adapters/sina_adapter.py:104–109`、`adapters/multi.py:67–76`。

### R2-P1-2 · 校验仍会误报一致或冲突

财报两期中一期相等、另一期对方有键但值为 `None`，实测 `ok`。行情和财报传 NaN 对有限值也都能得到 `ok`。东财 `volume` 是手，腾讯和新浪是股，当前对比 100 与 10,000 得 99% 冲突。行情因 PE 或 `price_kind` 不同剔除字段后，也没有将剔除项列入核验结果。新版 HTML 行情与财报表将 `checked` 直接计为「通过双源核对」，实测有分歧的价格和 EPS 单元格也进入通过数。以「字段 × 期」记录缺失或无效值，先统一量纲再比较，并分别展示已比较、通过、冲突及跳过项。`crosscheck.py:155–184,228–271`、`adapters/akshare_adapter.py:65,83`、`adapters/multi.py:17–27`、`report.py:474–479,533–546`。

### R2-P1-3 · 新 canonical schema 能给不同财务口径贴同一标签

新浪只有摊薄 EPS 时，实测仍给 `eps_basic` 和「基本每股收益」标签。折叠的字段映射含源列与回退定义，HTML 主表行名仍写基本 EPS。Tushare 请求 `roe` 后直接赋给 `roe_weighted`；同一 stub 提供 `roe=18`、`roe_waa=7` 时，加权 ROE 输出 18。比较器只验证 definition 字符串相等，双方都缺 definition 或单位不同的样本仍得 `ok`。按源字段映射到真正对应的 ID 和 definition，用独立 ID 展示回退口径并保留源字段。要求双方都有可验证的口径、量纲和周期语义。`adapters/sina_adapter.py:39–48,156–172`、`adapters/tushare_adapter.py:139–168`、`crosscheck.py:198–226`、`report.py:523–529,560–569`。

### R2-P1-4 · 解析失败穿透备援，失败清单漏记

东财行情缺 `代码` 列，实测抛 `KeyError`，可用腾讯未被调用，manifest 为零条。腾讯非法日期抛 `ValueError`。新的财报日期解析将非法日期从列表剔除，却把较短列表 `assign` 给原表，混有一条合法、一条空日期时实测直接返回 `SOURCE_ERROR`，跳过次源和 stale。东财仅有日期列、所有指标缺失时则被缓存为成功。Tushare 可选端点拒绝也实测被静默当作成功，元数据仍宣称调用了组合端点。应在适配器边界校验 schema 与核心值，把可恢复的坏响应转成带端点原因的 `AdapterError`，记录选用源和失败端点。跨工具入口确保协议层拒绝、未处理异常和业务失败都能追踪。`adapters/akshare_adapter.py:43–55,125–162`、`adapters/sina_adapter.py:138–153`、`adapters/tencent_adapter.py:129–134`、`adapters/tushare_adapter.py:65–102,172–208`、`adapters/multi.py:43–65,118–141`、`server.py:64–68,115–177`。

### R2-P1-5 · 多源选择会跳过可用来源

供数与比较分两轮遍历同一组源。失败主源被重复调用，首个次源返回 `as_of_mismatch` 或 `no_overlap` 后立即停止，后续可比源实测零调用。移除 AKShare 时注册表提前切到 fixture，腾讯和新浪的独立 HTTP 行情仍可构造。注册表也没有 README 声明的新浪模式。按能力组装来源，每请求只尝试一次各源，对不可用或不可比的结果保留理由并继续选择。`adapters/multi.py:43–76,118–145`、`registry.py:13–63`、`README.md:134,171`。

### R2-P1-6 · SQLite 故障仍阻断实时取数，缓存生命周期与配置隔离不完整

共享内存 SQLite 持写锁时，读取抛 `OperationalError`，loader 调用数和失败入账数均为零。在 loader 返回前加锁，也会因缓存写入失败而丢掉已取得的实时响应。损坏条目同样会在 `json.loads` 处越过源错误处理。按序源名指纹已区分换源或换序，实测同名替换配置仍同键，schema 和配置无版本隔离。TTL 对当日和跨日、主源和降级等同处理，stale 上限按 SQLite 写入时刻计算，源自己的数据时点可能更早。应隔离缓存读写失败，加入不泄露凭证的配置/契约版本指纹，明确交易日期、降级 TTL 与可接受的源数据年龄。`cache.py:37–76`、`server.py:26–39,57–108`。

### R2-P1-7 · 证据摘要不能区分影响结论的变动

同一份主源数据在 `ok` 下分别只核对 `price`、只核对 `amount`，同时改变次源时点、端点、单位和字段口径，两个摘要仍完全相同。证据 hash 仅吸收 status、次源名称、冲突字段和四舍五入差异、缺失及跳过指标 ID，以及降级与 stale 的布尔值。真实核验范围、次源数值与时点、不可比原因、降级原因和错误原因变化不一定可见。成功用 canonical symbol 和有效 `periods`，源失败用原始输入，所以等价别名或等价裁剪期数在失败时还会产生不同摘要。建议统一正常化参数及失败分类，定义证据契约并纳入可审计的比较字段及稳定原因码。HTML 已有财报字段映射和定义，出处表仍缺端点及首抓时间，摘要只显示前 12 位。`provenance.py:56–97,100–110,134–187`、`server.py:94–123,163–177`、`report.py:324–326,643–659`、`README.md:103–107`。

### R2-P1-8 · 全局 manifest 可将调用归到错误运行，导出内部也可能不一致

受控线程探针让第一轮报价仍在加载时调用 `reset_run_manifest`。报价完成后出现在第二个 `run_id`。另在 `to_dict()` 计算完 `data_digest` 后插入一条失败，返回的 `entries` 已含失败，`data_digest` 仍对应空运行。同步工具在已安装 MCP SDK 的工作线程中运行，故可发生交错。对调用绑定运行身份，对导出固定同一份记录快照。`server.py:22–24,110–117,180–190`、`provenance.py:120–164,179–192`。

### R2-P1-9 · CLI 的退出码还无法区分未生成结果和降级可用结果

离线 CLI 探针确认 0/1/2 的常规路径可用，但 `--adapter sina` 在模块初始化抛错时也退出 1，没有 `status:` 或报告路径。R2-P1-1 的时间异常和 R2-P1-6 的缓存异常同样能让流程在写诊断页前中断。新版 `section_state` 已识别无价格、无资料主字段和空指标字典，但非空指标字典的值全部为 `None` 时仍实测为 `ok`。stale 和冲突也计入 `complete`，报告退出码只反映展示内容的可用性。行情失败的 partial 页仍有公司速览标题和空价格区。全失败诊断页与同证券同分钟的普通研报共用默认文件名。明确部分可交付的条件、分别处理各模块异常，区分诊断产物路径，向调用者发出稳定状态与退出码。`report.py:218–261,333–368,662–725`、`README.md:167`。

### R2-P1-10 · 新报告的日期校验说明绕过 HTML 转义

`cross_note()` 对 `as_of_mismatch` 和 `time_mismatch` 原样返回 `reason`，随后直接进入多个 HTML 文本节点。`as_of_mismatch` 的说明含来自两个上游的日期片段，新浪直接拼接未校验的日期字段。用普通文本 `A & B` 确认该分支没有 HTML 转义。应在所有渲染位置统一转义，解析上游日期后再生成说明。`report.py:200–215,358–360,621–625`、`crosscheck.py:95–97,119–131`、`adapters/sina_adapter.py:104`。

## README 与测试覆盖

- 来源清单、离线演示、分模块错误可见、双摘要区分 stale、43 项测试及五个 MCP 工具均有本地证据。README 第 9、76 行所称逐项接口与字段口径，HTML 已补财报字段映射和定义，出处表仍缺接口、首抓时间。第 103–107 行的双摘要说明需要明确失败、有效参数和被排除的证据字段。
- README 第 134 行的新浪模式有启动反例，第 172 行的「只作第二意见与故障转移」与显式单源命令及 auto 的唯一可用源路径冲突，第 176 行的「拒绝指数」有 `SZ399001` 反例。第 167 行的 CLI 状态说明应覆盖无效代码、初始化失败及 partial 的退出码约定。
- `tests/test_round1_fixes.py:95–102` 直接调用 `record_error`，未覆盖网关未捕获异常或断言实际失败行。`tests/test_sources.py:82–106` 覆盖同日纯日期和异日，缺同日纯日期对带时区时间；同文件第 169–222 行覆盖部分财报口径，缺有效键配空值、单位不一致和错发行人。`tests/test_core.py:47–55` 只改 `cache_hit`，应补 `cache_state` 的冷热和过期转移、实际 stale 上限、锁故障、配置隔离。CLI 返回码与写文件行为目前也没有套件级断言。
