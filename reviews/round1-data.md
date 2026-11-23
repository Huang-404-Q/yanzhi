# A 股插件数据正确性审查

审查日期 2026-11-23。覆盖行情、证券身份、财报口径、交叉校验和时间语义。证据来自仓库代码、`gateway/tests`、`gateway/fixtures`、本机 AkShare 1.20.65 源码和现存 SQLite 快照。全程离线。首轮快照中 36 个现有测试通过，SQLite 测试连接使用内存，数据路径另以受控输入复现。P0–P2 条目的行号对应首轮快照。审查期间工作区发生并行改动，后续复核结果见「工作区更新复核」。标有「疑似」的上游口径仍需原始响应确认。

## P0

### P0-1 显式市场被丢弃，可返回并校验另一只证券

- **位置** `gateway/yanzhi_gateway/utils.py:13–38`、`gateway/yanzhi_gateway/server.py:35,106–135`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:44–51`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:22,43–44,53–70`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:30–42,55–57`。
- **问题** 市场前缀和后缀在入口被剥离。后续请求、缓存与校验只使用六位数字。腾讯虽定义内部代码字段 2，但没有校验。新浪没有校验响应变量名里的市场和代码。回包可被标成请求的证券。
- **证据** `000001.SH`（上证指数）被重写为 `sz000001` / `000001.SZ`（平安银行）。`SH000001` 经过同样的归一化。即使指数超出 A 股产品范围，这一输入也会转为另一证券的查询，并与平安银行共用同一缓存键。离线把两份 `600519` 报文交给请求 `000001` 的腾讯和新浪适配器，两者均返回 `symbol=000001, name=贵州茅台`。
- **修法** 在入口保留交易所、代码和证券类别，验证显式标记及其一致性。按证券主数据解析裸代码，对不支持或有歧义的标的返回结构化错误。缓存和比对使用同一规范证券标识。腾讯校验变量名和字段 2，新浪校验变量名，东财选取代码和市场均匹配的行。

## P1

### P1-1 北交所规则过宽，沪市 B 股被路由到北交所

- **位置** `gateway/yanzhi_gateway/adapters/tencent_adapter.py:30–44`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:14,30–31`、`gateway/yanzhi_gateway/utils.py:24–38`、`gateway/tests/test_sources.py:222–226`。
- **问题** 仅以首位分类，`4/8/9` 全部视为北交所。`920` 方向正确，历史 `4/8` 代码仍需确认挂牌市场、旧新代码及有效日期。深圳 B 股 `200xxx` 能通过输入校验，腾讯、新浪与 Tushare 的路由随后报错。上海 B 股 `900xxx` 则误路由北交所。
- **证据** 离线得到 `900901 → bj900901 / 900901.BJ`。本机 Tushare 的 `tushare/util/format_stock_code.py:49–57` 返回 `900901.SH`、`200002.SZ`、`920599.BJ`。AkShare 的 `stock/quote/stock_zh_b_sina.py:131–139` 也以 `sh900901` 为沪 B 示例。现有用例仅覆盖 `600519`、`000001`、`300750`、`830799`。
- **修法** 用带类别、上市状态和生效日期的证券主数据解析。A 股接口统一拒绝 B 股。如另行支持 B 股，保存其独立证券标识和报价币种（沪 B 美元、深 B 港币），并按接口确认金额单位与成交计量。为北交所旧代码、新代码和全国股转代码建立不同的用例。

| 输入首位 | 腾讯 / 新浪与 Tushare 当前结果 | 判断 |
| --- | --- | --- |
| `6` | `sh` / `.SH` | 沪 A 正常方向，含 `688` 科创板。代码类型仍需校验。 |
| `0` | `sz` / `.SZ` | 深 A 正常方向，沪市指数等带交易所的同号输入触发 P0-1。 |
| `3` | `sz` / `.SZ` | `300/301` 创业板方向正确。`399xxx` 等指数应在 A 股入口拒绝。 |
| `4`、`8` | `bj` / `.BJ` | 可覆盖部分北交所历史代码，首位不足以判断是否北交所上市。 |
| `9` | `bj` / `.BJ` | `920xxx` 方向正确。`900xxx` 沪 B 路由错误。腾讯与新浪的北交所实时覆盖和历史代码兼容性疑似因源而异，本地无原始样本。 |

### P1-2 财报默认的两条链路实际同属新浪，摘要还固定请求沪市

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:118–124,148–156`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:89–105`、`gateway/yanzhi_gateway/registry.py:50–63`、`gateway/yanzhi_gateway/adapters/multi.py:112–128`、`gateway/pyproject.toml:11–13`。
- **问题** 本机版本中，主财报使用的 `ak.stock_financial_abstract` 来自新浪，副财报 `ak.stock_financial_analysis_indicator` 也来自新浪。两个接口可核查发布链路之间的差异，但当前 `akshare` / `sina` 标签无法体现供应商相同。摘要实现还把所有证券拼成 `sh{symbol}`。
- **证据** 已安装的 `.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py:101–118,188–231,235–260` 显示摘要访问 `quotes.sina.cn`，指标访问 `money.finance.sina.com.cn`，真正的东财函数 `stock_financial_analysis_indicator_em` 另有入口。离线拦截摘要 HTTP 调用，`000001` 发出的 `paperCode` 为 `sh000001`。深市和北交所实际会收到空数据、错误或其他响应，缺原始回包，具体结果为疑似。历史快照 `.yanzhi/rep-live2.db` 的财报记录也只有 `akshare / stock_financial_abstract` 对 `sina`，快照不能证明数据独立。
- **修法** 将供应商与 SDK 分开记入 provenance。财报主源接真实东财报告期接口，传入经过验证的交易所标识。只有独立供应商、证券相同且口径匹配的数据才计为双源校验。同供应商的两个端点可记录为同源复核。

