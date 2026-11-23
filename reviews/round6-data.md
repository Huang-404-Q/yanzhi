# 第六轮金融数据最终确认

## (1) 还有 P0 吗

**有，P0-1 仍可由第五轮写入的 v2 缓存触发。** 按第五轮结构预置未过期的新浪财报缓存后，显式 `YANZHI_ADAPTER=sina` 的 MCP `get_financials("600519")` 直接返回合成 EPS 99，来源字段显示 `identity_verified=false`，但 `degraded=false`，没有身份警示，也未重新取数。当前网关只在写入时生成身份警示，命中同版缓存时沿用原标记。 [第五轮复核](round5-data.md) · [缓存命中](../gateway/yanzhi_gateway/server.py#L69) · [新数据标记](../gateway/yanzhi_gateway/server.py#L101)

## (2) 四项结论

| 项目 | 结论 |
| --- | --- |
| 显式 `sina` 身份警示 | 部分成立。新取数及其有效缓存命中均有 `degraded=true` 和身份警示。第五轮写入的 v2 缓存可绕过警示。过期回退保留降级状态，但会用过期提示覆盖身份警示。 [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [过期回退](../gateway/yanzhi_gateway/server.py#L84) |
| 缓存 v2 | 成立。缓存键含 `v2`，有效或过期的 `v1` 均无法复用。第五轮写入的 `v2` 仍可命中。 [缓存键与读取](../gateway/yanzhi_gateway/server.py#L30) |
| 脱敏 | 部分成立。普通 Bearer 和 JSON token 已脱敏。含 `+`、`/`、`~` 的 Bearer 值和含转义双引号的 JSON token 仍会残留凭据后缀。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) |
| 报告 `complete` | 状态判定成立。CLI、MCP 和 HTML 共用判定，三模块均有可用数据且无降级、无过期缓存时才为 `complete`。离线拼入第五轮缓存命中的财报后，即使 `identity_verified=false`，三模块齐全的快照仍会得到 `complete`。 [状态判定](../gateway/yanzhi_gateway/report.py#L238) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L223) · [HTML](../gateway/yanzhi_gateway/report.py#L282) |

全程离线。pytest 执行一次，51 项全部通过。上述边界另用合成回包和临时 SQLite 验证。
