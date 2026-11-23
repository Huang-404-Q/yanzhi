# 研值 YanZhi 第七轮打包定点复核

**还有 P0 吗？本次复核范围内没有。** 显式选用 `sina` 时，身份未验证的财报在三条路径上都返回 `provenance.degraded=true`，并带「无法验证证券身份」提示。

| 读取路径 | 离线实测 |
| --- | --- |
| 直连首次请求 `miss` | 空缓存调用新浪适配器，返回降级状态和身份提示，并写入 SQLite。 [首次读取与写入](../gateway/yanzhi_gateway/server.py#L84) |
| 写入后热缓存 `hit` | 同一请求命中刚写入的条目，未再次调用数据源，返回降级状态和身份提示。 [热缓存读取](../gateway/yanzhi_gateway/server.py#L76) |
| 过期回退 `stale` | 将同一条目设为过期并模拟源请求失败，回退结果同时保留身份提示和过期提示。 [过期回退](../gateway/yanzhi_gateway/server.py#L85) |

三条路径均保留 `fields.identity_verified=false`。返回前的公共检查强制标记降级，并补齐缺失的身份提示，覆盖了第六轮发现的过期回退提示丢失。 [返回前检查](../gateway/yanzhi_gateway/server.py#L122) · [第六轮打包复核](round6-packaging.md)

离线运行一次 `pytest`，52 项通过。定点复测使用合成 AkShare 回包、真实新浪适配器和独立 SQLite，网络连接尝试为零。断言通过后，Windows 因 SQLite 文件仍被占用而使外层脚本退出码为 1，临时文件已在进程退出后清理。