### P1-3 摘要依赖按行位置拼接，指标变序时静默错位

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:121,134–145`、`.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py:119–132,180–185`。
- **问题** 本机摘要依赖只取首期 `item_title`，以每一期默认行索引拼接 `item_value`。后续报告增删或调换指标时，标题和值可错配，网关收到的表已丢失各期原始标题。
- **证据** 通过该依赖的真实解析器注入两期报文。首期 EPS 10、ROE 20，次期先列 ROE 30、再列 EPS 40。网关输出次期 EPS 30、ROE 40。当前供应商真实报文是否出现过变序为疑似。
- **修法** 使用每期自己的指标 ID 或标题对齐，再按报告期组合。加上乱序、缺行和重复标题样本。若更换为东财主源，继续对新接口验证指标 ID 和报告期的绑定。

### P1-4 财报按子串匹配，EPS、ROE 和每股净资产跨口径比较

- **位置** `gateway/yanzhi_gateway/crosscheck.py:32–48,61–94`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:11–25,134–145`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:107–142`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:132–155,158–170`。
- **问题** 当前匹配取行序中第一个命中子串的标题，缺少确定的指标 ID 和口径。新浪对每一期分别取第一个有值的候选，一个序列可以混用多个口径。字段 `净利润` 也可命中扣非净利润、净利润增长率等派生项。
- **证据** `.yanzhi/rep-live2.db` 的 `20260930` 主财报含 `净资产收益率(ROE)=24.47`、`摊薄净资产收益率=23.770759`、`净资产收益率_平均=24.995001`。主源有 `毛利率=89.581093`，校验仍报 `gross_margin` 缺失。较早的 `rep-live.db` 记录 EPS 51.53 vs 53.3702（相对差 3.448%），较后的快照无 EPS 冲突。快照未保存选中副源字段，无法由差值单独认定冲突原因。离线把 `每股营业总收入` 排在 `营业总收入` 前，校验把 12 元/股与 80 元比较，生成 85% 假冲突。
- **修法** 使用「供应商字段 ID → 指标、单位、会计口径、期间类型」的精确映射。保留原始标题和每格命中的具体字段。不同口径保留各自的值，标记不可比。单位明确到元/股、百分数、金额元。单位未确认时，保留原始值并跳过比对。

| 指标 | 当前对齐 | 审查结论与应匹配口径 |
| --- | --- | --- |
| EPS | 新浪先加权，缺失回退摊薄，均写成基本 EPS。校验还接受 `每股收益_调整后`。 | 基本 EPS 通常基于归母普通股利润和加权平均普通股数。供应商名为「摊薄」的数值可能使用期末股数，也可能指会计稀释 EPS，具体公式疑似。确认分子分母后再与基本 EPS 对齐。 |
| ROE | 新浪先加权，缺失回退普通 ROE。主源第一个含 `净资产收益率` 的指标胜出。Tushare 用 `roe` 进入同槽。 | 加权、摊薄、期初期末均值及扣非各有公式，按独立 ID 比较。普通 ROE 名称本身不足以确认公式。 |
| 毛利率 | 主源接受 `毛利率`，跨源只识别 `销售毛利率`。 | 在确认营业收入、营业成本的范围相同后做精确别名映射。银行等行业无适用毛利率时记录不适用。 |
| 销售净利率 | 两侧同名即比较，Tushare 用 `netprofit_margin`。 | 核实净利润采用合并口径还是归母口径，分母采用营业收入还是营业总收入。 |
| 资产负债率 | 主源与新浪标签可命中，Tushare 用 `debt_to_assets`。 | 百分数直接比较，前提是会计主体、报表范围和期末时点相同。样本为百分数，未发现应额外乘 100 的证据。 |
| 每股净资产 | 新浪优先调整后，缺失回退调整前。主源还有期末股数和最新股数等变体。 | 区分调整前后、归属于普通股的权益范围和期末/最新股本。以元/股单独存储。 |
| 收入与净利润 | `营业收入/营业总收入` 和 `净利润/归母净利润` 分别合并。Tushare 把 `income.revenue` 写为「营业总收入」。 | 保留营业收入与营业总收入、合并净利润与归母净利润的差异，验证 Tushare 的对应原始字段。 |

