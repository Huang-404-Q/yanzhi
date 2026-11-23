# 第三轮可复现复核

**0 项 P0，5 项 P1。** 固定主源快照在正序冷跑、正序热跑、反序热跑和独立进程反序冷跑中得到相同的 `data_digest`。本轮核对范围、冲突值和次源时点的变更分别改变了 `evidence_digest`。仍可复现错误的盘中分歧标记、证据摘要无法区分备用源失败原因、清单漏记和串账，以及两类缓存问题。

## 第二轮逐项结论

| 第二轮编号 | 状态 | 本轮结果 |
| --- | --- | --- |
| P1-1 同日不同时间精度中断行情 | **FIXED** | 真实 AKShare 与腾讯解析器走同日日期和带时区时间，成功返回 `partial` 并记录 `time_note`。两边价差超过容差时还会报盘中分歧，见本轮 P1-1。 |
| P1-2 同摘要对应不同核对范围、次源时点或冲突值 | **PARTIAL** | 三个原反例均已修复，次源端点和冲突容差也入哈希。两种备用源失败原因仍可得到同一证据摘要，见本轮 P1-2。 |
| P1-3 清单失去隔离，部分失败遗漏或使用原始入参 | **STILL BROKEN** | MCP 参数校验和解析器异常仍漏记，等价失败请求的摘要仍不同，`generate_report` 会重置共享清单，见本轮 P1-3。 |
| P1-4 同名源配置及缓存中的旧路由证据 | **PARTIAL** | 有序路由、版本和环境变量提供的 Tushare token 已区分缓存键。构造器实际使用的 token 仍可能串缓存，临时切源仍按普通 TTL 留存，见本轮 P1-4。 |

重点项结论：调用顺序与缓存冷热对数据摘要的影响 **FIXED**，证据的核对范围、冲突值、次源时点及文档说明 **FIXED**，失败入账与参数规范化 **PARTIAL**，缓存 upsert 与 stale 回退 **PARTIAL**。

## 离线实跑

使用仓库 Python 3.13.7、真实 MCP stdio 和两份只读历史缓存，另用离线桩控制源响应和刷新交错。客户端和子进程均拦截 DNS 与非回环 socket 连接，回环用于 Windows `asyncio` 唤醒。fixture 和历史回放写内存 SQLite，交错测试用两个缓存对象连接同一临时 SQLite 文件。外部网络访问为零，仓库测试 **47 passed**。

每轮先 `reset_run_manifest`。正序依次调用 `get_quote("600519")`、`get_profile("sh600519")`、`get_financials("600519.SH", 4)`。反序调换三条调用，保留各自参数。清单保留实际记录顺序，三条有效 `symbol` 均为 `600519.SH`。所有摘要比较使用全部 64 位，表内只展示前缀。

| 执行 | 缓存状态 | `data_digest` | `evidence_digest` |
| --- | --- | --- | --- |
| MCP A 正序冷跑，`PYTHONHASHSEED=7` | 3 miss | `b9b44cbe6ac9` | `c0c71726246b` |
| MCP A 正序热跑 | 3 hit | `b9b44cbe6ac9` | `c0c71726246b` |
| MCP A 反序热跑 | 3 hit | `b9b44cbe6ac9` | `c0c71726246b` |
| MCP B 反序冷跑，`PYTHONHASHSEED=89` | 3 miss | `b9b44cbe6ac9` | `c0c71726246b` |
| `rep-live.db` 历史回放 | 正序冷、正序热、反序热 | `cca0f1f36208` | `f457277c25b1` |
| `rep-live2.db` 历史回放 | 正序冷、正序热、反序热 | `c4df88a3f37f` | `dc6cf78fc238` |

