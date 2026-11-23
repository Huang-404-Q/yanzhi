# 第一轮复现性审查

当前实现验证的是**同一顺序下，成功工具调用的主源快照指纹一致**。同一份 fixture 和同一份历史真实源快照都通过了冷、热缓存对比。第二源校验结论可以从「一致」变为「冲突」而保持相同 digest，因此 README 的「结论可复现」超出了实现。

## 哈希口径

| 对象 | 实际参与计算的输入 | 相等所能证明的内容 |
| --- | --- | --- |
| `content_hash` | `data`、`source`、标准化证券代码 `symbol`、原样字符串 `as_of`。对 UTF-8 JSON 做 SHA-256，递归排序对象键，保留数组顺序。 | 这四项的序列化一致。证券代码参与计算，程序版本、接口、字段口径和次源证据均未参与。 |
| MCP manifest `digest` | 按实际记录顺序排列的条目数组。每项有 `tool`、`args`（目前只有 `symbol`）、`source`、`as_of`、`content_hash`。 | 成功调用的上述投影一致。抓取时刻和缓存命中不影响 digest，调用顺序和重复次数会影响。 |
| HTML「复现摘要」 | 报告进程重置 manifest，顺序调用行情、公司信息、4 期财报，截取所得 MCP manifest digest 的前 12 个十六进制字符。 | 与报告内部 manifest 同源。另一 MCP 会话需要相同的有序调用和快照才应得到相同前缀。摘要没有对 HTML 字节或分析输出计算哈希。 |