### P1-5 最新报告期和单季口径可被校验结果掩盖

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:127–139`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:97,107–133`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:132–169`、`gateway/yanzhi_gateway/crosscheck.py:61–109`、`gateway/yanzhi_gateway/report.py:305–337`。
- **问题** 主摘要路径和 Tushare 对固定长度日期字符串倒序，新浪对 `日期` 倒序。对正常、唯一、格式统一的报告期，最新在前。日期合法性、混合格式、同日多版本及缺期没有系统处理。新浪/Tushare 先 `head(periods)` 后建字典，重复期占名额，同期后遍历值覆盖前值。已安装的新浪指标依赖还先执行全列 `dropna()`，可能丢掉其他所需指标仍有值的期。校验只取非空交集，只要一个指标有共同期，就不报告它的其他缺期。
- **证据** 主源 EPS 有 `20260930=5, 20260630=2`，副源只有 `20260630=2`，离线返回 `ok`，只检查半年报。fixture 的半年营业总收入 893.89 亿元、三季度期末 1266.32 亿元、一季度 514.05 亿元，按年初至期末累计示例则 Q3 单季为 372.43 亿元。表头只列日期，很容易当作各季值直接并列。依赖另有东财「按报告期」与「按单季度」的不同接口分支，见 `stock_finance_sina.py:188–231,324–330`。
- **修法** 先归一化、校验和去重，再截取最近 N 个唯一报告期。按披露日期与报表版本选择合并报表，标注缺失期及最新期校验覆盖。把收入、利润和现金流标为累计或单季，EPS、ROE 等带上其计算区间，净资产和负债率标为期末。仅对可加总的流量同年相减推单季，有缺期时保留缺失。比例按对应分子分母重算。

### P1-6 抓取日期被当成行情日期，Tushare 同日跨频或缺时间仍进入比较

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:44,69–80`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:90,112–117`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:72–77`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:44–62,88–95`、`gateway/yanzhi_gateway/crosscheck.py:28–29,113–136`、`gateway/yanzhi_gateway/adapters/multi.py:38–59`、`gateway/yanzhi_gateway/server.py:38–56,59–84`、`gateway/yanzhi_gateway/report.py:262`。
- **问题** 东财以抓取当天的中国日期充当行情日。周末、盘前、停牌及供应商延迟时，观察日可能晚于数据日。腾讯非 14 位数字回退机器本地日期，非法 14 位日期可能抛出 `ValueError`，跳过多源中捕获 `AdapterError` 的正常降级。新浪直接拼接字段。跨日判断只切字符串前 10 位且要求两侧均非空，缺少可解析性、时区和日频/盘中语义。缓存回包重新生成 `fetched_at`，会把本次返回时刻标成抓取时刻。
- **证据** 离线用腾讯 `broken` 时间得到运行当天日期，非法月份抛 `ValueError`，新浪 `broken` 时间产生 `2026-11-23Tbroken+08:00`。Tushare `2026-11-23` 与 `2026-11-23T14:00:00+08:00` 被直接比较，与 `2026-11-20T14:00:00+08:00` 返回 `as_of_mismatch`，与 `None` 又直接比较。首个可取副源旧日时返回 `as_of_mismatch`，即使排在下一位的新浪同日可比。
- **修法** 保留供应商快照时间、交易日、频率/交易时段、原始采集时间及缓存返回时间。缺行情时间时标未知，别名与校验用统一解析后的中国交易日。日频只和同交易日的收盘快照对齐比较。副源日期、频率不合格时记录原因，继续尝试下一来源。收盘价回退需保留历史交易日和明确的收盘价状态。

| 路径 | `as_of` 和校验覆盖 |
| --- | --- |
| 腾讯正常 / 新浪正常 | 源端日期时间，按 +08:00 解释，秒级。当前未声明是最后成交还是供应商快照更新时间。 |
| 东财正常 | 使用 `datetime.now(CST).date()`，是本地获取日期，源端行情时刻和交易日未知。 |
| Tushare `daily` | 最新一条日线的 `trade_date`。在 `auto` 下任一方向进入多源比较时，两个有效且真实交易日若不同，比较会被拒绝。两侧同日、任一缺日期、伪造日期恰为同日仍可比较。 |
| 独立适配器、报告和缓存 | `tushare`、`akshare`、`tencent`、`fixture` 独立模式无第二源。报告复用 MCP 的 `get_quote`。新鲜缓存和陈旧回退重放之前的校验结果，后者另标降级。 |
| 财报与公司资料 | 财报多源按报告期交集，正常可跨不同最新期核查历史交集。样本 fixture 财报却沿用行情的顶层时间，资料各路径常使用获取日。财报期末不等于实际披露时点。 |

### P1-7 固定阈值忽略盘中时间差和数值分辨率

- **位置** `gateway/yanzhi_gateway/crosscheck.py:11–25,80–92,142–161`、`gateway/yanzhi_gateway/adapters/multi.py:27–59`、`gateway/tests/test_sources.py:12–36,51–79,82–107`。
- **问题** 多源串行取样。同日即比较所有字段，价格、高低、累计量/额、换手和市值会随盘中时刻变化。用 `|a-b|/max(|a|,|b|,1e-9)`，比率阈值 5% 指相对差异。0.03% 与 0.04% 只差 0.01 个百分点但相对差 25%，90% 与 86% 相差 4 个百分点仍通过 5% 阈值。PE/PB 实际用 2%，财报 EPS/每股净资产用 2%。
- **证据** 仓库两个样本快照相隔 180 秒，价、量、额差分别为 0.0661%、0.7518%、0.7468%，结果为 `partial` 且无冲突。模拟同日差 30 秒，价不动，量从 1000 到 1005 返回 `ok`，到 1020 返回 `conflict`。异时点误报取决于该窗口的成交与价格变化。
- **修法** 引入时间差门槛。先对齐证券、交易日、时段、频率和字段口径。对超窗或时间未知的变动字段给出不可比状态，尽量并行取样或对齐到同一成交快照。同步样本的价格按最小价位与源端舍入设绝对误差下限，成交量/额按原始单位精度、收盘定稿状态和同步实测设容差。0.5%/1% 可作为初筛，超过最小价位的差异仍应可见。比率按业务意义设百分点容差及相对容差，低基数和正负号分别处理。昨收、开盘等相对稳定字段可分开校验，除权日先统一参考价定义。

### P1-8 停牌、退市及未开盘没有可识别的行情状态

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:48–74`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:59–66,68–90`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:23–24,45–77`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:44–58,102–110`、`gateway/yanzhi_gateway/adapters/multi.py:27–33`。
- **问题** ST、*ST 本身不改变证券代码路由，名称照传，缺少状态字段。东财只要存在代码对应行，价格缺失也返回成功。腾讯与新浪拒绝空价、零价，正的旧价却可正常返回。新浪样本字段 32 为 `00`，目前被忽略，状态枚举未离线确认。Tushare 取过去 30 个自然日内最近一条日线，若有旧日线便返回旧收盘，过窗时无行情。代码未识别停牌、休市、未开盘、退市或退市整理期。
- **证据** 模拟东财返回价格空、成交量 0 的 ST 行，结果 `price=None, degraded=False`，多源将其选为服务主源。已退市或长期停牌证券从东财现货表消失时会触发错误和后续回退，能否取得旧价或历史财报取决于各源覆盖，具体返回为疑似。
- **修法** 使用证券主数据和交易日历，输出可识别的交易状态、最后有效交易日、价格类型。无有效价格时进入有标签的回退或无行情状态。区分停牌和无行情，保留 ST 交易状态。对退市证券只在请求历史且身份明确时提供有日期的历史记录。

### P1-9 疑似东财成交量漏做手转股

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:60–62,74–81`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:78–79`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:64–65`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:80–86`、`.venv/Lib/site-packages/akshare/stock/quote/stock_hist_em.py:22–44,99–103`。
- **问题** 东财列表 `f5` 经 AkShare 重命名为「成交量」并原数值传出，网关再原样输出。其余三条路径的 `volume` 按股输出。若该列表的 `f5` 为手，默认主源会把股数低报 100 倍并与正常副源冲突。
- **证据** 已确认本机 AkShare 不做换算，网关也未给该字段标单位。现存行情快照全部由腾讯提供，缺东财现货原始 `f5/f6` 快照，无法用东财样本完成单位闭环。fixture 本身的手/股错误列在 P2-1，无法用它替代东财原始证据。
- **修法** 保存同一证券、同一快照的东财 `f5/f6` 与腾讯或新浪原文。用成交额除规范成交股数后的均价与当日高低区间核对。确认 `f5` 为手后按源契约乘 100，加上原始单位、规范单位与断言。

### P1-10 市盈率来源口径混用

- **位置** `gateway/yanzhi_gateway/adapters/tencent_adapter.py:25,81`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:64,79`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:82–85`、`gateway/yanzhi_gateway/crosscheck.py:21`、`gateway/yanzhi_gateway/report.py:213`。
- **问题** Tushare 明确用 `pe_ttm` 填 `pe_dynamic`，报告统一显示「市盈率(动)」，交叉校验再以 2% 阈值比较。东财列名为「市盈率-动态」。腾讯字段 39 在样本仅标 `pe`，疑似为 TTM 或其他口径，离线材料不足以确认公式，也不足以认定某个替代下标。
- **证据** 离线 Tushare `daily_basic.pe_ttm=11` 输出 `pe_dynamic=11`。腾讯模拟报文字段 39 为 21.86，`test_sources.py:39–48` 对该值和口径无断言。
- **修法** 透出 `pe_ttm`、`pe_dynamic` 及必要时的静态市盈率，只比较同口径。先用有已知估值公式和不同市盈率值的完整原始样本确认腾讯字段。无法确认时保留供应商原标签。

## P2

### P2-1 600519 fixture 的成交量与其余字段差 100 倍，固定时间也混用

- **位置** `gateway/fixtures/600519.json:2–19,31–33`、`gateway/yanzhi_gateway/adapters/fixture.py:11,20–37,46–62`、`gateway/tests/test_core.py:104–112`。
- **问题** 按实时适配器的股数契约消费该 demo，成交均价严重失真。fixture 行情、资料和财报还共用同一个顶层时间。
- **证据** 4,621,000,000 元 / 31,245 股 = 147,895.66 元/股，远超样本的 1,458.1–1,492.8 元。若视 31,245 为手并乘 100，均价为 1,478.96 元/股，落入区间。`2026-11-21` 是周六，又被作为最新报告期 `20250930` 的财报 `as_of`。现有 fixture 测试只验证价格、报告期列表和键集合。
- **修法** 将合成行情量改为 3,124,500 股，为各数据类型设置语义正确的样本时间，并断言均价区间与单位。

### P2-2 报文测试存在等值盲区，多个可能错位的字段未经独立样本证实

- **位置** `gateway/yanzhi_gateway/adapters/tencent_adapter.py:22–27,68–97`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:22–24,55–83,146–149`、`gateway/tests/test_sources.py:12–79`、`gateway/yanzhi_gateway/crosscheck.py:12–25`。
- **问题** 测试只断言部分字段。腾讯样本的量位 6/36、高 33/41、低 34/42、流通/总市值 44/45 分别相等或重复，用它无法检测这些位交换。两源涨跌幅都可得但未纳入校验。字段 35 中有精度更高的成交额，当前解析只用 37 的整数万元。
- **证据** 逐字段核对见下表。腾讯 37 换出 6,641,790,000 元，与字段 35 的 6,641,793,850 元差 3,850 元，符合万位精度。新浪量为 4,632,126 股，金额为 6,691,763,646 元。两个样本的均价均落入日内区间。现有证据支持主流沪 A 样本的换算与字段位置，重复位只证明本样本相容。
- **修法** 增加流通市值小于总市值、重复字段可区分、价格状态不同的原文样本和字段断言。保留源端原始精度。涨跌幅可先用价格和同口径参考昨收做单源恒等核对，再在时间对齐时做双源比较。

