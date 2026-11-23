# 审查修复台账

三轮、每轮 8 个独立审查进程（Codex CLI，干净上下文），只读仓库并按维度复核；审查报告在 `reviews/round{1,2,3}-*.md`。

## 第一轮 → 第二轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 演示数据被当成真实行情 | FIXED | 报告标题、页首横幅、价格标签、文件名、页脚全部带「演示」；skill 首行强制声明 |
| 财报"东财"实际来自新浪，双源同源 | FIXED | 主源改用 `stock_financial_analysis_indicator_em`（东财 F10），副源保留新浪指标 |
| 财报按名称模糊匹配，摊薄/加权混比 | FIXED | 改为 canonical 指标 ID + definition 字符串；口径不同进 `skipped`，不参与比较 |
| digest 不覆盖校验结论 | FIXED | 拆成 `data_digest`（数据）与 `evidence_digest`（校验证据） |
| 调用顺序改变 digest | FIXED | digest 对条目做规范排序；重复调用保留 |
| 缓存键缺 periods / 源配置 | FIXED | 键含 canonical 证券、源指纹、schema 版本、token 作用域、期数 |
| stale 回退无上限、丢原抓取时间 | FIXED | 按数据类型设上限，保留 `fetched_at` 与 `stale_age_s` |
| 证券身份被丢弃（`SH000001` 变平安银行） | FIXED | `resolve_symbol` 保留显式交易所、校验 A 股号段、拒绝 B 股/指数/基金 |
| 回包身份不校验 | FIXED | 腾讯/新浪校验报文变量与代码；东财财报校验 SECUCODE；巨潮/Tushare 校验代码 |
| 报告 HTML 注入面 | FIXED | 数据、名称、错误、校验 reason 全部转义 |
| 命令参数注入 | PARTIAL | 改为保留后缀 + 引号 + 生成器派生文件名；宿主层结构化 argv 仍待宿主能力 |
| tushare token 明文落盘 | FIXED | 改用 `ts.pro_api(token=…)`，不再 `set_token()`；HTTP 风险写入文档 |

## 第二轮 → 第三轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 日期与带时区时间相减抛 TypeError | FIXED | 只有带「T」的时间参与相减；单边缺失降为 `partial` 并给 `time_note` |
| 399 指数被当成股票 | FIXED | 按沪深北股票号段白名单校验 |
| 时点未知仍显示"已核对" | FIXED | 单边缺时分 → `partial`；价格徽标与状态分开展示 |
| 腾讯坏时间回填当天 / 新浪空时间 | FIXED | 腾讯解析失败返回空并拒绝比较；新浪严格解析日期时间 |
| 缓存旧观测覆盖新观测 | FIXED | SQLite upsert 仅在 `created_at` 不更旧时覆盖 |
| 缓存内容无结构校验 | FIXED | 读取时校验 data/as_of/source 与证券代码，损坏按 miss 处理 |
| 同名源不同 token 复用缓存 | FIXED | 指纹加入 token 的不可逆短哈希与实践 schema 版本 |
| 新浪摊薄 EPS 仍叫"基本 EPS" | FIXED | 回退列使用独立 ID 与标签，不参与跨源比较 |
| Tushare ROE 口径未确认却标加权 | FIXED | 改为 `roe_unverified`，仅展示不比较 |
| 财报日期过滤后列表错位 | FIXED | 先按有效日期过滤行，再写入报告期 |
| 同一期一方空值漏报 | FIXED | 单向 None 记入 `period_gap`，状态降为 partial |
| 冲突表缺来源与时点 | FIXED | caption 写明主源/次源与时点 |
| 行情失败仍渲染空表 | FIXED | 失败/空模块单独展示，不渲染空指标表 |
| 空模块被判为 complete | FIXED | `section_state` 区分 ok / empty / failed；空模块与降级都降级报告状态 |
| 旧版演示文件残留 | FIXED | 移除历史产物，只保留带完整演示标识的文件 |
| 代码插件 MCP 变量不兼容 | PARTIAL | 增加 `.codex-plugin/mcp.json`（`${PLUGIN_ROOT}`）并在清单绑定；Codex 实机未验 |
| wheel 缺 fixture | FIXED | fixture 移入包内 `yanzhi_gateway/fixtures/` |