位置：[provenance.py:23–28](../gateway/yanzhi_gateway/provenance.py#L23)、[46–57](../gateway/yanzhi_gateway/provenance.py#L46)、[77–109](../gateway/yanzhi_gateway/provenance.py#L77)、[server.py:87](../gateway/yanzhi_gateway/server.py#L87)、[report.py:153–168](../gateway/yanzhi_gateway/report.py#L153)、[192](../gateway/yanzhi_gateway/report.py#L192)。

## 实跑结果

使用仓库现有 Python 3.13.7 环境、证券代码 `600519`。fixture 通过真正的 MCP stdio 工具执行。测试只替换 SQLite 连接为内存库，跨进程热跑用 SQLite 镜像在内存间传递。历史库以 `mode=ro&immutable=1` 读取，将历史标准化 payload 作为 `AdapterResult` 喂回网关。实时分支在发起 DNS 或外部连接前拦截，全程离线。下表的命中位按各轮记录顺序排列。

| 执行 | 命中位 | 完整 digest |
| --- | --- | --- |
| fixture 进程 A 冷跑，`PYTHONHASHSEED=7` | 000 | `936bf33fad5225401ac42d0dc48b1f7c8445c95500b94fa5f298fb0cfbff66a7` |
| fixture 进程 B 独立冷跑，`PYTHONHASHSEED=89` | 000 | 同 A 冷跑 |
| fixture 进程 A 热跑，以及独立进程导入 SQLite 镜像后热跑 | 111 | 同 A 冷跑，两次渲染的 HTML 字节有差异 |
| fixture 进程 A 反序热跑：财报 → 公司 → 行情 | 111 | `ca96e14c02c56cd20816e49f7b353bbf554d30a6b8db136c010373fa4615b25c`，三个工具各自的 `content_hash` 不变 |
| 历史真实源回放 `.yanzhi/rep-live.db` | 000 → 111 | 两次均为 `edbd7e3f58c5c675963dd10e29734ec1ea59cb1ed2bc1319a5f672110ba1d8ca` |
| 历史真实源回放 `.yanzhi/rep-live2.db` | 000 → 111 | 两次均为 `cb7e9f43756ff9df9e8ad78f59bd0f968ad5d1bd61746e79f805b2ed1958c682`，前缀与仓库中的 `reports/600519-live.html` 一致 |
| 显式 `tencent` 冷缓存现场分支 | 无记录 | 请求被离线拦截。得到 0 条成功调用和空清单哈希 `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` |

两份历史真实源快照的来源顺序都是腾讯行情、巨潮公司信息、AKShare 财报。行情值和行情时间分别有变化（`14:13:23+08:00` 与 `14:14:14+08:00`），公司和财报数据及 `as_of` 相同。历史回放验证的是固定真实数据的摘要稳定性，现场采集的可用性与解析过程未验证。

## P0

### P0-1 同一 digest 可以对应相反的校验结论

- **位置** [provenance.py:46–54](../gateway/yanzhi_gateway/provenance.py#L46)、[90–103](../gateway/yanzhi_gateway/provenance.py#L90)、[multi.py:38–59](../gateway/yanzhi_gateway/adapters/multi.py#L38)、[report.py:234–237](../gateway/yanzhi_gateway/report.py#L234)、[268–270](../gateway/yanzhi_gateway/report.py#L268)、[stock-snapshot/SKILL.md:13–18](../skills/stock-snapshot/SKILL.md#L13)。
- **复现步骤** 用 `MultiSourceAdapter` 装入两个离线适配器，主源名 `akshare`，价格 100，次源名 `tencent`，两源 `as_of` 均为 `2026-11-21`。先以次源价格 100 跑 `get_quote("600519")`，再清空内存缓存、重置 manifest，以次源价格 130 跑同一调用。渲染两份报告。
- **结论** 两次 `content_hash` 相同，manifest digest 均为 `b79d7af8a4e0fc9bf6d869d508c4938cd9bfaaa43181700402e0b1e705007c4f`。报告和模型收到的交叉校验从 `ok` 变为 `conflict`。端点、单位、字段口径、降级和过期状态也能影响解释，却同样未进入摘要。一个相同的 digest 无法验证这些输入或据此得出的结论。
- **修法** 保留主源快照的内容哈希。新增带版本的分析输入摘要，归档主次源实际返回值和各自的来源、端点、数据时间、字段口径，纳入校验规则版本、校验结果和影响判断的降级及过期状态。回归测试应验证同一数据的常规缓存命中保持输入摘要一致，以及次源从一致变为冲突时输入摘要改变。

## P1

### P1-1 工具完成顺序改变 digest，默认工作流恰好并行

- **位置** [provenance.py:77–103](../gateway/yanzhi_gateway/provenance.py#L77)、[stock-snapshot/SKILL.md:24–29](../skills/stock-snapshot/SKILL.md#L24)、[commands/stock.md:10–13](../commands/stock.md#L10)。
- **复现步骤** 在 fixture 上先按行情 → 公司 → 财报调用，重置后按财报 → 公司 → 行情调用。比较按工具归组的 `content_hash` 以及 manifest digest。
- **结论** 工具输入与各自结果相同，反序后 digest 从 `936bf33fad52…` 变为 `ca96e14c02c5…`。manifest 按追加顺序哈希，与模块说明中「排除调用顺序」相矛盾。并行入口的完成顺序可随缓存或适配器时延变化，同样的三个调用因此可能跨次得到不同摘要。
- **修法** 对可交换的调用，用规范化条目排序后计算快照摘要并保留重复次数，诊断日志继续保存真实顺序。若流程含依赖，用显式步骤和依赖关系固定重放次序。用正序、反序和不同完成时序的并行调用做回归。

### P1-2 manifest 遗漏财报参数和失败，且以进程全局变量划分运行

- **位置** [server.py:21–23](../gateway/yanzhi_gateway/server.py#L21)、[87–95](../gateway/yanzhi_gateway/server.py#L87)、[99–152](../gateway/yanzhi_gateway/server.py#L99)。
- **复现步骤** fixture 分别只调用 `get_financials("600519", 4)` 和 `get_financials("600519", 12)`，调用前重置。然后比较「成功行情」与「成功行情后追加 `get_quote("bad")`」两轮。最后在一次行情后插入另一次逻辑运行的 reset 和公司信息调用，再读取清单。
- **结论** fixture 只有 4 期，4 与 12 请求命中不同缓存键，但清单都只记录 `{"symbol":"600519"}`，digest 同为 `aef5bad2e92f333b3a7e27facdd4b09cc9afa34b05d3c84dabf4e120d3a2941b`。失败不入账，有无失败的一组得到同一 digest，完全失败也可得到看似正常的空清单指纹。进程内重叠运行可互相清空或混入记录，当前 stdio 的常用部署只能缩小这种情况的范围。
- **修法** 保存全部有效参数（例如裁剪后的 `periods`），按需保留原始参数用于诊断。记录成功、错误和缺失项，使用稳定错误码参与分析摘要。显式传递运行 ID，为每次运行隔离清单并标记完成或不完整。

### P1-3 缓存区分适配器名和期数，遗漏源路由配置

- **位置** [server.py:35–45](../gateway/yanzhi_gateway/server.py#L35)、[126–137](../gateway/yanzhi_gateway/server.py#L126)、[cache.py:27–32](../gateway/yanzhi_gateway/cache.py#L27)、[40–74](../gateway/yanzhi_gateway/cache.py#L40)、[registry.py:53–63](../gateway/yanzhi_gateway/registry.py#L53)、[multi.py:14–43](../gateway/yanzhi_gateway/adapters/multi.py#L14)。
- **复现步骤** 同一个内存库先运行 `MultiSourceAdapter`，令 AKShare 失败、腾讯成功。TTL 内换成同名 `multi`，配置为恢复的 AKShare 主源加新浪次源。然后改用显式 `akshare` 再跑作对照。另在 fixture 上请求 2 期、4 期和 12 期。
- **结论** 键是 `kind:normalized_symbol:adapter.name[:variant]`，财报用有效期数 `pN`。换成不同名字的适配器、换 `kind` 或换有效期数均会分开。同名 `multi` 的构成、优先级、启用 Tushare 与否以及实际主次源未入键。已实测换路由后仍立即返回旧腾讯结果，新主次源均未调用，显式 AKShare 则正确未命中。SQLite 的 `source` 列只写不校验，过期回退也按同一键取。固定 `auto` 配置下，TTL 内也可以继续沿用上次故障切换结果和旧校验证据，主源恢复不会触发重新选择。
- **修法** 用带版本的键编码证券、种类、有效参数和有效源策略，覆盖有序源列表、数据集及影响结果的配置。命中时校验实际源和校验证据仍符合该策略。按源存储数据，对故障切换结果采用单独 TTL 或主动重验。凭据本身不入键，必要时使用非敏感的数据访问范围标识。

### P1-4 过期回退状态丢失，旧数据会带上当前抓取时间

- **位置** [cache.py:40–62](../gateway/yanzhi_gateway/cache.py#L40)、[server.py:43–84](../gateway/yanzhi_gateway/server.py#L43)、[report.py:194–202](../gateway/yanzhi_gateway/report.py#L194)、[224–245](../gateway/yanzhi_gateway/report.py#L224)。
- **复现步骤** 用 fixture 生成快照。在内存 SQLite 中把行的 `created_at` 减去 `100000000` 秒，再让公司与财报 loader 抛 `AdapterError`，行情正常返回。另令行情失败，并为同名适配器设置非空的 `degraded_reason`，检查行情响应。
- **结论** 旧公司和财报数据仍被采用，digest 与初次成功相同。单个工具响应会给 `cache_hit=true`、`degraded=true` 和过期原因，也会把 `fetched_at` 改写成本次返回时刻。HTML 只展示行情的降级横幅，其余两项只在清单显示缓存命中，读者无法区分正常命中与过期回退。适配器的通用降级原因还能覆盖行情的具体过期原因。`get_stale` 不校验 TTL，也没有最大允许年龄，直接调用时可返回未过期记录。
- **修法** 持久化原始抓取时间，单独记录本次返回时间。给每个 envelope 提供结构化的命中状态（未命中、有效命中、过期回退）、年龄和降级原因。对每类数据设定回退上限，在原子读取中按有效期和源策略校验，并在 HTML 与分析输入摘要中保留与判断有关的过期状态。

### P1-5 文档承诺了尚未实现的分析级重放

- **位置** [README.md:3–10](../README.md#L3)、[22](../README.md#L22)、[89–90](../README.md#L89)、[规划:14](../金融助手插件-调研与规划-v1.md#L14)、[175–178](../金融助手插件-调研与规划-v1.md#L175)、[246–253](../金融助手插件-调研与规划-v1.md#L246)、[320](../金融助手插件-调研与规划-v1.md#L320)、[347–353](../金融助手插件-调研与规划-v1.md#L347)、[server.py:99–152](../gateway/yanzhi_gateway/server.py#L99)、[stock-snapshot/SKILL.md:29–40](../skills/stock-snapshot/SKILL.md#L29)。
- **复现步骤** 生成一份 fixture manifest，尝试仅凭该 JSON 恢复当时的完整工具响应、用户问题、宿主上下文、模型版本、提示词和采样参数，并调用插件重放。检查工具参数是否接受历史截止时刻，以及现有测试覆盖的范围。
- **结论** 清单的哈希不可逆，SQLite 只保存按键覆盖的当前 payload，缺少以运行 ID 固定的数据与过程。五个 MCP 工具不包含重放入口，行情和财报也不接受历史截止时刻。模型和输出由 CLI 宿主生成。数据是分析的必要输入，用户问题、上下文、模型及其版本、提示词和 skill 版本、模型参数、代码与依赖版本、工具结果及错误同样影响结论。README「每次分析可复现」「全部调用」「同数据必然同哈希」超出当前实现。规划列出的一键复跑、逐字对比和 point-in-time 属于目标。规划中排除 `cache_hit` 的实现说明成立，但后续「两次运行 diff = 0」尚未由此证实。现有 `test_core.py:37–55` 主要验证单条记录和手工切换 `cache_hit`。
- **修法** 将现状写成「成功工具调用的主源快照摘要在有序调用、参数投影及规范化数据一致时相同」，修正文档中的「全部调用」，将分析级重放列为待交付。实现时固化每次运行的完整数据和分析输入，保存输出用于对比。对外部模型无法保证逐字稳定的情况，定义并测试结构化结论的比较规则。实现 point-in-time 需另用可追溯的披露或可用时间及明确截止时刻。

## P2

### P2-1 JSON 字节稳定性受数值和时区表示影响

- **位置** [provenance.py:19–28](../gateway/yanzhi_gateway/provenance.py#L19)、[46–54](../gateway/yanzhi_gateway/provenance.py#L46)、[utils.py:41–51](../gateway/yanzhi_gateway/utils.py#L41)、[tencent_adapter.py:112–117](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L112)、[akshare_adapter.py:71–73](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L71)、[111–113](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L111)、[crosscheck.py:28–29](../gateway/yanzhi_gateway/crosscheck.py#L28)。
- **复现步骤** 用相同 provenance 调用 `make_envelope`，逐对比较 `1/1.0`、`0.0/-0.0`、`0.3/(0.1+0.2)`、字典交换键顺序、列表元素反序，再比较 `2026-11-21T15:00:00+08:00` 和 `2026-11-21T07:00:00Z`。将 NaN、正负无穷和 `None` 传给 `canonical_json`。
- **结论** 交换字符串字典键顺序不改哈希。数值三组、列表反序和同一时刻的不同字符串均改哈希。默认序列化输出 `[NaN,Infinity,-Infinity,null]`，非有限值对 Python 同一序列化器有固定拼写，但违反标准 JSON，且与缺失值 `null` 有别。部分适配器调用 `to_number` 将非有限值变成 `None` 并统一部分整数 float，网关没有统一强制。腾讯时间缺失时使用机器本地日期，AKShare 部分接口写入抓取当日的北京时间日期，原始数据相同跨日也能变哈希。校验中的 `_day` 仅截字符串，未统一时区，遇到同一时刻在两个时区的日期不同就可能误判为跨日。
- **修法** 用带版本的数据类型规范处理金融数值，按字段精度归一或使用精确十进制表示，显式约定整数与小数、负零、缺失与非有限值。严格校验 JSON（`allow_nan=False`）。对有时刻的数据先统一时区，交易日和财报期保留独立类型及精度，未知时间保留为未知并另记抓取时间。

### P2-2 财报字典键顺序虽然不改哈希，却会改变判定或展示

- **位置** [provenance.py:23–24](../gateway/yanzhi_gateway/provenance.py#L23)、[crosscheck.py:32–47](../gateway/yanzhi_gateway/crosscheck.py#L32)、[61–75](../gateway/yanzhi_gateway/crosscheck.py#L61)、[report.py:305–334](../gateway/yanzhi_gateway/report.py#L305)。
- **复现步骤** 同一期主源放入「营业总收入=100」和「营业收入=130」，次源只给「营业总收入=100」。颠倒主源两指标的字典插入顺序，比较两次 `content_hash` 和 `compare_financials`。再用包含 13 个非优先指标的财报，颠倒其插入顺序，比较 `_financials_table`。
- **结论** 两组各自都有相同的内容哈希。第一组的比对结果会从 `ok` 变为 `conflict`，因为别名查找选中首个匹配。第二组的 HTML 会选入不同的 12 个指标，超出了单纯的行顺序差异。
- **修法** 为每项财务口径定义精确别名和固定优先级，保留选中的原字段。报告剩余指标先按明确顺序排序，再截取。回归测试置换字典键顺序，断言选中的口径和指标集合一致。

### P2-3 HTML 的短摘要不能独立校验报告

- **位置** [report.py:153–168](../gateway/yanzhi_gateway/report.py#L153)、[192–202](../gateway/yanzhi_gateway/report.py#L192)、[239–245](../gateway/yanzhi_gateway/report.py#L239)、[270](../gateway/yanzhi_gateway/report.py#L270)、[292–295](../gateway/yanzhi_gateway/report.py#L292)、[358–365](../gateway/yanzhi_gateway/report.py#L358)。
- **复现步骤** 同数据生成 fixture 的冷、热快照，分别 `render_report`，比较报告摘要和 HTML 字节。把报告摘要与同顺序 MCP 调用的完整 digest 前 12 位对比。
- **结论** 短摘要一致，HTML 会因命中横幅、出处表的命中列及生成时刻而变化。报告只给 48 位前缀，离开 MCP 完整清单很难定位历史输入，也无法校验 HTML 完整性。页脚「只覆盖数据内容、来源与数据时间」未说明调用名、参数投影、证券代码和顺序。
- **修法** 在报告里提供可检索的完整 manifest digest 和版本，短前缀仅作显示。需要验证报告字节时，单独发布 HTML 文件的完整 SHA-256。需要逐字重放时，固定用于渲染的输入、模板版本和生成时间，并定义缓存诊断字段的比较方式。

## 复跑方法

在仓库根目录使用现有 `.venv`，通过 MCP stdio 启动 `yanzhi_gateway.server`。把 SQLite 连接替换为测试进程内存库，避免写工作树及用户缓存。每轮先调用 `reset_run_manifest`，再按 `get_quote`、`get_profile`、`get_financials(periods=4)` 顺序调用，最后读 `get_run_manifest`。在同一进程内立即重做得到热缓存；另起两个进程做独立冷跑，或用 `sqlite3.Connection.serialize()/deserialize()` 向新进程传递热缓存。以下脚本可从仓库根目录直接送入 `.\.venv\Scripts\python.exe -B -` 的 stdin，以网关公开函数和报告入口重算 fixture、历史真实源与离线失败分支的摘要。每组最多两次输出。

~~~python
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path("gateway").resolve()))
os.environ["YANZHI_ADAPTER"] = "fixture"
os.environ["YANZHI_CACHE"] = str(Path.cwd() / "in-memory-only.db")

def offline(event, args):
    if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.connect"}:
        raise OSError("offline audit: outbound network disabled")

sys.addaudithook(offline)
from yanzhi_gateway.cache import SqliteCache

db = sqlite3.connect(":memory:")
SqliteCache._conn = lambda self: db
from yanzhi_gateway import server
from yanzhi_gateway.adapters.base import AdapterResult, DataAdapter
from yanzhi_gateway.registry import get_adapter
from yanzhi_gateway.report import build_snapshot, render_report

def repeat(label):
    cold = build_snapshot("600519")
    warm = build_snapshot("600519")
    a, b = (snapshot["manifest"] for snapshot in (cold, warm))
    assert a["digest"] == b["digest"]
    assert not any(entry["cache_hit"] for entry in a["entries"])
    assert all(entry["cache_hit"] for entry in b["entries"])
    assert a["digest"][:12] in render_report(cold)
    print(label, a["digest"])

repeat("fixture")
server.reset_run_manifest()
server.get_financials("600519", 4)
server.get_profile("600519")
server.get_quote("600519")
print("fixture reverse", server.get_run_manifest()["digest"])

for name in ("rep-live.db", "rep-live2.db"):
    server._cache.clear()
    path = (Path(".yanzhi") / name).resolve()
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as prior:
        rows = {key.split(":")[0]: json.loads(value)
                for key, value in prior.execute("SELECT key, payload FROM cache")}

    class Recorded(DataAdapter):
        name = "multi"

        def get_quote(self, symbol):
            return AdapterResult(**rows["quote"])

        def get_profile(self, symbol):
            return AdapterResult(**rows["profile"])

        def get_financials(self, symbol, periods=4):
            return AdapterResult(**rows["financials"])

    server._adapter = Recorded()
    repeat(name)

server._cache.clear()
server.reset_run_manifest()
server._adapter = get_adapter("tencent")
print(server.get_quote("600519")["error"], server.get_run_manifest()["digest"])
~~~
