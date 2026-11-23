# 研值 YanZhi 工程复核 · 第六轮

## 1. 还有 P0 吗

**有，1 项。显式 `sina` 的缓存路径仍能无证券身份警示地展示财报。** 离线请求 `600519.SH`，用无证券标识、EPS 为 99 的新浪回包复测。热命中第五轮格式的 `v2` 缓存时，MCP 仍返回 `identity_verified=false`、`degraded=false`。本轮新写入的 `v2` 缓存过期且上游失败时，MCP 仍返回该指标，降级原因只提示缓存过期。两条路径生成的 HTML 都展示 EPS 99.00，均缺少证券身份警示。 [缓存读与过期回退](../gateway/yanzhi_gateway/server.py#L76) · [新浪身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [报告警示](../gateway/yanzhi_gateway/report.py#L318)

## 2. 四项确认

| 项目 | 结论与证据 |
| --- | --- |
| 显式 `sina` 身份警示 | **部分成立。** 实时读取和本轮新写入的热缓存均标记降级，MCP 和 HTML 均能看到身份警示。旧 `v2` 热命中和本轮 `v2` 过期回退仍有上述缺口。 [警示生成与响应](../gateway/yanzhi_gateway/server.py#L101) |
| 缓存 `v2` | **版本隔离成立。** 键含 `@v2`，财报期数分键。实测未过期 `v1` 触发重新取数，只有过期 `v1` 且上游失败时返回 `SOURCE_ERROR`。第五轮与当前共用 `v2` 键，旧 `v2` 仍可命中。 [键版本](../gateway/yanzhi_gateway/server.py#L28) · [期数变体](../gateway/yanzhi_gateway/server.py#L192) |
| 脱敏 | **部分成立。** 常见 Bearer 和 JSON 凭据可遮盖。用合成值复测，含 `+` 或 `/` 的 Bearer 和包含转义引号的 JSON 字符串仍在 MCP 错误响应中泄露凭据后缀。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) · [MCP 错误响应](../gateway/yanzhi_gateway/server.py#L143) |
| 报告完整状态 | **三端一致，完整性判定有缺口。** HTML、MCP、CLI 均将正常样本判为 `complete`，将空财报、降级或过期缓存样本判为 `partial`。用有指标值但无报告期的合成快照复测，三端仍判为完整，HTML 财报区却提示无可展示指标。 [模块和报告状态](../gateway/yanzhi_gateway/report.py#L238) · [财报渲染](../gateway/yanzhi_gateway/report.py#L529) · [MCP](../gateway/yanzhi_gateway/server.py#L222) · [CLI](../gateway/yanzhi_gateway/report.py#L735) |

项目虚拟环境中离线完成一次 pytest，**51 项通过**。此前系统 Python 的 MCP 版本不匹配，pytest 在收集阶段中止。上述边界用替身回包和临时 SQLite 复测。