## 第三轮 → 第四轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 东财财报无 SECUCODE 的行仍被采用 | FIXED | 先剔除非本证券与空身份行，再提取指标；空结果报错 |
| Tushare 各端点身份过滤不彻底 | FIXED | 统一 `_only_security`：要求 ts_code 列、拒绝异证券、丢弃空身份 |
| Tushare 把前一交易日估值挂到当日收盘 | FIXED | `daily_basic.trade_date` 必须等于主表交易日，否则丢弃估值字段 |
| 新浪回退口径取错列 | FIXED | 回退元组补上真实列名；摊薄 EPS / 普通 ROE 使用独立 ID 与标签 |
| 新浪停牌状态被忽略 | FIXED | 状态字段非 `00` 直接拒绝 |
| 时点未知仍显示绿色「已核对」 | FIXED | 徽标改为「价格已核对（时点未知）」，状态降为 partial |
| 30 秒内成交量正常变化被报冲突 | FIXED | 时差 > 5 秒时跳过成交量/成交额/换手率比较 |
| 腾讯 PE 以 `pe_dynamic` 暴露未知口径 | FIXED | 改名为 `pe_unverified`，报告显示「口径待确认」 |
| 安装命令含不可执行占位符 | FIXED | 改为 `$PWD` / `(Get-Location).Path`，并说明仅保证本地安装 |
| MCP 启动未使用锁文件 | FIXED | 两端 `uv run --locked`；README 增加预热与离线说明 |
| 财报行头单位与单元格不一致 | FIXED | 金额行头写「元，按亿/万换算」 |

## 第四轮 → 第五轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 旧版缓存可在升级后继续提供未验证身份的财报 | FIXED | 缓存 schema 升到 `v2`，旧键全部失效；新缓存只由已校验身份的适配器写入 |
| 新浪财报无证券身份却计入双源证据 | FIXED | 标记 `identity_verified=False`：不参与双源比较，只在主源失败时作为显著标注的兜底 |
| 脱敏漏 Bearer / JSON 凭据 | FIXED | 先处理 Bearer 与 JSON 键值，再处理通用 key=value；新增回归测试 |
| 空/降级模块仍称“完整” | FIXED | 报告“是否完整”改用 `section_state` 推导，不再只看调用失败数 |
| CLI 示例缺 `--locked`、构建后端未锁 | FIXED | README/命令统一 `--locked`，hatchling 加版本区间 |

## 第五轮 → 第六轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 显式选择 `sina` 时身份未验证的财报无警示 | FIXED | 网关统一检查 `identity_verified`，为 false 时强制 `degraded=true` 并写明「回包无法验证证券身份，仅作参考」 |

## 第六轮 → 第七轮之间修复

| 问题 | 状态 | 做法 |
|---|---|---|
| 身份警示只在写入路径生效，热缓存/过期回退可绕过 | FIXED | 在网关读取路径统一检查 `fields.identity_verified`；命中与 stale 都强制 `degraded=true` 并合并身份提示 |

## 审查规模

- 7 轮 × 8 个独立审查进程 = 56 次独立复核（Codex CLI，干净上下文，只读仓库）。
- 最终测试：52 项通过。
- 第七轮定点确认：显式新浪财报在首次请求 / 热缓存 / 过期回退三条路径均带身份警示，0 P0。

## earnings-review（财报解读）首轮 P1 修复

| 问题 | 做法 |
|---|---|
| EPS/归母净利润负基数仍报相对百分比 | 改为亏损收窄/扩大/转盈 + 两期绝对值；EPS 给元/股绝对变化与方向状态 |
| 累计硬规则误套期末指标 | 硬规则按字段定义拆分：累计 vs 期末 |
| 报告期可为非季末 | 只接受 0331/0630/0930/1231，否则停止派生 |
| 缺相邻期时错误硬减 | 固定期间键映射：Q2←0331、Q3←0630、Q4←0930 |
| 同期重复/更正无裁决 | 明确「更正情况未核实」，用户告知更正时暂停相关派生 |
| 营收/利润合并范围未确认 | 检查 `reporting_scope`，非「合并报表」不做派生 |
| 金额单位缺失 | 读取指标单位，元→亿元显式换算，计算用未舍入原值 |
| 交叉校验只写状态 | 按工具/指标/期间列 checked、missing、skipped、conflicts；no_overlap 写「无可比数据」 |
| 过期缓存被称当前价 | stale 一律称历史快照，写 as_of 与缓存年龄 |
| 证据摘要漏身份/原因 | `evidence_hash` 纳入 `identity_verified` 与 `cross_check.reason` |
| 并发清单串账 | `get_run_manifest(expected_run_id, symbol)` 返回 `consistent`；skill 校验后才引用摘要 |
| 身份未验证财报进入结论 | 财报自身 `identity_verified=false` 时不做具名业绩结论 |
| 全空财报被缓存 | 三个适配器在指标全空时抛 `AdapterError`，触发回退 |
| 解析异常绕过回退 | 适配器补必需列校验，结构错误转 `AdapterError` |
| Tushare 缓存标识不一致 | 所有 Tushare 返回统一写六位代码 |
| 触发条件与速览重叠 | 两条 description 分流：同比/单季归财报解读 |
| 命令漏读 manifest | 命令改为完整委托 skill，并传 expected_run_id/symbol |
| 合规边界不足 | 顶部与末尾双免责声明；禁止预测/评级/目标价；补审计边界与再分发提示 |

