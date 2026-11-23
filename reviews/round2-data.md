# 第二轮金融数据审查（轻量版）

逐条复核 [第一轮审查](round1-data.md) 正文及工作区更新中的 16 项。仅查阅当前代码、测试、fixtures 和本机 AkShare 源码。离线运行一次 pytest，**42 通过，5 未选中**。未选中的 5 项会替换适配器的 `_fetch`，相关解析分支按代码和测试样本核对。无联网探测、socket 拦截或网络 monkeypatch。下文网关代码路径相对于 `gateway/yanzhi_gateway/`，测试路径相对于 `gateway/`。

## P0

- **P0-1 · PARTIAL — 显式市场与回包身份。** `resolve_symbol` 校验前后缀，保留与 A 股号段一致的显式交易所并规范化别名。`000001.SH`、`SH000001`、`399001.SZ` 会拒绝，裸 `000001` 仍为平安银行。MCP 请求及缓存键使用 `代码.市场`。腾讯校验变量名的市场及代码与字段 2，新浪行情校验变量名的市场及代码，Tushare 主日线和资料校验选中行的 `ts_code`。东财行情只按六位代码选首行，财报仅在 `SECUCODE` 有非空值时检查。新浪财报仅用裸码请求，返回表没有证券身份校验。Tushare 的 `daily_basic` 和 `income` 也未验回包 `ts_code`，附加字段仍可能被归到主表标的。见 `utils.py:33–87`、`server.py:56–70,155–160`、`adapters/tencent_adapter.py:59–77`、`adapters/sina_adapter.py:81–90,144–159`、`adapters/akshare_adapter.py:40–51,134–150`、`adapters/tushare_adapter.py:59–99,123–129,159–165,191–211`。

## P1

