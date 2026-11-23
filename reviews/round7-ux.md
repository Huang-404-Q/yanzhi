# 第七轮定点确认（UX）

**没有 P0。** 显式选择 `sina`，以无证券代码的模拟回包请求 `600519.SH` 财报，以下三条路径均返回 `degraded=true`，且降级原因均含「无法验证证券身份」。

| 路径 | 验证结果 |
| --- | --- |
| 写入后热缓存（`hit`） | 热命中时未再次调用上游，HTML 财报警示横幅显示身份提示。模拟第六轮所述的旧 `v2` 条目（有身份标记、无降级原因）也通过。 |
| 过期回退（`stale`） | 模拟上游失败后回退到过期缓存，返回同时带过期说明和身份提示。HTML 横幅摘要显示过期说明，身份提示在「技术详情」内。 |
| 直连首次请求（`miss`） | 空缓存下经显式新浪适配器首次取数，返回时即降级，HTML 财报警示横幅显示身份提示。 |

三条路径在生成响应前统一检查 `fields.identity_verified`。 [显式选源](../gateway/yanzhi_gateway/registry.py#L22) · [缓存读取与回退](../gateway/yanzhi_gateway/server.py#L76) · [身份警示](../gateway/yanzhi_gateway/server.py#L122) · [HTML 横幅摘要](../gateway/yanzhi_gateway/report.py#L412)

项目 `.venv` 离线运行一次 pytest，**53 项通过**，含本轮定点用例。
