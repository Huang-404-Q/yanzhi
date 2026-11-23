# 研值 YanZhi 第七轮安全确认

**还有 P0 吗？本轮定点复核未发现 P0。** 显式选择 `sina` 时，证券身份未验证的财报在三条路径上均返回 `provenance.degraded=true`，且 `provenance.degraded_reason` 均包含「无法验证证券身份」。

| 路径 | 核验结果 |
| --- | --- |
| 直连首次请求（`miss`） | 新浪适配器将财报标记为 `identity_verified=false`。网关写入 SQLite 前设置降级状态和身份提示，并随首次响应返回。 [新浪适配器](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222-L239) · [写入分支](../gateway/yanzhi_gateway/server.py#L100-L120) |
| 写入后热缓存（`hit`） | 命中后保留降级状态和身份提示，未再次调用数据源。模拟修复前的 v2 条目仅保留 `identity_verified=false`，读出时也会补齐降级状态和提示。 [命中分支](../gateway/yanzhi_gateway/server.py#L76-L82) · [统一读取校验](../gateway/yanzhi_gateway/server.py#L122-L152) |
| 过期回退（`stale`） | 缓存超过 TTL 后模拟实时源失败，返回同一份旧数据。降级原因同时包含过期提示和身份提示。HTML 的财报警示栏显示过期摘要，展开「技术详情」可见身份提示。 [过期分支](../gateway/yanzhi_gateway/server.py#L83-L99) · [统一读取校验](../gateway/yanzhi_gateway/server.py#L122-L152) · [HTML 警示栏](../gateway/yanzhi_gateway/report.py#L318-L324) · [过期摘要](../gateway/yanzhi_gateway/report.py#L412-L418) |

全程离线。pytest 运行一次，52 项通过。另以模拟的新浪财报回包和独立 SQLite 缓存，通过 `get_financials` 核对三种返回状态、身份字段、降级状态和提示，并检查 HTML 渲染。pytest 的工作区临时目录继承父目录访问权限，避免第六轮的 `tmp_path` 权限问题。 [第六轮记录](round6-sec.md)