- **P1-1 · PARTIAL — B 股和北交所识别。** 沪 B `900901`、深 B `200002` 已拒绝，`920599` 解析为 `.BJ`，深市 `399` 指数已拒绝。`4/8` 仍按首位全部归北交所，`430047` 会得到 `430047.BJ`，代码未查挂牌资格、有效日期或旧新代码。见 `utils.py:56–87`、`tests/test_round1_fixes.py:29–43,118–124`。
- **P1-2 · FIXED — 财报主副源。** 主源以规范代码和 `indicator="按报告期"` 调 `stock_financial_analysis_indicator_em`，来源为 `eastmoney`。新浪副源调 `stock_financial_analysis_indicator`，来源为 `sina`。本机 AkShare 源码分别指向东财 F10 `RPT_F10_FINANCE_MAINFINADATA` 和新浪财务指标页。见 `registry.py:55–68`、`adapters/akshare_adapter.py:134–142,185–191`、`adapters/sina_adapter.py:151–157,216–222`，以及 `.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py:188–260`。
- **P1-3 · FIXED — 旧摘要按位置错配。** 默认主路径已退出 `stock_financial_abstract`。东财按每行报告期和 `EPSJB`、`ROEJQ` 等命名列读取，财务列变序不会交换指标值。日期过滤的独立问题见 P1-R2。见 `adapters/akshare_adapter.py:17–24,134–175`。
- **P1-4 · PARTIAL — 财务指标 ID 和口径。** `FIN_COMPARABLE` 限定五个 ID，比较按同 ID、`definition` 字符串相等及非空共同期进行。两边定义不同时，`skipped` 记录 `definition_differs` 和两源定义，现有测试覆盖。新浪摊薄 EPS、普通 ROE 用独立 ID，未混入加权列，但这些独立 ID 与仅展示指标未进入 `skipped`。两个定义同时缺失仍会通过相等检查。适配器直接复制共享定义，未验证供应商公式，也未在比较入口核对单位和 `period_type`。例如 Tushare `roe` 仍被标成加权，`income.revenue` 仍被标成营业总收入，后者未纳入双源比较。见 `crosscheck.py:30–93,219–257`、`adapters/sina_adapter.py:37–62,179–208`、`adapters/tushare_adapter.py:170–211`、`tests/test_sources.py:212–228`。
- **P1-5 · PARTIAL — 报告期、版本和累计口径。** 东财、新浪将常见日期形式整理成 `YYYYMMDD`，去重、倒序后取最近 N 期。Tushare 也在截取前按原始 `end_date` 排序去重。三源输出 `cumulative`，报告明确收入、利润、EPS 为累计，资产负债率和每股净资产为期末。各源仍保留首条重复记录，未按披露日期和报表版本选择。东财和新浪只验八位数字形状，混合脏日期及共同期空值仍有 P1-R2 的问题。Tushare 未校验或归一化报告期，本机新浪 SDK 还会在网关前执行全列 `dropna()`，可能删掉其他指标仍有值的期。见 `adapters/akshare_adapter.py:152–191`、`adapters/sina_adapter.py:161–176,210–222`、`adapters/tushare_adapter.py:167–169,191–228`、`report.py:519–566`、`stock_finance_sina.py:324–328`。
- **P1-6 · PARTIAL — 行情日期、频率和降级。** 新缓存保留 `fetched_at`，另给 `returned_at`。多源遇到时间不匹配可以继续找下一源，收盘与盘中混合会剔除价格字段。东财 `as_of` 仍是抓取日，同日跨频的成交量、成交额、换手率等仍可比较。任一侧缺时分也会比较，原本的 `ok` 变 `partial`，已有冲突仍是 `conflict`。两侧均缺时间时甚至可能 `ok`。日期判断仍切取字符串前十位。腾讯非法 14 位时间仍能抛出 `ValueError`，绕过只捕获 `AdapterError` 的降级。新浪仅检验日期和时间的形状，非法月份或小时可通过。后续源失败时还可能覆盖先前的时间不匹配原因。见 `server.py:100–129,154–164`、`adapters/akshare_adapter.py:77–86`、`adapters/tencent_adapter.py:132–138`、`adapters/sina_adapter.py:123–132`、`adapters/multi.py:14–27,38–87`、`crosscheck.py:96–156,184–205`。
- **P1-7 · PARTIAL — 同日不同快照。** 两个有效时间戳相差 **超过 300 秒**时返回 `time_mismatch`、`gap_seconds` 和空 `checked`，正好 300 秒仍开始比较。窗口内仍用固定相对阈值比较盘中变动字段。例如同日相差 30 秒，成交量从 1,000 变 1,020 仍会报冲突。缺少最小价位、舍入精度和字段随时间变化的校验规则。现有用例覆盖同日 10 秒和跨日拒比，测试中的 `time_mismatch` 只用于报告渲染。见 `crosscheck.py:14–28,115–182`、`tests/test_sources.py:82–112`、`tests/test_round1_fixes.py:141–163`。
- **P1-8 · PARTIAL — 停牌和无效价。** 东财、腾讯、新浪都拒绝空、零和负现价，`AdapterError` 可触发多源降级。三源仍可将正数旧价标为 `intraday`，新浪未解析样本字段 32，缺少停牌、未开盘、退市等独立状态。Tushare 从过去 30 天取最新日线并标 `close`，仍可返回空或零收盘价，单源路径也没有专门的历史价降级标记。见 `adapters/akshare_adapter.py:48–62`、`adapters/tencent_adapter.py:79–90`、`adapters/sina_adapter.py:33–35,97–108`、`adapters/tushare_adapter.py:46–86,101–108`、`adapters/multi.py:43–52,89–95`。
- **P1-9 · FIXED — 东财成交量转换。** 代码按声明的原始单位「手」乘 100，输出 `shares` 并保留 `raw_unit`。本轮样本没有东财原始 `f5/f6`，结论限于换算实现。见 `adapters/akshare_adapter.py:68–69,83–86,195–197`。
- **P1-10 · PARTIAL — 市盈率口径。** Tushare 单列 `pe_ttm`，页面标 TTM。多源仅在两边 `pe_kind` 均为 `dynamic` 时保留动态 PE 比较。腾讯字段 39 标 `unknown`，仍写入 `pe_dynamic` 并在报告显示为「市盈率(动)」，本地样本不足以确认公式。见 `adapters/tushare_adapter.py:94–99`、`adapters/tencent_adapter.py:97–102`、`adapters/multi.py:17–22`、`report.py:471–473`。
- **P1-R1 · FIXED — 日期与带时区时间相减异常。** 纯日期不会进入时间相减，带时分的无时区值补 `+08:00`。首轮同日日期对盘中时间的案例得到 `partial` 和 `time_note`，现有回归测试通过。可比性缺口仍见 P1-6。见 `crosscheck.py:100–112,140–156,193–205`、`tests/test_round1_fixes.py:105–115`。
- **P1-R2 · NOT FIXED — 混合日期和同键空值。** 东财、新浪丢弃无效日期后仍把短列表 `assign` 回原 DataFrame，有效日期与 `None` 混合会长度失配，新浪 `NaT` 还可能先在 `strftime` 处报错。若最新期主值非空、副值为 `None` 且同一期键存在，再有一个一致的旧期，`period_gap` 仍漏报，结果可为 `ok`。见 `adapters/akshare_adapter.py:152–162`、`adapters/sina_adapter.py:161–175`、`crosscheck.py:238–252,276–283`。
- **P1-R3 · FIXED — 规范证券 ID 加载 fixture。** `600519.SH` 解析为六位码并读取包内 `fixtures/600519.json`，MCP 到 fixture 的报告及财报测试通过。见 `adapters/fixture.py:11,21–29,48–62`、`tests/test_report.py:14–25,96–104`。

## P2

- **P2-1 · NOT FIXED — 演示样本的量价和时间。** `volume=31,245` 与 `amount=4,621,000,000` 仍在。按股得均价 147,895.66 元，超出 1,458.10–1,492.80 元样本区间。三类数据共用周六 `2026-11-21` 的顶层时间，财报最新一期为 `20250930`。报告已有演示标识，两个样本问题仍在。见 `fixtures/600519.json:2–19,31–34`、`adapters/fixture.py:21–69`、`report.py:310–315`。
- **P2-2 · PARTIAL — 报文字段测试。** 已把 `change_pct` 纳入比较，新浪增加了涨跌幅断言。腾讯样本的量 6/36、高 33/41、低 34/42、市值 44/45 仍相等，测试也未单独断言流通市值。成交额仍取字段 37 的整万元，样本字段 35 多出的 3,850 元精度未保留。见 `tests/test_sources.py:12–79`、`adapters/tencent_adapter.py:30–36,91–104`、`crosscheck.py:14–27`。
