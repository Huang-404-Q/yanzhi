# 第七轮对抗复核

**还有 P0 吗？未发现。** 对显式 `sina` 返回且标记 `identity_verified=False` 的财报，三条路径均返回 `provenance.degraded=True`，且 `provenance.degraded_reason` 均包含一次「无法验证证券身份」。

| 路径 | 离线实测 |
| --- | --- |
| 写入后热缓存 | `cache_state=hit`，沿用已写入的财报，未再次请求新浪，身份提示保留。 [热缓存读取](../gateway/yanzhi_gateway/server.py#L76) |
| 过期回退 | `cache_state=stale`，实时源失败后返回同一条过期记录，原因同时包含源失败和身份提示。HTML 横幅显示过期回退，身份提示位于「技术详情」。 [过期回退](../gateway/yanzhi_gateway/server.py#L85) · [HTML 横幅](../gateway/yanzhi_gateway/report.py#L319) · [横幅摘要](../gateway/yanzhi_gateway/report.py#L412) |
| 直连首次请求 | `cache_state=miss`，显式 `sina` 适配器返回未验证标记，网关在写入缓存和首次返回时带上降级与身份提示。 [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [写入和统一读取校验](../gateway/yanzhi_gateway/server.py#L101) |

离线运行一次 `pytest`，仓库原有 52 项通过。临时定点用例的中文列名经 PowerShell 管道变成问号，触发 `KeyError`。用 Unicode 转义修正合成回包后，以独立脚本调用实际 `sina` 适配器和临时 SQLite，三条路径及 HTML 断言全部通过。