fixture 完整摘要为 `b9b44cbe6ac9fbe7d7275334eed4cfbe7332f028a28a8111686004b63b6e19ee` 和 `c0c71726246b861f33ad1bca8ad4e4ffd051517f67fe1884faaabd1543793dc5`。复跑可直接使用第二轮的 MCP 脚本与历史回放入口。 [第二轮复跑入口](round2-repro.md#复跑入口) · [摘要排序](../gateway/yanzhi_gateway/provenance.py#L165)

- **证据投影。** 同一个主源价格 100、动态 PE 20，次源基准为同值同口径，双方基准时点为 `2026-11-23T14:00:00+08:00`。只把次源 PE 口径改为 TTM，核对范围从 `price, pe_dynamic` 收窄为 `price`，证据摘要从 `96064ad9a146` 变为 `be0261387d08`。只把次源时点拨后 1 分钟，得到 `bedd071a9c28`。只把次源价格换为 75 和 `400/3`，两次冲突差异率都为 25%，证据摘要分别为 `2b6b81bbcf19`、`b78b2afa7d1e`。数据摘要均为 `a829ed48c633`。README 与 stock-snapshot 明示证据摘要不保证跨时间稳定。 [证据投影](../gateway/yanzhi_gateway/provenance.py#L71) · [README](../README.md#L105) · [stock-snapshot](../skills/stock-snapshot/SKILL.md#L78)
- **有效参数和已知失败。** 财报请求 `("600519",99)` 与 `("600519.SH",12)` 同记 `600519.SH`、12 期并共享缓存，第二次命中。`("SH600519",0)` 与 `("600519.SS",1)` 同记 1 期并共享缓存。4、12、1 期的数据摘要彼此不同。一次成功后追加无效证券、源失败，清单为 3 条、2 次失败，错误码为 `SYMBOL_ERROR`、`SOURCE_ERROR`，`complete=false` 且两项摘要变化。 [财报工具](../gateway/yanzhi_gateway/server.py#L184)
- **常规 upsert 和 stale。** 同键写入时间 100、120、110，最终保留时间 120 的 payload、TTL 和来源。冻结时钟验证新写入的行情、公司及财报回退保留原 `fetched_at=2026-11-23T10:00:00+08:00`，本次 `returned_at=2026-11-23T17:00:00+08:00`。分别在 SQLite 缓存年龄 1、7、30 天可回退，超过上限 1 秒均报 `SOURCE_ERROR`。冷跑与 stale 回退的数据摘要同为 `1dc256ea025f`，证据摘要由 `74b91036f98e` 变为 `d9339e449584`。 [SQLite 缓存](../gateway/yanzhi_gateway/cache.py#L53) · [回退与时间戳](../gateway/yanzhi_gateway/server.py#L85)

## 仍有实际影响的 P1

### P1-1 只有交易日也能触发盘中价格分歧

用真实 `AkshareAdapter.get_quote` 读取 `代码=600519`、`最新价=1500` 的离线 DataFrame，冻结交易日为 `2026-11-23`。用真实腾讯解析器读取仓库测试行情，价格 `1436.69`、时点 `14:01:17+08:00`。通过 `MultiSourceAdapter` 调用 `get_quote`。网关返回 `conflict`，HTML 显示红色「存在分歧」及两源价格，时间精度限制只出现在展开的核对明细。把主源价格改成 `1436.69`，状态为 `partial`。同一证券同日不同时点的价格变化足以触发该分歧，读者无法从数据确定比较的是同一盘中时点。对缺少盘中时点的来源跳过随盘变化的字段，并记录跳过原因。 [离线腾讯样本](../gateway/tests/test_sources.py#L12) · [时间精度判断](../gateway/yanzhi_gateway/crosscheck.py#L141) · [冲突横幅](../gateway/yanzhi_gateway/report.py#L589)

### P1-2 同一证据摘要对应不同的次源未核验原因

使用上一节证据实验的主源，每轮冷缓存、重置清单，把次源分别改为抛出 `AdapterError("request timed out")` 和 `AdapterError("suspended or no valid price")`。两轮证据摘要同为 `7e71e9ed2920…`，HTML 的校验摘要却分别显示服务超时和证券报价不可用。用该摘要核对单次报告时无法分辨这两类证据缺口。将面向读者的失败类别作为稳定原因码纳入证据投影。 [次源失败分支](../gateway/yanzhi_gateway/adapters/multi.py#L62) · [证据投影](../gateway/yanzhi_gateway/provenance.py#L71) · [HTML 校验说明](../gateway/yanzhi_gateway/report.py#L199)

### P1-3 清单遗漏失败、错误参数未规范化，并会被生成研报重置

- MCP 同轮先成功取行情，再请求 `get_financials("600519", periods="bad")`。客户端收到工具错误，清单及双摘要完全不变，仍是 `tool_calls=1`、`failures=0`、`complete=true`。另用真实 AKShare 解析器处理把「代码」列改为「股票代码」的离线 DataFrame，`KeyError('代码')` 绕过备用源、stale 和失败入账，清单仍是 0 调用、0 失败。 [AKShare 解析](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L40) · [工具异常处理](../gateway/yanzhi_gateway/server.py#L147)
- fixture 对 `("000001",99)` 与 `("sz000001",12)` 均报 `SOURCE_ERROR`。两次有效参数本应同为 `000001.SZ`、12 期，清单实际哈希原始参数，数据摘要分别为 `e748b8695a19…` 与 `12549b2c4ca6…`。 [失败入账](../gateway/yanzhi_gateway/server.py#L136) · [财报参数](../gateway/yanzhi_gateway/server.py#L184)
- 同一 MCP 进程实跑 A 重置 → A 行情 → B `generate_report` → A 公司。清单变为 B 的 `run_id`，包含「行情、公司、财报、公司」，仍 `complete=true`。普通研报调用只需插在两次取数之间，就能清除 A 的归属并把后续调用计入 B。README 已披露进程级限制。为数据调用绑定运行 ID，隔离研报的内部清单，在 MCP 边界记协议校验及运行异常。已解析请求按有效参数入账。 [研报入口](../gateway/yanzhi_gateway/server.py#L202) · [研报清单重置](../gateway/yanzhi_gateway/report.py#L218) · [README 运行清单](../README.md#L179)

### P1-4 缓存沿用旧凭据配置和临时切源证据

清空环境中的 `YANZHI_TUSHARE_TOKEN`，同一 SQLite 依次换入 `TushareAdapter("test-A")` 和 `TushareAdapter("test-B")`，仅替换取数为返回 100、200 的离线 loader。两者仍用 `tushare@v1[tushare]`，B 命中 100，B loader 调用数为零。改由环境变量提供凭据并重新构造适配器，两轮均 miss，各自返回预期价格。另测固定 AKShare → 新浪财报路由，首次 AKShare 失败后马上恢复。到正常 TTL 到期前 1 秒仍命中新浪，清单延续旧核验，到期后才切回 AKShare 并报告 EPS 冲突。财报短暂故障会让使用者近 6 小时看不到已可取得的主源与冲突。用生效配置构造作用域指纹，给临时切源结果独立的重验期限。 [缓存指纹与 TTL](../gateway/yanzhi_gateway/server.py#L28) · [Tushare 凭据来源](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24) · [财报切源](../gateway/yanzhi_gateway/adapters/multi.py#L116)

### P1-5 并发刷新可把旧行情变成有效命中，也可把新行情标为过期

用两个调用共享空的临时 SQLite 键，让 A 先开始刷新并阻塞，B 先写入 `14:00`、价格 100，再释放 A 写入 `13:59`、价格 90。第三次沿正常取数路径读到价格 90、`as_of=13:59`、`cache_state=hit`。upsert 比较的是本地写入时间，较晚返回的旧行情可以覆盖较新的行情，并重新获得普通 TTL。 [upsert](../gateway/yanzhi_gateway/cache.py#L67) · [刷新写入](../gateway/yanzhi_gateway/server.py#L102)

反过来，A 初查 miss 后，让独立缓存连接写入 TTL 60 秒的新行，再令 A 的 loader 抛 `AdapterError`。A 报 `stale`、年龄 `0.0`，同时普通 `get` 可读到有效行。研报会把这种回退算作 `partial`。该回退读取没有检查当前行的 TTL。对可信行情时点防止旧快照覆盖，对失败后的重读用该行的 TTL 区分新命中与实际过期。 [回退读取](../gateway/yanzhi_gateway/cache.py#L53) · [网关回退](../gateway/yanzhi_gateway/server.py#L85) · [研报状态](../gateway/yanzhi_gateway/report.py#L256)