| 字段 | 腾讯下标与换算 | 新浪下标与换算 | 离线核对 |
| --- | --- | --- | --- |
| 证券名称、代码 | 1 名称，2 代码未使用 | 0 名称，代码在变量名 | 样本为贵州茅台 600519，身份缺校验见 P0-1。 |
| 现价、昨收、今开 | 3、4、5，元/股 | 3、2、1，元/股 | 现价 1436.69 / 1435.740，昨收均 1485.75，今开均 1475.35。注意今开/昨收两报文顺序不同。 |
| 日内最高、最低 | 33、34，元/股。41、42 在样本重复 | 4、5，元/股 | 两源均为 1478、1428。新浪 6、7 为买/卖报价，未被误用。 |
| 涨跌额、涨跌幅 | 31 元/股、32 百分数 | 以 3 和 2 计算涨跌幅，乘 100，未输出涨跌额 | 腾讯 -49.06、-3.30%，与样本现价、昨收一致。新浪样本约 -3.366%。 |
| 成交量 | 6 手 × 100，样本 36 也是 45,973 手，字段 35 含重复量 | 8 股，原值 | 分别 4,597,300 / 4,632,126 股，均通过量额价检查。 |
| 成交额 | 37 万元 × 10,000 | 9 元，原值 | 分别 6,641,790,000 / 6,691,763,646 元，字段 35 佐证腾讯量级。 |
| 换手率 | 38 百分数 | 置空 | 0.37%。按 fixture 的流通股本和腾讯样本股数估计约 0.366%，只能作量级校验。 |
| 市盈率、市净率 | 39、46，倍数 | 置空 | 样本 21.86、6.62，缺独立断言，市盈率口径见 P1-10。 |
| 流通市值、总市值 | 44、45，亿元 × 100,000,000 | 置空 | 样本均为 1,795,980,000,000 元。不能区分 44/45 是否反序，也不能验证其他市场报文布局。 |
| 源端时间、状态 | 30 拼成北京时间 | 30 日期、31 时分秒，32 未消费 | 标准样本的两个时间均可还原，异常值见 P1-6。 |