## 四个新增 skill 的修复摘要

| Skill | 主要修复 |
|---|---|
| valuation | 派生估值继承输入身份/降级/过期/冲突；资料缺代码即拒绝；东财补 BPS；资料失败仍可算 PE；收益率不用舍入 PE；as_of 用行情时点；版本冲突阻断 PE/PB；禁止跨期股本回填与负市值；PB 股本口径强制披露 |
| catalyst-radar | 公告空代码行剔除；命令保留完整证券标识；否定/澄清单列；审计机构不算业绩；补解禁/限售流通/权益分派；截断标记与样本统计说明 |
| portfolio-review | 按规范证券标识合并同股多行；歧义裸码先确认；股数 >0；部分取价失败时市值/成本/盈亏同口径；零分母写无法计算；全仓盈亏仅在全部成功时给出 |
| risk-scan | 新浪单源不再声称身份佐证；东财全行代码校验；缺失收盘不插值且跨缺口收益不计入波动率；回撤公式改为滚动峰值；身份/降级/校验继承到派生回包 |

## 最终确认轮的可复现修复

| 问题 | 做法 |
|---|---|
| 旧 v4 缓存绕过公告身份/截断修复 | 缓存 schema 升到 v5，旧键全部失效 |
| 北证 50 指数（899xxx）被当股票 | `resolve_symbol` 明确拒绝 899 号段 |
| 公告 NaT/越窗日期、空窗被当失败 | 只接受窗口内 `YYYY-MM-DD`；空表返回空结果而非错误 |
| 分类被单字「无」误伤、限售流通漏分 | 否定只认明确短语；补「限售股上市流通」 |
| 多标的持仓清单无法逐只校验 | 改为整轮 run_id 校验；各标的身份看自身 provenance；模板补校验列与冲突披露 |
| 东财历史代码列由请求填充、无法自证身份 | 仅在第二源重叠数值一致时标身份已验证，否则降级并明示 |
| 缺失收盘打乱收益窗口/回撤 | 保留缺失行、按交易日位置计算区间收益；跨缺口收益不计入波动率；回撤用滚动峰值 |
| 新浪换手率比例 >1 时少乘 100 | 统一按比例 ×100 |
| 估值 PB 缺总股本 | 用同一行情快照的「总市值 / 最新价」回填股本并注明 `share_basis` |

## strategy-backtest 首轮 P1 修复（7 份有效报告）

| 问题 | 做法 |
|---|---|
| 次日收盘成交却计入买入前当日涨跌 | 重写净值循环：区间收益只归成交前已持有的仓位；成交在收盘发生，成交日只计成交后涨跌。加入 `[10,10,10,20,30]` 应返回 0% 的回归测试 |
| 卖出手续费按前收净值计 | 手续费改为在成交收盘时按成交时净值乘 `1−fee`；补双侧扣费手算测试 |
| 夏普把首日占位 0 当真实日收益 | 日收益只取真实区间（n−1 段），波动为 0 或不足 2 段返回空；补 `[100,110,121]` 夏普为空测试 |
| 溯源公式漏 ×100、未写年化分母 | 公式改为 `(净值−1)×100`、`(净值^(252/收益区间数)−1)×100`，并补夏普公式 |
| 静默扩大回测窗口 | 网关不再 `slow+10` 扩窗；`days<=slow+1`、`days<5`、`slow+2>500` 直接报错；补回归测试 |
| `YANZHI_ADAPTER=fixture` 时回测仍走线上历史 | 历史适配器改为按调用解析，fixture 路由生效；回测回包带 `demo=true` 与演示降级原因 |
| 缺失收盘被压缩成一日收益 | 回测遇到缺失/非正收盘直接拒绝窗口并列出日期，不再过滤压缩 |
| 仅有成交量相同却算身份已验证 | 历史身份要求第二源至少核对到 1 个同日收盘价；无收盘可比时 `price_checked=0`、状态 partial 并写明原因；缓存 schema 升 v6 |
| 派生证据摘要把缺失身份当已验证 | `evidence_hash` 缺省改为未验证；派生回包显式写入 `identity_verified`（风险与回测传入底层身份） |
| 基准/交易毛收益与策略净收益混展示 | 交易明细增加 `net_ret_pct`、`open`、`trades_truncated`；模板区分毛/净收益并说明基准未扣费 |

