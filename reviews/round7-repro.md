# 第七轮定点复核

**还有 P0 吗？本轮未发现 P0。** 显式选择 `sina` 时，身份未验证的财报在三条路径上均返回 `provenance.degraded=true`，且 `degraded_reason` 均包含「无法验证证券身份」。

| 路径 | 实测缓存状态 | 实测结果 |
| --- | --- | --- |
| 写入后热缓存 | `hit` | 复用写入的财报，上游调用次数保持为 1。返回 `identity_verified=false`、`degraded=true` 和身份提示。 |
| 过期回退 | `stale` | 缓存超出 TTL、仍在回退窗口内，第二次上游调用失败后返回原财报。返回 `identity_verified=false`、`degraded=true`，同时保留过期与身份提示。 |
| 直连首次请求 | `miss` | 空库首次请求调用 Sina 适配器，解析并写入财报。返回 `identity_verified=false`、`degraded=true` 和身份提示。 |

禁用 socket 网络连接及 DNS，设置 `YANZHI_ADAPTER=sina`，使用真实 Sina 适配器和临时 SQLite。将 AkShare 上游替换为一行不含证券代码的合成财报，以 `get_financials("600519", 1)` 触发写入，并通过回拨缓存记录时间和模拟上游故障触发过期回退。一次定点 pytest 执行覆盖三条路径，结果为 `3 passed in 1.37s`。 [第六轮记录](round6-repro.md) · [缓存分支](../gateway/yanzhi_gateway/server.py#L76) · [身份标记与提示](../gateway/yanzhi_gateway/server.py#L122)
