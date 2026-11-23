# 第四轮可复现复核

## 1. 还有 P0 吗

**本次可复现性复核未发现 P0。** 首轮的摘要碰撞未复现。固定主源价格 100，次源价格从 100 改为 75，交叉校验从 `ok` 变为 `conflict`，`data_digest` 保持相同，`evidence_digest` 从 `523ac4991732…` 变为 `49ca950bfb6a…`。两轮结果一致。 [第三轮记录](round3-repro.md) · [首轮反例](round1-repro.md#p0-1-同一-digest-可以对应相反的校验结论)

## 2. 摘要稳定性与证据覆盖

**`data_digest` 稳定。** 固定快照、来源、数据时点和有效参数，两轮都走真实 MCP stdio，并使用各自的空 SQLite 内存库。正序依次取行情、公司、4 期财报，反序只调换调用顺序。每组先重置清单，并核对实际调用顺序、命中状态、规范证券 `600519.SH` 和财报期数。 [摘要投影与排序](../gateway/yanzhi_gateway/provenance.py#L165)

| 轮次 | 独立进程与 `PYTHONHASHSEED` | 顺序及缓存实测 | `data_digest` 前 12 位 |
| --- | --- | --- | --- |
| 1 | PID 53648，种子 7 | 正序 3 miss → 正序 3 hit → 反序 3 hit | `b9b44cbe6ac9` |
| 2 | PID 64196，种子 89 | 反序 3 miss → 反序 3 hit → 正序 3 hit | `b9b44cbe6ac9` |

六组的完整 `data_digest` 均为 `b9b44cbe6ac9fbe7d7275334eed4cfbe7332f028a28a8111686004b63b6e19ee`，与第三轮 fixture 一致。两轮使用本地 Python 3.13.7，在客户端和 MCP 子进程阻断外部网络。仓库测试离线运行，47 项通过。

**`evidence_digest` 覆盖实际核对的行情字段与财报指标及期间。** 两轮均通过真实网关和聚合适配器，使用可控的离线源响应。每组固定主源快照，表内为证据摘要前缀，比较使用完整摘要。 [证据投影](../gateway/yanzhi_gateway/provenance.py#L71) · [行情口径过滤](../gateway/yanzhi_gateway/adapters/multi.py#L17) · [财报期间核对](../gateway/yanzhi_gateway/crosscheck.py#L281)

| 仅改变的证据条件 | 观察 | `evidence_digest` 前缀 |
| --- | --- | --- |
| 次源 PE 口径由动态改为 TTM | 核对范围由 `price, volume, pe_dynamic` 缩至 `price, volume`，两次均为 `ok` | `523ac4991732` → `5c61c48fdd15` |
| 次源少一个 EPS 期间 | 核对范围由 `2026-09-30`、`2026-06-30` 缩至 `2026-09-30` | `5d2cef492d97` → `1d897c4e447d` |
| 次源时点晚 1 秒、晚 6 秒、仅次源端点变化 | 1 秒和端点分支保留原核对范围，6 秒分支跳过 `volume` | 基准 `523ac4991732`，分别变为 `030afead6928`、`e333061468f0`、`c90514814b7b` |
| 次源价格 75 与 `400/3` | 两次均分歧 25%，实际冲突值可区分 | `49ca950bfb6a`、`14b5ea1bbfd9` |
| 正常读取后刷新失败，回退同一过期快照 | `miss` → `stale`，数据摘要保持相同 | `523ac4991732` → `b68033c12be7` |

各行情变体的数据摘要一致，两个财报变体的数据摘要也一致。次源超时与停牌或无有效报价仍共享 `ec0e7bde13d0…`，证据覆盖到共同的 `unavailable` 状态。 [次源失败分支](../gateway/yanzhi_gateway/adapters/multi.py#L60) · [证据投影](../gateway/yanzhi_gateway/provenance.py#L71)

**文档明确写明证据摘要不保证跨时间稳定。** README 和 stock-snapshot 均说明证据摘要用于当次审计，README 指定跨运行数据比较使用 `data_digest`。 [README](../README.md#L117) · [stock-snapshot](../skills/stock-snapshot/SKILL.md#L78)