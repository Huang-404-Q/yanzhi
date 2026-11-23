# 第七轮定点确认（data）

**还有 P0 吗？没有。本轮复核的第六轮 P0-1 已关闭。** 显式 `YANZHI_ADAPTER=sina` 时，`get_financials("600519")` 对 `identity_verified=false` 的财报在三条路径上均返回 `provenance.degraded=true`，且 `provenance.degraded_reason` 均包含「无法验证证券身份」。[第六轮记录](round6-data.md) · [网关统一身份检查](../gateway/yanzhi_gateway/server.py#L122)

| 路径 | 离线实测 |
| --- | --- |
| 写入后热缓存 | `hit`，未再次调用源端。模拟第六轮所述的旧 v2 缓存，原条目为 `degraded=false` 且无警示，读出时仍强制降级并补上身份提示。 |
| 过期回退 | 源端失败后返回 `stale`，同时显示过期提示和身份提示。新写入和旧 v2 条目均通过。 |
| 直连首次请求 | 空缓存下返回 `miss`，实际走新浪适配器解析合成回包，返回降级标记和身份提示。 |

全程离线，使用临时 SQLite 和合成新浪回包。`pytest` 执行一次，仓库原有 52 项全部通过，临时探针因 PowerShell 管道传入的中文列名编码错误失败。修正探针编码后独立运行，三条路径及旧 v2 缓存的断言全部通过。