## strategy-backtest 第二轮（4 份有效报告）

| 问题 | 做法 |
|---|---|
| 等比例收益的浮点误差造出 1e16 夏普 | 标准差 ≤1e-12 视为零；补 `[100,110,121,133.1,146.41]` 回归测试 |
| 入场手续费未计入最大回撤 | 滚动峰值从初始净值 1 起算；补零波动 +200 bps 应为 −2% 的测试 |
| 「成交日只计成交后涨跌」会误导卖出日叙述 | 改为「买入日从买入收盘起计；卖出日计到卖出收盘为止，卖出前涨跌归原持仓」；同步 skill/command/README/溯源公式 |
| `buy_hold` 首日建仓与「次日成交」混述 | 执行假设单列 `buy_hold` 首个收盘建仓并持有到窗口末 |
| 未平仓交易被写成已实现卖出 | 未平仓明细不再给 `exit_date/exit`，改 `mark_date/mark_price/realized=false`，并新增顶层 `open_position` |
| 明细截断后看不到未平仓 | `open_position` 不进入 100 笔截断，单独返回 |
| 提示词未提涨跌停/停牌无法成交 | skill、command、README 与工具 assumptions 明示全仓、仅收盘、未模拟涨跌停/停牌/滑点 |
| 均线浮点相等误触发买入 | 快慢线需超过相对 1e-9 才视为上穿；补平盘回归测试 |
| 历史缓存跨路由（auto 缓存被 fixture 命中） | 历史缓存键改用实际历史适配器指纹；schema 升 v7 |
| fixture 历史被记为身份已验证 | fixture 历史 `identity_verified=false`，证据摘要随之为 false |
| 仅 1 个同日收盘可比仍报 ok | 新增 `one_sided_close`；单侧缺收盘降为 partial，且不构成身份验证 |
| 回测清单条目丢失参数与历史来源 | 派生条目记录 strategy/fast/slow/days/fee_bps/history_source，`data_digest` 可区分参数 |

## strategy-backtest 第三轮（4 份有效报告）

| 问题 | 做法 |
|---|---|
| 盘中未收盘的当日日线被当收盘成交 | 历史适配器在 15:05 前剔除当天行；补盘中/收盘后两路测试 |
| 主源漏掉第二源有数据的交易日仍算 ok | `_compare_history` 新增 `primary_missing`；状态降 partial、身份不成立，回测直接拒绝并列出缺口日期 |
| 过期缓存里的另一只股票被当成本股已验证数据 | stale 候选同样执行 `_payload_matches` 证券校验；补错码缓存回归测试 |
| 双源实时冲突被过期缓存掩盖 | stale 回包保留 `live_cross_check` / `live_source` / `live_error`，并纳入 `evidence_hash` |
| 夏普漏计入场手续费，出现“总收益负、夏普正” | 首个日收益样本从初始资金 1 起算；补 −1.02% / 夏普 −9.17 测试 |
| `days>500` 被静默截成 500 | 明确报错，不再截短 |
| 历史实得样本少于请求却不提示 | 回包新增 `requested_days` / `history_shortfall_days` 与降级原因，清单记录实际 observations |

## strategy-backtest 第三轮补充（5–8 号报告）

| 问题 | 做法 |
|---|---|
| 演示回测可按真实模板输出 | skill 模板首行加入「演示数据」占位；command 明确 `data.demo=true` 时必写 |
| 两源共缺交易日被说成「次日成交」 | 全部文案改为「下一根可用日线（通常次日，源站漏行会顺延）」，并披露两源共缺无法从回包发现 |
| MCP 把参数错误当成功返回 | 工具注册层把 `{"error": ...}` 转为 `CallToolResult(isError=true, structuredContent=...)`；原始函数保留给内部调用与测试 |
| 失败回测不在归档里 | `_error` 同时记录带原始参数的失败调用；补归档测试 |
| 身份核对状态改变 `data_digest` | `demo` / `history_identity_verified` 不参与派生内容哈希，只进 `evidence_digest` |
| 非有限手续费写出 NaN | 网关与引擎都校验 `math.isfinite`，引擎拒绝 NaN 收盘价 |
| 盘中缓存跨过收盘仍命中 | 15:05 后若历史缓存写于当日收盘前则按未命中处理，强制刷新一次 |
| 主源缺最新收盘日 | `primary_missing` 不再限制在主源末日内，第二源更新的已完成日也会触发 |
| 盘中先截尾再删当日导致少一天 | 先删未收盘当日，再取最后 N 根 |
| 极端收益年化溢出抛异常 | CAGR 溢出返回 `null`，不抛未捕获异常 |

