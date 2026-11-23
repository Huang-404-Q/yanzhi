# 财报解读第六轮确认 · 数学口径

**未通过（0 P0 / 2 P1）。** 本项已有 P1，整轮无法达到 0 P0 且 0 P1 的通过标准。网关 59 项测试在禁用 socket 连接的进程中通过。定向复核用本地 fixture、模拟 Tushare 回包和临时 SQLite，经 `get_financials("600519.SH", 8)` 验证。聊天输出按技能的分支和模板复核。初始探针误用了 fixture 配置变量，触发了真实源请求。下文证据全部来自更正配置后的离线复跑。 [分级](TRUST-PYRAMID.md#L23) · [第五轮数学报告](skill-earnings-r5-math.md) · [命令入口](../commands/earnings.md#L10)

| 第五轮 P1 | 第六轮逐项复核 |
|---|---|
| 1. 三行结论跳过时遗漏资产负债率同期比较 | 仍可复现。资产负债节无同期原值和可比性说明。 |
| 2. Tushare 利润表丢弃同期版本 | 冷取和新缓存会标记冲突。第五轮缓存的热命中和过期回退仍丢失冲突。 |
| 3. Tushare 指标使用带连字符的期键 | 冷取的 7 个指标序列均使用规范期键。第五轮缓存的热命中和过期回退仍返回混合期键。 |

第 2、3 项的剩余问题共用一个缓存兼容缺陷，合计计为一个 P1。用 fixture 核算，2025Q3 营收累计同比为 +5.09%，Q3 单季营收为 372.43 亿元，运行清单包含财报、行情和资料三项调用。 [八期样本](../gateway/yanzhi_gateway/fixtures/600519.json#L35)

## P1 · 跳过三行结论时遗漏资产负债率同期原值及可比性说明

模拟 `fina_indicator` 返回同一证券的 `2025-09-30` 和 `2024-09-30`，期末资产负债率分别为 13.2% 和 14.5%。实际工具回包身份已验证、`as_of=20250930`、版本无冲突，并保留两个期值，合并范围标为未确认。按当前模板执行时，三行结论被跳过，独立的资产负债节只列 13.2%。因此模板既省略 14.5%，也没有就地说明为何无法确认两期可比。同口径经确认时，两值相减为 −1.3 个百分点。 [技能口径门槛](../skills/earnings-review/SKILL.md#L25) · [三行结论](../skills/earnings-review/SKILL.md#L84) · [资产负债节](../skills/earnings-review/SKILL.md#L118) · [Tushare 范围声明](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L294)

## P1 · 第五轮 Tushare 缓存绕过版本检测和期键归一

给 `income` 同一报告期的两版值，营收分别为 900 和 870 亿元，归母净利润分别为 300 和 270 亿元。给 `fina_indicator` 两个带连字符的日期 `2025-09-30`、`2024-09-30`，EPS 分别为 1.20 和 1.00 元/股。现版冷取在交换两版利润表行序后，均在 `data.version_conflicts` 和 `provenance.fields.version_conflicts` 标出 `20250930`，新写缓存命中也保留标记。现版冷取按 `YYYYMMDD` 可读两期 EPS，复算同比为 +20%。 [版本检测](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L224) · [期键生成与指标映射](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L168)

用第五轮日志中保留的 `TushareAdapter.get_financials` 处理同一输入，通过工具写入临时 SQLite，再切回现版方法。两版的 schema 均为 `v3`，同路由和凭据范围仍使用同一个键（本地替身为 `financials:600519.SH:tushare@v3[tushare]:p8`）。先在缓存有效时调用，再将条目 TTL 设为 0 并让源抛出异常。实测 `hit` 和 `stale` 均返回 900 / 300 亿元且两个冲突列表为空，无法触发版本警示。两条路径中的 EPS 仍以带连字符的日期为键，按 `periods` 的规范键取值会把可复算的同比当作缺数。 [第五轮缓存版本](skill-earnings-r5-math.log#L1007) · [第五轮适配器](skill-earnings-r5-math.log#L1609) · [现版缓存版本与键](../gateway/yanzhi_gateway/server.py#L60) · [热命中及过期回退](../gateway/yanzhi_gateway/server.py#L114) · [版本警示规则](../skills/earnings-review/SKILL.md#L46)

P2 无新增。