Tushare 补充核对见 `gateway/yanzhi_gateway/adapters/tushare_adapter.py:57–95,102–117,186–188`。日线 `vol` 以手 × 100，`amount` 以千元 × 1,000，`daily_basic` 的总/流通市值以万元 × 10,000，资料路径的股本按万股 × 10,000。模拟输入 200 手、2,010 千元、300/200 万元，输出 20,000 股、2,010,000 元、3,000,000/2,000,000 元，算术正确。仓库没有 Tushare 原始 API 样本验证供应商返回格式。日频价格用 `close`，`pct_chg` 原样透出。除权参考 `pre_close` 与其他源 `昨收` 的同义性需以除权日样本确认。

## 离线复现

从仓库根目录在 PowerShell 7 运行。以下命令使用现有 `.venv`，通过 stdin 执行，不创建脚本、字节码、pytest 缓存或 SQLite 文件。

### 1. 现有测试

首轮运行结果 `36 passed`。把 pytest 临时路径 fixture 与 SQLite 连接替换为内存的用例只验证缓存逻辑，物理文件及 SQLite 文件锁行为未纳入本次验证。

```powershell
$env:PYTHONPATH=(Resolve-Path gateway).Path
$env:YANZHI_ADAPTER='fixture'
$env:YANZHI_CACHE=':memory:'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
@'
from pathlib import Path
from types import ModuleType
import socket, sqlite3
import pytest
real_connect = sqlite3.connect
connections = {':memory:': real_connect(':memory:')}
def in_memory(path, *args, **kwargs):
    return connections[str(path)]
@pytest.fixture
def tmp_path():
    connections['cache.db'] = real_connect(':memory:')
    try:
        yield Path('.')
    finally:
        connections.pop('cache.db').close()
def offline(*args, **kwargs):
    raise AssertionError('offline audit attempted network access')
sqlite3.connect = in_memory
socket.create_connection = offline
socket.socket.connect = offline
plugin = ModuleType('audit_memory_fixture')
plugin.tmp_path = tmp_path
raise SystemExit(pytest.main(['-q','--tb=line','-p','no:cacheprovider','-p','no:tmpdir','gateway/tests'], plugins=[plugin]))
'@ | .venv/Scripts/python.exe -B -
```

