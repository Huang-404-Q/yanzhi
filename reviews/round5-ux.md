# 第五轮 P0 确认（UX）

**(1) 有 1 项 P0。** 显式选择 `sina` 时，无证券代码的回包仍能经缓存挂到请求证券名下。离线复现 `600519.SH` 报告显示未验证的 EPS 99。新抓取会显示身份警示，但改动前写入的 `v2` 热缓存仍无警示，新写入的 `v2` 缓存过期回退时也会丢掉身份警示。 [直连入口](../gateway/yanzhi_gateway/registry.py#L22) · [新浪回包](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [热读与过期回退](../gateway/yanzhi_gateway/server.py#L76) · [新抓取标记](../gateway/yanzhi_gateway/server.py#L101)

**(2) 七项修复复核。** 离线 pytest 50 项通过。复核期间网关新增身份警示，已对更新后的缓存和报告路径另做离线复现。

- **缓存 schema v2、旧缓存不可复用｜`v1` 隔离已修。** 缓存键包含 `v2`。植入 `v1` 财报条目后，热读与过期回退均未返回旧值。本轮早期写入的同版本 `v2` 缓存仍可复用。 [缓存版本](../gateway/yanzhi_gateway/server.py#L30) · [读取路径](../gateway/yanzhi_gateway/server.py#L76)
- **新浪财报身份未验证不计证据｜双源核对已修。** 多源路由跳过未验证的新浪财报，兜底时会标记降级并注明身份未验证。直连的缓存展示仍有上述 P0。 [多源财报](../gateway/yanzhi_gateway/adapters/multi.py#L121)
- **Bearer／JSON 脱敏｜部分修复。** 第四轮常见格式的回归用例通过。离线复现含 `+` 或 `/` 的 Bearer 值、含转义引号的 JSON 凭据仍会残留。 [脱敏逻辑](../gateway/yanzhi_gateway/utils.py#L114) · [回归用例](../gateway/tests/test_round1_fixes.py#L141)
- **报告 `complete` 状态｜第四轮所报的正文矛盾已修。** HTML、CLI 与 MCP 报告共用 `report_state`。空指标财报使报告为 `partial`，正文显示「是否完整：否」。 [状态判定](../gateway/yanzhi_gateway/report.py#L256) · [正文](../gateway/yanzhi_gateway/report.py#L399) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L225)
- **`--locked`｜配置与示例已补齐。** 双端 MCP 配置、README、`/report` 回退与技能命令均带此参数。 [Claude](../.mcp.json#L7) · [Codex](../.codex-plugin/mcp.json#L7) · [README](../README.md#L64) · [命令](../commands/report.md#L21) · [技能](../skills/stock-snapshot/SKILL.md#L94)
- **空模块判定｜部分修复。** 无财报指标时正确显示为空。展示期缺失或所有非空值都落在展示期之外时，财报仍判 `ok`，其余模块正常时整份报告误判 `complete`。 [模块判定](../gateway/yanzhi_gateway/report.py#L238) · [财报渲染](../gateway/yanzhi_gateway/report.py#L529)
