# 第二轮复现性审查

**剩余 0 项 P0、4 项 P1。** 首轮的反序摘要漂移已修复。MCP stdio 的正序冷跑、正序热跑、反序热跑和独立进程反序冷跑均得到相同双摘要。固定主源时，交叉校验从 `ok` 变为 `conflict` 会改变证据摘要。当前仍能构造**证据摘要相同、报告中的核验覆盖或分歧值不同**的运行。

验证范围为 Windows 上仓库自带的 Python 3.13.7、真实 MCP stdio、fixture、两份历史缓存的只读回放，以及离线构造的源返回。SQLite 写入使用内存库，仓库测试使用系统临时目录，外部网络被禁用。历史回放从已规范化的 payload 开始，实时采集和宿主模型重放超出本次验证范围。重新指定临时目录后，仓库测试 **43 passed**。

## 首轮逐条核对

| 首轮编号 | 状态 | 第二轮结论 |
| --- | --- | --- |
| P0-1 同摘要对应相反的校验结论 | **PARTIAL** | 主源行情固定，次源价从 100 改为 130，`ok → conflict` 时数据摘要保持不变，证据摘要变化。已核对字段、次源时点和分歧的实际数值仍可改变而保持同一证据摘要，见本轮 P1-2。端点、字段口径、主次源完整证据和规则版本仍未固化进摘要。 [provenance.py:56](../gateway/yanzhi_gateway/provenance.py#L56) · [provenance.py:71](../gateway/yanzhi_gateway/provenance.py#L71) |
| P1-1 工具完成顺序改变摘要 | **FIXED** | 两项摘要均按完整投影的规范 JSON 排序，保留重复条目，清单仍按实际记录顺序展示。本轮 stdio 正反序和冷、热缓存实跑全等。 [provenance.py:149](../gateway/yanzhi_gateway/provenance.py#L149) · [provenance.py:179](../gateway/yanzhi_gateway/provenance.py#L179) |
| P1-2 未记录期数、失败及运行隔离 | **PARTIAL** | 财报成功项包含有效 `periods`，无效代码及适配器的 `AdapterError` 入账并使 `complete=false`。MCP 参数校验失败、未捕获异常和同进程交错运行仍有缺口。已解析参数的源错误使用原始入参入账，见本轮 P1-3。 [server.py:110](../gateway/yanzhi_gateway/server.py#L110) · [server.py:115](../gateway/yanzhi_gateway/server.py#L115) · [server.py:162](../gateway/yanzhi_gateway/server.py#L162) · [server.py:186](../gateway/yanzhi_gateway/server.py#L186) |
| P1-3 缓存遗漏源路由与证券身份 | **PARTIAL** | 键实测含 `600519.SH`、有序源名称指纹和财报 `pN`。三种证券写法共享一个键，改变源成员或顺序会未命中。名称相同但配置有变化时仍命中，固定配置下也会在 TTL 内沿用先前故障切换及旧校验，见本轮 P1-4。 [server.py:30](../gateway/yanzhi_gateway/server.py#L30) · [server.py:50](../gateway/yanzhi_gateway/server.py#L50) · [registry.py:53](../gateway/yanzhi_gateway/registry.py#L53) |
| P1-4 stale 抓取时间、年龄与展示 | **PARTIAL** | 新写入的行保留原始 `fetched_at`，另给 `returned_at`、`cache_state` 和 `stale_age_s`。行情、公司、财报分别在缓存年龄 1、7、30 天时可回退，超过各自上限 1 秒时均失败入账。非 fixture HTML 三个模块都显示过期。通用降级原因仍能盖掉具体刷新失败原因。模拟刷新失败前有另一写入，刚写入的有效行被标为 `stale`、年龄 0 秒。缺少 `fetched_at` 的 payload 仍用当前时间。 [cache.py:53](../gateway/yanzhi_gateway/cache.py#L53) · [server.py:64](../gateway/yanzhi_gateway/server.py#L64) · [server.py:94](../gateway/yanzhi_gateway/server.py#L94) · [report.py:431](../gateway/yanzhi_gateway/report.py#L431) |
| P1-5 文档承诺分析级重放 | **PARTIAL** | README 已明确模型回答超出摘要范围，分析级重放尚未实现。规划尾部有相同说明，但开篇和产品定位仍写「每次分析可复现」「结论可复现」，且内测表保留「两次运行 diff = 0」目标。当前五个 MCP 工具只提供数据、摘要与清单重置，规划中的一键复跑和逐字对比属于交付目标。 [README.md:26](../README.md#L26) · [README.md:103](../README.md#L103) · [规划:14](../金融助手插件-调研与规划-v1.md#L14) · [规划:148](../金融助手插件-调研与规划-v1.md#L148) · [规划:175](../金融助手插件-调研与规划-v1.md#L175) · [规划:320](../金融助手插件-调研与规划-v1.md#L320) · [规划:354](../金融助手插件-调研与规划-v1.md#L354) |
| P2-1 数值、时区和 JSON 字节表示 | **NOT FIXED** | 实测 `1/1.0`、`0.0/-0.0`、`0.3/(0.1+0.2)`、同一时刻的 `+08:00/Z` 表示分别产生不同哈希，`canonical_json` 仍输出 `[NaN,Infinity,null]`。行情同日判断仍截取原始日期字符串。 [provenance.py:30](../gateway/yanzhi_gateway/provenance.py#L30) · [crosscheck.py:96](../gateway/yanzhi_gateway/crosscheck.py#L96) |
| P2-2 财报键顺序影响判定或展示 | **PARTIAL** | 财报比较按固定规范指标 ID 和精确口径做匹配，原来的首个别名命中路径已移除。反转 13 个非优先指标的插入顺序，比较结果和数据哈希一致，HTML 两次均展示全部 13 项，但剩余行仍随插入顺序变化。 [crosscheck.py:198](../gateway/yanzhi_gateway/crosscheck.py#L198) · [report.py:509](../gateway/yanzhi_gateway/report.py#L509) |
| P2-3 HTML 短摘要无法独立校验报告 | **PARTIAL** | HTML 新增双摘要、运行 ID 和失败数说明。两项摘要仍只展示 12 位前缀，全部失败的诊断页只给运行 ID。HTML 字节受运行 ID、生成时间和缓存展示影响，报告没有文件级哈希。 [report.py:324](../gateway/yanzhi_gateway/report.py#L324) · [report.py:387](../gateway/yanzhi_gateway/report.py#L387) · [report.py:662](../gateway/yanzhi_gateway/report.py#L662) |

## 实跑记录

每轮先重置清单。正序为行情 → 公司 → 4 期财报，反序为财报 → 公司 → 行情。证券输入分别使用 `600519`、`sh600519`、`600519.SH`，三项成功清单的 `symbol` 均为 `600519.SH`。下表摘要展示 12 位，比较使用全部 64 位。

| 执行 | 按各轮记录顺序的缓存状态 | `data_digest` | `evidence_digest` |
| --- | --- | --- | --- |
| MCP A 正序冷跑，`PYTHONHASHSEED=7` | miss × 3 | `4c62dbc78950` | `8d57fa1c4038` |
| MCP A 正序热跑 | hit × 3 | `4c62dbc78950` | `8d57fa1c4038` |
| MCP A 反序热跑 | hit × 3 | `4c62dbc78950` | `8d57fa1c4038` |
| MCP B 独立进程反序冷跑，`PYTHONHASHSEED=89` | miss × 3 | `4c62dbc78950` | `8d57fa1c4038` |
| `.yanzhi/rep-live.db` 历史回放 | 正序冷 → 正序热 → 反序热 | `cca0f1f36208` | `26aac497d56b` |
| `.yanzhi/rep-live2.db` 历史回放 | 正序冷 → 正序热 → 反序热 | `c4df88a3f37f` | `dcef89077d51` |

- fixture 完整数据摘要为 `4c62dbc78950c368b70759387ab1877643d66a9911502f9b79e68d97f6725367`，完整证据摘要为 `8d57fa1c40383234b53cb258e6d4ae182ce9b4c2fe8f4aad13be425767c3cae7`。
- 财报请求 4、12、99 期时，成功条目记录 4、12、12，缓存状态依次为 miss、miss、hit。fixture 只提供 4 期，内容哈希始终为 `d8c4cbd42f3a…`，数据摘要分别为 `087fb11c45b7…`、`23ff021c0add…`、`23ff021c0add…`。
- 对无效代码追加一次失败后，已成功的行情仍在清单中，两项摘要均改变。MCP 同轮实测一次成功、一次 `SYMBOL_ERROR`、一次 `SOURCE_ERROR`、一次 `periods="bad"` 的协议工具错误，清单共三条、两条失败。
- 同一非 fixture 样本的冷跑与 stale 回退数据摘要均为 `2160144c79f2…`，证据摘要从 `2aaf468ac2e1…` 变为 `f1c7447ef347…`。冻结时钟后，三类回退保留 `2026-11-23T10:00:00+08:00` 的原始抓取时间，返回时间均为 `2026-11-23T10:05:00+08:00`。缓存年龄通过 SQLite 的 `created_at` 单独设置。

## 剩余 P1

### P1-1 正常的同日行情时间精度组合可中断默认行情

**复现。** 用真实 `AkshareAdapter.get_quote` 解析含 `代码=600519`、`最新价=100` 的离线 DataFrame，用真实 `TencentAdapter.get_quote` 解析带同日 `14:00:00+08:00` 的离线行情字符串。仅替换适配器 I/O。按默认源优先级将两者放进 `MultiSourceAdapter`，冷缓存调用 `get_quote("600519")`。两源均能单独返回有效 payload，合并时抛出 `TypeError: can't subtract offset-naive and offset-aware datetimes`，清单调用数和失败数均为 0。 [akshare_adapter.py:40](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L40) · [akshare_adapter.py:75](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L75) · [tencent_adapter.py:129](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L129)

**原因与修法。** 日期字符串被解析成无时区的午夜，随后与带时区的盘中时刻相减。异常发生在聚合适配器，既绕过 stale 回退，也绕过已知错误入账。把交易日与盘中时刻分开处理。两个可信时刻统一时区后检查间隔，日期精度不足时明确记录盘中比较不可用。补一条用实际两种适配器时间格式的工具级测试。 [crosscheck.py:96](../gateway/yanzhi_gateway/crosscheck.py#L96) · [crosscheck.py:118](../gateway/yanzhi_gateway/crosscheck.py#L118) · [multi.py:67](../gateway/yanzhi_gateway/adapters/multi.py#L67) · [server.py:62](../gateway/yanzhi_gateway/server.py#L62) · [server.py:133](../gateway/yanzhi_gateway/server.py#L133)

### P1-2 同一证据摘要可以对应不同的核验覆盖和分歧值

**复现。** 每轮清空内存缓存并重置清单。用 `MultiSourceAdapter`，主源固定为 `akshare`，次源固定为 `tencent`，两源价格都是 100，`price_kind="intraday"`，主源时刻为 `2026-11-21T14:00:00+08:00`，动态 PE 为 20。次源从同一时刻的动态 PE 改成 1 分钟后的 TTM PE。两轮均为 `ok`，实际核对项由 `["price","pe_dynamic"]` 变为 `["price"]`，次源时刻也改变，双摘要相同，证据摘要仍为 `7e1000c3f3ef…`。 [multi.py:17](../gateway/yanzhi_gateway/adapters/multi.py#L17) · [multi.py:67](../gateway/yanzhi_gateway/adapters/multi.py#L67) · [crosscheck.py:152](../gateway/yanzhi_gateway/crosscheck.py#L152)

再保持两边 PE 与时刻相同，次源价分别用 75 和 `400/3`。两次都是 `conflict`，价格差异率均为 25.0%，证据摘要均为 `521b935ceb4c…`，报告显示的次源值却是 75 与 133.33333333333334。对照组把次源价从 100 改到 130，证据摘要确实从 `7e1000c3f3ef…` 变为 `8f821aef6baa…`，数据摘要均为 `a0e12193e42b…`。 [crosscheck.py:164](../gateway/yanzhi_gateway/crosscheck.py#L164) · [provenance.py:71](../gateway/yanzhi_gateway/provenance.py#L71) · [report.py:572](../gateway/yanzhi_gateway/report.py#L572)

**影响与修法。** 报告和 skill 使用的核对范围、冲突值、容差与次源时点可以改变而沿用同一证据标识。按版本定义证据投影，至少纳入已核对字段、两源时点及端点、冲突两侧的值与容差、跳过口径、稳定降级原因码和规则版本。附可检索的主次源规范快照，便于按原证据复算。 [skills/stock-snapshot/SKILL.md:14](../skills/stock-snapshot/SKILL.md#L14) · [report.py:572](../gateway/yanzhi_gateway/report.py#L572)

### P1-3 清单不能隔离同进程重叠运行，部分失败也无记录

**复现。** 在同一个网关进程依次执行 A reset、A 行情、B reset、B 公司、A 财报。实测看到 B 的 ID，其名下只有公司与财报两条，且 `complete=true`。A 的行情在 B 重置时被清掉，A 的财报进入 B。单独一条成功行情也会得到 `complete=true`。MCP 在工具入口拦截的 `periods="bad"` 及 P1-1 的运行时异常均未落账。等价源失败请求 `("600519",99)` 和 `("600519.SH",12)` 已解析成同一证券与同样的 12 期，但清单用原始参数，实测数据摘要分别为 `872744025c37…` 和 `e5a153f6a079…`。 [server.py:22](../gateway/yanzhi_gateway/server.py#L22) · [server.py:115](../gateway/yanzhi_gateway/server.py#L115) · [server.py:162](../gateway/yanzhi_gateway/server.py#L162) · [server.py:186](../gateway/yanzhi_gateway/server.py#L186) · [provenance.py:179](../gateway/yanzhi_gateway/provenance.py#L179)

**影响与修法。** 同一 MCP 进程复用时，ID 无法作为独立运行的归属凭据。给数据工具和清单读取绑定显式运行 ID，按预期步骤结束运行并区分缺失和失败。对框架校验与未捕获工具错误，要么在入口以稳定错误码入账，要么明确限定清单的覆盖范围。对成功解析后发生的错误记录有效参数，另保留原始参数用于诊断。

### P1-4 缓存指纹按源名称划分，同名配置及上游变化会复用旧证据

**复现。** 在一个内存库用两个真实 `TushareAdapter` 实例，分别注入测试 token A/B，并将实例的 `get_quote` 分别替换为返回 100/200 的离线 loader。A 先写入，换 B 后在 TTL 内调用同一证券。两者均使用 `quote:600519.SH:tushare`，B 命中价格 100，B loader 调用数为 0。另让 AKShare 首次失败、腾讯成功，随后恢复 AKShare。在同一路由 TTL 内仍命中腾讯和原校验。调整候选名或顺序后均未命中，观测到 `multi(akshare>tencent)`、`multi(akshare>sina>tencent)`、`multi(akshare>tencent>sina)` 三个不同键。 [server.py:30](../gateway/yanzhi_gateway/server.py#L30) · [server.py:50](../gateway/yanzhi_gateway/server.py#L50) · [cache.py:40](../gateway/yanzhi_gateway/cache.py#L40) · [tushare_adapter.py:24](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24)

**影响与修法。** 改凭据对应的访问范围、接口实现或校验规则后，重启并复用 SQLite 仍可返回上一配置的快照。键加入数据集、路由及口径版本和非敏感访问范围标识，从键和日志中排除凭据。命中时验证实际源与规则版本，给暂时失效切换的结果设独立的有效期或重验方式。

## 复跑入口

在仓库根目录用 `.venv\Scripts\python.exe -B -` 执行下面的 Python。它走真正的 MCP stdio，打印四轮完整摘要。历史回放用 `sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)` 读取 `SELECT key, payload FROM cache`，按 `key.split(":")[0]` 分组，按 `AdapterResult.__dataclass_fields__` 筛选 payload 后构造 `AdapterResult` 返回，再按同样的顺序执行三轮。回退和冲突复跑均从空内存库开始，测试时钟仅用于设置年龄上限附近的精确边界。

~~~python
import json
import os
import sys

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

offline_guard = """
import sys
def offline(event, args):
    if event in {"socket.getaddrinfo", "socket.gethostbyname",
                 "socket.gethostbyaddr", "socket.getnameinfo",
                 "socket.sendto", "socket.sendmsg"}:
        raise OSError("external network disabled")
    if event == "socket.connect" and (
        not isinstance(args[1], tuple) or args[1][0] not in {"127.0.0.1", "::1"}
    ):
        raise OSError("external network disabled")
sys.addaudithook(offline)
"""
exec(offline_guard)  # Windows asyncio can use loopback for its wakeup socket.
child = offline_guard + """
import os, sqlite3
from pathlib import Path
sys.path.insert(0, str(Path("gateway").resolve()))
os.environ["YANZHI_ADAPTER"] = "fixture"
os.environ["YANZHI_CACHE"] = ":memory:"
from yanzhi_gateway.cache import SqliteCache
db = sqlite3.connect(":memory:", check_same_thread=False)
SqliteCache._conn = lambda self: db
from yanzhi_gateway.server import main
main()
"""
forward = [
    ("get_quote", {"symbol": "600519"}),
    ("get_profile", {"symbol": "sh600519"}),
    ("get_financials", {"symbol": "600519.SH", "periods": 4}),
]

async def run(seed, sequences):
    config = StdioServerParameters(
        command=sys.executable, args=["-B", "-c", child],
        env={**os.environ, "PYTHONHASHSEED": str(seed)},
    )
    digests = []
    async with stdio_client(config) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=15) as session:
            await session.initialize()
            for sequence, expected in sequences:
                await session.call_tool("reset_run_manifest", {})
                for tool, args in sequence:
                    assert not (await session.call_tool(tool, args)).is_error
                result = await session.call_tool("get_run_manifest", {})
                m = result.structured_content or json.loads(result.content[0].text)
                assert [e["cache_state"] for e in m["entries"]] == [expected] * 3
                assert [e["tool"] for e in m["entries"]] == [tool for tool, _ in sequence]
                assert all(e["args"]["symbol"] == "600519.SH" for e in m["entries"])
                digests.append((m["data_digest"], m["evidence_digest"]))
                print(seed, expected, sequence[0][0], *digests[-1])
    return digests

async def main():
    runs = await run(7, [(forward, "miss"), (forward, "hit"), (forward[::-1], "hit")])
    runs += await run(89, [(forward[::-1], "miss")])
    assert len(set(runs)) == 1

anyio.run(main)
~~~