### 2. 数据口径与降级探针

首轮结果包括 `000001.SH → 000001.SZ`、错误证券回包被接受、摘要向新浪发 `sh000001` 且发生指标互换、仅半年报重叠却返回 `ok`、Tushare 跨真实日期拒比但同日盘中直接比较。并行改动后，个别探针会报告输入被拒绝、口径结构改变或新的异常。东财手转股、腾讯市盈率字段及北交所供应商实时覆盖仍需要原始上游响应。

```powershell
$OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8='1'
$env:PYTHONPATH=(Resolve-Path gateway).Path
$env:YANZHI_ADAPTER='fixture'
@'
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json, runpy, socket, sqlite3
from io import BytesIO

def offline(*args, **kwargs):
    raise AssertionError('offline audit attempted network access')

socket.create_connection = socket.socket.connect = offline
import akshare as ak
import pandas as pd
from yanzhi_gateway.adapters.akshare_adapter import AkshareAdapter
from yanzhi_gateway.adapters.base import AdapterResult, DataAdapter
from yanzhi_gateway.adapters.multi import MultiSourceAdapter
from yanzhi_gateway.adapters.sina_adapter import SinaAdapter
from yanzhi_gateway.adapters.tencent_adapter import TencentAdapter, market_prefix
from yanzhi_gateway.adapters.tushare_adapter import TushareAdapter
from yanzhi_gateway.crosscheck import compare, compare_financials
from yanzhi_gateway.utils import normalize_symbol, to_ts_code

samples = runpy.run_path('gateway/tests/test_sources.py')
tencent, sina = TencentAdapter(), SinaAdapter()
tex, sn = samples['_tencent_payload'](), samples['_sina_payload']()
def quote(adapter, sample, symbol='600519'):
    with patch('urllib.request.urlopen', return_value=BytesIO(sample.encode('gbk'))):
        return adapter.get_quote(symbol)
def attempt(call):
    try:
        return call()
    except Exception as exc:
        return f'{type(exc).__name__}: {exc}'
t, s = quote(tencent, tex), quote(sina, sn)
diffs = {k: round(100*abs(t.data[k]-s.data[k])/max(t.data[k],s.data[k]),4) for k in ('price','volume','amount')}
print('quote samples:', t.data['volume'], s.data['volume'], diffs, compare(t.data,s.data,primary_as_of=t.as_of,secondary_as_of=s.as_of)['status'])
fix=json.loads(Path('gateway/fixtures/600519.json').read_text(encoding='utf8'))['quote']
print('fixture amount/share:', *(round(fix['amount']/(fix['volume']*mult),2) for mult in (1,100)))
wrong = [attempt(lambda: quote(adapter, raw, '000001').data['name']) for adapter, raw in ((tencent,tex),(sina,sn))]
print('routing:', [(symbol,attempt(lambda:(market_prefix(normalize_symbol(symbol)),to_ts_code(symbol)))) for symbol in ('000001.SH','688981','300750','430047','830799','920599','900901')], 'wrong payload:', wrong)
print('invalid clocks:', attempt(lambda:quote(tencent,tex.replace('20261123140117','broken')).as_of),
      attempt(lambda:quote(sina,sn.replace('14:04:17','broken')).as_of),
      attempt(lambda:quote(tencent,tex.replace('20261123140117','20261323140117')).as_of))

def audited_report(rows):
    return {'data': [{'item_title': k, 'item_value': v} for k,v in rows]}

tail=[(x,0) for x in ('每股指标','盈利能力','成长能力','收益质量','财务风险','营运能力','尾')]
a=[('常用指标',0),('基本每股收益',10),('净资产收益率',20)]+tail
b=[('常用指标',0),('净资产收益率',30),('基本每股收益',40)]+tail
reports={'20260930':audited_report(a),'20260630':audited_report(b)}
with patch('akshare.stock.issue.stock_finance_sina.http.get',return_value=SimpleNamespace(json=lambda:{'result':{'data':{'report_list':reports}}})) as http:
    fin=ak.stock_financial_abstract('000001')
    print('abstract dependency:', http.call_args.args[0].split('/')[2],
          http.call_args.kwargs['params']['paperCode'], fin.set_index('指标').loc[['基本每股收益','净资产收益率'],'20260630'].to_dict())
frame=pd.DataFrame([{'日期':'20260930','摊薄每股收益(元)':7,'净资产收益率(%)':13,'每股净资产_调整前(元)':80},
                    {'日期':'20260630','加权每股收益(元)':4,'加权净资产收益率(%)':8,'每股净资产_调整后(元)':75}])
with patch.object(ak,'stock_financial_analysis_indicator',return_value=frame):
    fin=sina.get_financials('600519',2)
    print('sina basis:', fin.data['indicators'])
wrap=lambda d:{'indicators':d}
p,q='20260930','20260630'
f1=wrap({'每股营业总收入':{q:12},'营业总收入':{p:90,q:80},'毛利率':{q:90}})
f2=wrap({'营业总收入':{q:80},'销售毛利率':{q:90}})
print('legacy label comparisons:', compare_financials(f1,f2)['status'],
      compare_financials(wrap({'基本每股收益':{p:5,q:2}}),wrap({'基本每股收益':{q:2}}))['status'])

ts=TushareAdapter('offline')
ts._api=SimpleNamespace(
    daily=lambda **_:pd.DataFrame([{'trade_date':'20261123','close':100,'vol':200,'amount':2010}]),
    daily_basic=lambda **_:pd.DataFrame([{'pe_ttm':11,'total_mv':300,'circ_mv':200}]),
)
bar=ts.get_quote('600519')
print('tushare conversion:',bar.as_of,*(bar.data.get(k) for k in ('volume','amount','total_mv','circ_mv','pe_dynamic','pe_ttm')))
for when in ('2026-11-20T14:00:00+08:00','2026-11-23T14:00:00+08:00',None):
    print('date guard:',when,attempt(lambda:compare({'price':103},bar.data,primary_as_of=when,secondary_as_of=bar.as_of)['status']))
print('asynchronous:', [compare({'price':100,'volume':1000},{'price':100,'volume':v},
       primary_as_of='2026-11-23T14:00:00+08:00',secondary_as_of='2026-11-23T14:00:30+08:00')['status']
       for v in (1005,1020)])
class Source(DataAdapter):
    def __init__(self,name,date,price):
        self.name,self.date,self.price=name,date,price
    def get_quote(self,symbol):
        return AdapterResult(data={'price':self.price},source=self.name,endpoint='probe',as_of=self.date)
east=Source('akshare','2026-11-23',100)
stale=Source('tencent','2026-11-20T15:00:00+08:00',100)
aligned=Source('sina','2026-11-23T14:00:00+08:00',100)
print('first-success check:',MultiSourceAdapter(east,[stale,aligned]).get_quote('600519').cross_check['status'])
print('reverse Tushare guard:', MultiSourceAdapter(ts,[stale]).get_quote('600519').cross_check['status'])
with patch.object(ak,'stock_zh_a_spot_em',return_value=pd.DataFrame([{'代码':'600519','名称':'ST样例','最新价':None,'成交量':0}])):
    suspended=AkshareAdapter().get_quote('600519')
print('empty primary quote succeeds:',suspended.data['price'],suspended.data['name'],suspended.degraded)
'@ | .venv/Scripts/python.exe -B -
```

