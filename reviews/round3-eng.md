# 研值 YanZhi 工程复核 · 第三轮

第二轮遗留 **1 项 P0、9 项 P1**。其中 9 项为 **PARTIAL**，1 项为 **STILL BROKEN**，另有 1 项 **FIXED**。以下编号沿用 [第二轮工程复核](round2-eng.md)。除另行标注，源码位置相对于 `gateway/yanzhi_gateway/`。仅列第二轮 P0/P1 的结论和实证。

在 `gateway` 下设置 `PYTHONPATH=.`，运行一次 `../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`，**47 passed in 1.03s**，退出码 0。使用 fixture 初始化、内存默认缓存、工作区内的独立 pytest 临时目录，禁用字节码写入。其余证据来自离线替身报文、真实 SQLite、受控线程交错和本地 CLI 调用。全程未联网。

## P0

### R2-P0-1 · PARTIAL · 未逐行验证的财报仍按请求证券发布

- 指数子项已验证。`399001`、`SZ399001`、`000300.SH` 和 `510300` 均被拒绝。裸 `000300` 仍按深市代码解释为 `000300.SZ`。东财财报和 Tushare 日线也会拒绝明确返回的错证券代码。`utils.py:53–87`、`adapters/akshare_adapter.py:143–151`、`adapters/tushare_adapter.py:59–68`。
- 请求 `600519.SH` 时，给东财两行财报，较旧的一行 `SECUCODE=600519.SH`、EPS 为 1，最新一行 `SECUCODE=None`、EPS 为 123。身份集合检查先丢弃空代码，之后日期选择仍处理全部行。实际成功响应和第二次热缓存命中都将最新一期 EPS 123 归给 600519。Tushare 财报主表的身份检查也使用 `dropna()` 后的集合，接着处理原表。另实测同一证券前一交易日的 `daily_basic.pe_ttm=55` 会被发布在当日收盘快照中，合并前只查代码。`adapters/akshare_adapter.py:145–177,181–194`、`adapters/tushare_adapter.py:69–86,100–114,163–194`、`server.py:100–132`。

## P1

### R2-P1-1 · PARTIAL · 日期与带时区时间已可比较，东财仍把请求日当成交易日

- 同日纯日期与 `10:00:00+08:00` 的比较实测返回 `partial`，包含 `time_note`。只有两侧都解析出时分时才做时差计算。腾讯坏时间返回空串。`crosscheck.py:100–112,140–156,193–205`、`adapters/tencent_adapter.py:132–141`、`gateway/tests/test_round1_fixes.py:105–115`。
- 东财仍用请求当天作 `as_of`。模拟 11 月 23 日开盘前取得上一交易日的快照，与时间明确为 11 月 20 日收盘的同价快照比较，结果为 `as_of_mismatch`。请求日替代交易日会把实际同一交易日的快照判成异日，并让旧报价显示为当天数据。`adapters/akshare_adapter.py:77–86`、`crosscheck.py:96–97,124–138`。

### R2-P1-2 · PARTIAL · 不可比字段仍从核验覆盖中消失

- 东财成交量 100 手实测转换为 10,000 股。一期相等、另一期一侧为空的财报实测返回 `partial`。HTML 也已将统计文案改为「参与双源核对」。`adapters/akshare_adapter.py:68,86`、`crosscheck.py:248–265,289–296`、`report.py:493–495,551–563`。
- 报价种类或 PE 口径不同，`_comparable_quotes` 从两侧一起删字段。比较器跳过两侧均缺的字段，结果不含这些跳过项。东财有动态 PE、腾讯 PE 口径未知的组合无法从校验结果看出 PE 因口径被排除。比较器直接传入 NaN 对有限价仍可报 `ok`，财报数值路径也只检查 `None`。`adapters/akshare_adapter.py:71–72`、`adapters/tencent_adapter.py:100–101`、`adapters/multi.py:14–27,68–74`、`crosscheck.py:162–191,248–275`。

### R2-P1-3 · PARTIAL · 财报回退列被丢弃，同名口径单位仍可错配

- 新浪配置给摊薄 EPS、非加权 ROE 分配独立 ID，Tushare `roe` 实测进入 `roe_unverified`。比较器已跳过缺定义的指标。`adapters/sina_adapter.py:39–57`、`adapters/tushare_adapter.py:196–208`、`crosscheck.py:219–246`。
- 新浪用 `fallback[0]` 查数据列，该值是 `eps_diluted` 或 `roe_simple`，取值又用显示名 `fallback[1]`。只含「摊薄每股收益」和「净资产收益率(%)」有效值的模拟财表实测返回空指标。另以相同定义、不同单位和相同数值测试比较器，仍返回 `ok`，差异单位不会阻止核验结论。`adapters/sina_adapter.py:185–214,232–233`、`crosscheck.py:227–246,267–285`。

### R2-P1-4 · PARTIAL · 坏响应仍可穿透备援并漏记失败

- 东财财报现在可以保留合法日期并过滤空日期。网关正常捕获的 `AdapterError` 实测产生 `SOURCE_ERROR` 和失败行。Tushare 已在 `income` 未取得时缩短端点标注。`adapters/akshare_adapter.py:153–165`、`server.py:136–164,179–198`、`adapters/tushare_adapter.py:236–255`。
- 东财行情缺「代码」列，实际抛出 `KeyError`，可用次源调用数和 manifest 条目数均为 0。财报缺整列 `REPORT_DATE` 同样在捕获范围之外。有合法证券和日期但无可用指标的东财财报则实测作为成功返回并热命中缓存，即使备用财报可用。Tushare 拒绝 `daily_basic` 或 `income` 时也实测无降级标记，行情端点仍显示 `daily+daily_basic`。`adapters/akshare_adapter.py:43–49,153–194`、`adapters/multi.py:43–49,123–155`、`server.py:100–113,136–164,184–198`、`adapters/tushare_adapter.py:71–86,108–114,210–255`。

