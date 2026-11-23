# 研值 YanZhi 第七轮产品确认

**本轮定点范围内没有 P0。** 显式选择 `sina` 且财报来源标记 `identity_verified=false` 时，直连首次请求（`miss`）、写入后热缓存（`hit`）和实时源失败后的过期回退（`stale`）均返回 `provenance.degraded=true`，`degraded_reason` 均包含「无法验证证券身份」。第五轮格式的 `v2` 热缓存即使存有 `degraded=false`，读取时也会补上降级标记和身份提示。 [第六轮评审](round6-product.md) · [网关读取与降级](../gateway/yanzhi_gateway/server.py#L76)

HTML 在首次请求和热缓存命中时直接展示身份提示。过期回退的横幅摘要显示「实时源失败，使用过期缓存」，展开「技术详情」可见身份提示。 [HTML 警示](../gateway/yanzhi_gateway/report.py#L318) · [横幅摘要](../gateway/yanzhi_gateway/report.py#L412)

全程离线。用无证券代码的模拟回包和临时 SQLite 核验上述路径，运行一次 pytest，52 项通过。