### 3. 原有快照证据

如果本机仍保留这些文件，按只读、不可变模式读取。预期行情缓存为腾讯对新浪，财报缓存为 `akshare / stock_financial_abstract` 对新浪，并可见 `gross_margin` 缺失及历史 EPS 冲突。快照是既有结果，当前代码行为以探针为准。

```powershell
$OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8='1'
@'
import json, sqlite3
from pathlib import Path
for name in ('rep-live.db', 'rep-live2.db', 'dual2.db'):
    uri = Path('.yanzhi', name).resolve().as_uri() + '?mode=ro&immutable=1'
    with sqlite3.connect(uri, uri=True) as conn:
        for key, raw in conn.execute("select key,payload from cache where key like 'quote:%' or key like 'financials:%'"):
            p = json.loads(raw)
            check = p.get('cross_check', {})
            print(name, key, p['source'], p['endpoint'], p['as_of'],
                  check.get('secondary_source'), check.get('secondary_as_of'), check.get('status'))
            if key.startswith('financials:'):
                data = p['data']['indicators']
                print('20260930:', {k: data[k].get('20260930') for k in (
                    '基本每股收益', '净资产收益率(ROE)', '净资产收益率_平均',
                    '摊薄净资产收益率', '毛利率')}, check['missing'], check['conflicts'][:1])
'@ | .venv/Scripts/python.exe -B -
```

## 工作区更新复核

14:31 起网关文件出现并行更新。本节记录截至约 14:34 的复核状态，P0–P2 正文保留首次观察的证据与行号。

| 首轮条目 | 更新后观察 |
| --- | --- |
| P0-1、P1-1 | `utils.py:33–91` 已拒绝 `000001.SH`、`900901`、`200002`，`920599 → 920599.BJ`。腾讯和新浪已校验回包市场和代码，见 `tencent_adapter.py:48–64`、`sina_adapter.py:54–62`。`399001.SZ` 仍被接受，`4/8` 仍只按首位路由。证券类别和挂牌资格需主数据。 |
| P1-2、P1-3 | 主源已改为东财 `stock_financial_analysis_indicator_em` 的报告期接口，传规范证券代码，见 `akshare_adapter.py:122–132,167–173`。旧新浪摘要的两项发现仍可在依赖中复现，已脱离更新后的主路径。 |
| P1-4、P1-5 | 已引入指标 ID 和定义，新浪按整个指标选择一列，原子串误匹配路径已移除。仍需核对真实东财字段公式与新浪/Tushare 的口径，特别是 `tushare_adapter.py:139–165` 把 `roe` 标成加权。东财、新浪遇到好坏日期混合会出现下述回归。 |
| P1-6、P1-7 | 已对可相减的完整时间戳设 300 秒门槛，6 分钟差返回 `time_mismatch`。日期颗粒度混合仍有下述回归，缺一侧时间仍得到 `ok`。首个可取但不可比的副源仍终止检查，见 `multi.py:54–76`。新缓存条目已保存首次 `fetched_at`，见 `server.py:90,99`。 |
| P1-9、P1-10 | 东财已经声明 `volume` 单位为手，但值仍原样输出，且 `multi.py:17–27` 仍保留该字段用于与股数比较。端点原始单位仍待证实。Tushare 已单独输出 `pe_ttm`，多源已排除估值口径不同的 PE 比对，应继续确认腾讯 39 的实际定义。 |