### R2-P1-5 · PARTIAL · 供数失败源仍被重复请求，auto 仍跳过可用行情源

- `sina` 已注册。异日次源现在会被跳过，报价探针证实继续使用第三源。财报比较也会在 `no_overlap` 后继续。`registry.py:19–25`、`adapters/multi.py:56–81,136–155`。
- A 失败、B 和 C 成功时，报价实测调用数仍为 2/1/1。主源超时会在校验轮再次等待。模拟 AKShare 不可用时，auto 仍直接返回 fixture，腾讯和新浪在提前返回之后才组装。`adapters/multi.py:43–65,123–146`、`registry.py:42–68`。

### R2-P1-6 · PARTIAL · 缓存仍可覆盖新行情、阻断实时取数或混用配置

- **写入顺序。** SQL 用写入时的 `time.time()` 比较 `created_at`。实测旧写入时间会被拒绝，但先写 `10:00` 的价格 200、再写迟到的 `09:59` 的价格 100，热读得到 100。`cache.py:67–83`、`server.py:100–113`。
- **读取结构及故障。** 损坏的 JSON 实测变为 miss。但能解码且缺 `endpoint` 的行同时通过热读和 stale 检查，随后在组装溯源时抛 `KeyError`。带 `endpoint` 的空 `data` 也能被当成成功的行情命中。将锁等待设为 0 后，SQLite 读锁实测阻止 loader，写锁实测丢弃已返回的实时结果，两次均未入账。Tushare 用规范代码写 `data.symbol`，命中时却与六位代码比较，两次相同的合法 Tushare 请求均为 miss。TTL 仍按类别固定，stale 行龄按入库时刻计算。`cache.py:40–65,91–100`、`server.py:28–29,46–53,69–119`、`adapters/tushare_adapter.py:88–92,136–138,244–246`。
- **源指纹。** 改 schema 版本或环境变量 token 均实测得到不同键，token 未明文入键。实现只拼接源名并读取当前环境变量。两个显式持有不同 token 的实际 Tushare 实例得到同一键，适配器类别及实例配置也未进入指纹。`server.py:30–43,56–58`、`adapters/tushare_adapter.py:24–41`。

### R2-P1-7 · PARTIAL · 双摘要排序稳定，证据仍缺容差内的次源值与失败原因

- 调换两条同参数但不同证据的记录顺序，双摘要保持一致，重复记录会改变双摘要。单独改变 `checked`、次源端点、次源时点或冲突值，实测改变证据摘要。数据摘要可保持一致。`provenance.py:71–113,165–186`、`gateway/tests/test_round1_fixes.py:66–92,127–138`。
- 同一主源价 100，实际经多源流程分别核对次源价 99.9 与 100.1，双摘要完全相同。容差内的次源值没有进入比较结果。只改变降级和不可比原因同样得到相同摘要。主源单位及字段口径也未进入证据摘要。失败行只吸收错误类，同一个证券以 `SH600519` 和 `600519.SH` 请求失败时仍写入不同参数。`crosscheck.py:162–205`、`provenance.py:71–113,150–175`、`server.py:132–142,154–164,186–198`、`report.py:318–323,633–645`。

### R2-P1-8 · STILL BROKEN · 调用仍能串入另一轮，导出没有统一快照

受控线程让旧轮行情阻塞在 loader，调用 reset 后放行，旧调用实测进入新 `run_id`。另外在导出算完 `data_digest` 后插入失败，导出中的调用数和条目已含失败，`data_digest` 仍为空运行摘要。两个问题均直接影响调用归属和复核结果。`server.py:24–26,131–138,238–248`、`provenance.py:165–186,195–208`。

### R2-P1-9 · PARTIAL · CLI 异常退出码已修复，诊断重试仍可覆盖研报

- 离线 CLI 子进程成功时退出 0，无效代码、全失败诊断和写文件异常均退出 2。注入单模块业务失败后直接调用 CLI 的 `main()`，生成部分报告并返回 1。写文件异常输出 `status: failed`，无 traceback。全空财报及 stale/降级已有状态分支。`report.py:238–270,716–744`。
- 固定到同一分钟，两次默认路径调用分别生成成功研报和全失败诊断页。实测第二次返回 2 并覆盖第一次的 `reports/600519-20261123-1001.html`。注入行情 `KeyError` 时虽然返回 2，仍会在尝试可用公司资料之前结束，且未生成报告。`report.py:218–235,681–699,722–736`。

## 已关闭

### R2-P1-10 · FIXED · 日期校验说明已统一转义

`as_of_mismatch` 和 `time_mismatch` 的原因均通过 `esc()` 后插入 HTML。包含尖括号和 `&` 的日期比较原因实测已转义，完整报告回归测试覆盖带 HTML 标记的原因。新浪也先验证日期和时间格式。`report.py:200–215,368–369,638–645`、`adapters/sina_adapter.py:123–129`、`gateway/tests/test_round1_fixes.py:141–164`。