## strategy-backtest 第四轮（1–4 号报告）

| 问题 | 做法 |
|---|---|
| 盘中先截尾导致最短合法窗口被误拒 | 历史行先删未收盘当日，再取最后 N 根；补 6 行含盘中行仍保留 5 条完整日线的测试 |
| 新鲜但缺日的数据被旧缓存静默替换 | `prefer_stale` 增加「本轮有 `primary_missing_days` 或 as_of 更新」即不采用旧缓存；缺日交给回测拒绝路径 |
| 15:05–15:30 结算窗口内缓存命中旧收盘 | 结算窗口内不返回历史缓存；15:30 后首次刷新一次，之后缓存写入时间不早于 15:30 才可命中 |
| CAGR 有限但百分比换算溢出为 Infinity | 百分比结果再做 `isfinite` 检查，溢出返回 `null` |
| 派生回测回包丢失历史实时冲突/失败证据 | `_derived_envelope` 接收并写入 `live_cross_check` / `live_source` / `live_error`，纳入证据哈希 |

## strategy-backtest 第四轮补充（5–8 号报告）

| 问题 | 做法 |
|---|---|
| 命令把「上证指数」等额外文字丢弃后按裸码回测个股 | command 明确：出现指数/板块名称即停止并说明只覆盖 A 股股票；README 回测示例改完整标识；裸码歧义写入限制 |
| 过期缓存的 `cross_check=ok` 被当成本轮校验 | skill/command 要求单独报告 `live_cross_check`，不得用旧缓存结论冒充本轮 |
| 主源漏掉窗口首日被当短历史 | `primary_missing` 不再限制下界；首/中/末日缺失都触发缺日 |
| 实时缺收盘仍被旧缓存替换 | `prefer_stale` 同时检查 `missing_close_days`；有缺收盘则用本轮数据并让回测拒绝 |
| 极端价格往返把净值算成 0 并除零 | 净值改为直接乘价格比；日收益分母为 0 时返回 −100% |
| 非有限参数写进归档产生 `Infinity` | 参数统一 JSON-safe；归档 `allow_nan=False` 并快照返回 |
| 未显式 run_id 时 reset 可把一次回测拆成两份清单 | 调用入口固定 run_id，历史取数与派生结果写同一清单 |
| 导出与并发写入不一致 | 导出先快照 manifest 与 calls，返回摘要/计数与落盘文件一致 |
| 夏普首段口径争议（r4-8） | 不改变口径：文档明确为 n−1 段相邻收盘收益、首段含建仓费，不额外加零收益日；作为定义披露 |

## 发布前工程项

| 项目 | 结果 |
|---|---|
| 本地 git | 已初始化，基线提交；审查日志与临时目录已从跟踪中移除 |
| Codex 安装 | `dist/yanzhi` 打包 + marketplace 注册 + `codex plugin add yanzhi@yanzhi` 成功 |
| Codex MCP 实测 | 0.170 不读插件清单 MCP；写入 `config.toml` 后 `get_quote("600519.SH")` 返回“贵州茅台 1439”。`scripts/install_codex_mcp.py` 可自动注册 |
| 回测 | `run_backtest` 支持 buy_hold / ma_cross，信号收盘、次日收盘执行、手续费、基准对比；/yanzhi:backtest |
| 运行归档 | `export_run_archive` 导出 run_id、manifest、全部工具返回与证据为 JSON；不含模型回答/提示词 |
| 成本实测 | 仍未做（成本发生在宿主模型侧，网关只能提供调用次数与数据量） |

## 仍未解决（已披露）

- Codex 端实机安装与 MCP 根变量展开未验证。
- 分析级重放：模型回答、提示词、模型版本不在摘要范围。
- 单次分析成本 < ¥1 未实测。
- 运行清单为进程级，同进程并发运行可能交错。
- 本地 SQLite 缓存无内容签名，无法防本机篡改。
- 数据源逐项再分发授权未核验；Tushare SDK 使用 HTTP 端点。
- 同日不同快照的容差仍是固定相对阈值，未按字段波动建模。