### P1-R1 日期型与带时区时间相减，使默认行情比较抛异常

- **位置** `gateway/yanzhi_gateway/crosscheck.py:95–105,118–149`、`gateway/yanzhi_gateway/adapters/multi.py:67–76`、`gateway/yanzhi_gateway/server.py:106–110`。
- **问题** 日期字符串被解析成无时区的午夜。东财和 Tushare 可提供日期，腾讯、新浪提供带时区的同日时刻，直接相减会抛出 `TypeError`。这是正常来源组合。
- **证据** `compare` 对 `2026-11-23` 与 `2026-11-23T14:00:00+08:00` 抛出 `TypeError`。日期相同的检查已通过，因此异常会从时差计算处冒出。
- **修法** 独立建模日期、时刻和频率。只对两个有效、同一交易日且时区明确的快照时间做差。日线与未知时刻走明确的收盘对齐或不可比状态。

### P1-R2 报告期筛选后回填长度失配，空值缺期仍能显示一致

- **位置** `gateway/yanzhi_gateway/adapters/akshare_adapter.py:134–145`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:126–140`、`gateway/yanzhi_gateway/crosscheck.py:227–241`。
- **问题** 东财和新浪先过滤日期值，再向未同步过滤的 DataFrame 回填，会使部分脏行阻断整个财报。最新期的键存在但值为空时，校验仍漏报缺期。
- **证据** 东财 stub 的两行期值为 `20260930` 与 `None` 时抛 `ValueError: Length of values (1) does not match length of index (2)`。规范 EPS 旧期一致、最新期副源缺键时返回 `partial`，同一最新期键存在且为 `None` 时返回 `ok`。
- **修法** 用保留行索引的日期列生成有效掩码，按掩码过滤后选版本。以非空期集合计算缺期，两源同时空值的期也应在覆盖信息中可见。

### P1-R3 规范证券 ID 传给 fixture 后，离线 MCP 路径找不到样本

- **位置** `gateway/yanzhi_gateway/server.py:138–139,154–155,171–172`、`gateway/yanzhi_gateway/adapters/fixture.py:20–23`、`gateway/tests/test_report.py:14–19,88–99`。
- **问题** MCP 把 `600519.SH` 传入 fixture，fixture 用原字符串拼文件名。已有文件为 `gateway/fixtures/600519.json`。
- **证据** 14:34 的复验中，行情和财报报告测试返回 `no fixture for 600519.SH`，无法生成原有样本报告。
- **修法** 按规范证券 ID 声明 fixture 的身份和路径映射。对现有 A 股样本解析身份后按六位文件名读取，验证样本证券与请求相同。

约 14:34 的全量内存复验为 24 通过、12 失败。失败包括 fixture 路径与报告显示、旧 `_fetch` 字符串 mock 与新三元组约定失配、财报旧标签 fixture 与规范指标合同失配。结果对应当时的工作区。

```powershell
$env:PYTHONPATH=(Resolve-Path gateway).Path
@'
import pandas as pd
from unittest.mock import patch
from yanzhi_gateway.crosscheck import compare, compare_financials
from yanzhi_gateway.adapters.akshare_adapter import AkshareAdapter
from yanzhi_gateway.utils import resolve_symbol
from types import SimpleNamespace
for code in ('000001.SH','900901','200002','399001.SZ','920599'):
    try:
        print(code,resolve_symbol(code).canonical)
    except ValueError as e:
        print(code,type(e).__name__)
for a,b in (('2026-11-23','2026-11-23T14:00:00+08:00'),('2026-11-23T14:00:00+08:00','2026-11-23T14:06:00+08:00'),(None,'2026-11-23T14:00:00+08:00')):
    try:
        print('time',a,b,compare({'price':100},{'price':100},primary_as_of=a,secondary_as_of=b)['status'])
    except TypeError as e:
        print('time',a,b,type(e).__name__)
def fin(values):
    return {'indicators':{'eps_basic':{'definition':'same','values':values}}}
p,q='20260930','20260630'
print('missing key / null value:', *(compare_financials(fin({p:5,q:2}),fin(x))['status'] for x in ({q:2},{p:None,q:2})))
a=AkshareAdapter()
frame=pd.DataFrame({'REPORT_DATE':[p,None]})
with patch.object(a,'_ak',return_value=SimpleNamespace(stock_financial_analysis_indicator_em=lambda **_:frame)):
    try:
        a.get_financials('600519')
    except ValueError as e:
        print('one invalid period:',type(e).__name__,str(e))
'@ | .venv/Scripts/python.exe -B -
```


