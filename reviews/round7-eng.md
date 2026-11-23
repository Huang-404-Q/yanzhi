# 研值 YanZhi 工程复核 · 第七轮

**还有 P0 吗？没有。** 本轮仅复核显式 `sina` 来源的身份未验证财报。三条路径均返回 `provenance.fields.identity_verified=false`、`provenance.degraded=true`，且 `degraded_reason` 包含「无法验证证券身份」。HTML 也包含该提示，过期回退时可在「技术详情」中看到。

| 路径 | 离线实测 |
| --- | --- |
| 写入后热缓存 | `cache_state=hit`，未再次调用上游，降级和身份提示均保留。模拟第六轮缺少降级和提示的旧 `v2` 缓存，也在读取时补齐。 |
| 过期回退 | `cache_state=stale`，上游失败后使用过期缓存，降级原因同时包含过期说明和身份提示。 |
| 直连首次请求 | `cache_state=miss`，首次响应和新写入的 SQLite 缓存都已标记降级并带身份提示。 |

显式选择 `sina`，请求 `600519.SH`，用没有证券标识、EPS 为 99 的上游替身回包和临时 SQLite 验证。三条路径在生成响应前统一检查身份标记。 [第六轮记录](round6-eng.md) · [新浪财报身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [统一读取检查](../gateway/yanzhi_gateway/server.py#L122) · [HTML 提示](../gateway/yanzhi_gateway/report.py#L318)

使用项目虚拟环境离线运行一次 pytest，41 项通过，11 项因默认 pytest 临时目录访问被拒而在准备阶段报错。上述三条路径的独立离线复测全部通过。
