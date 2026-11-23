# 第五轮对抗复核

## 1. 还有 P0 吗？

**未发现 P0。** 沿用第四轮分级，离线复核未发现无需特殊前提即可造成大范围静默误报或不可逆动作的路径。一次 pytest 共 50 项通过。另用合成回包、临时 SQLite 和 HTML 验证下列边界。

## 2. 七项修复判定

| 项目 | 判定 | 证据 |
| --- | --- | --- |
| 缓存 schema v2 | **已修。** | `v2` 进入缓存键，常规读取和过期兜底共用该键。 [网关](../gateway/yanzhi_gateway/server.py#L28-L43) · [读取与兜底](../gateway/yanzhi_gateway/server.py#L69-L89) |
| Sina 财报身份未验证不计证据 | **双源证据已修。** | 实测新浪财报未进入 `checked`。多源仅在无已验证结果时降级采用，交叉校验为 `unavailable`。直选 `sina` 仍返回 `fields.identity_verified=False`，该结果自身的 `degraded` 仍为 `False`。 [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228-L239) · [多源](../gateway/yanzhi_gateway/adapters/multi.py#L121-L176) |
| Bearer／JSON 脱敏 | **部分修复。** | 第四轮的普通 Bearer 和普通 JSON 字符串值均已遮盖。合成 Bearer 值含 `+`、`/`、`=` 时仍泄露后缀，JSON 值内的转义引号也会使后缀进入诊断页。 [脱敏](../gateway/yanzhi_gateway/utils.py#L114-L136) · [诊断页](../gateway/yanzhi_gateway/report.py#L694-L701) |
| 报告 `complete` 状态 | **已修。** | 三个模块有内容且均未降级、未使用过期缓存时才为 `complete`。有可用模块但存在缺失或降级时为 `partial`。HTML、MCP 和 CLI 共用此判定。 [报告状态](../gateway/yanzhi_gateway/report.py#L256-L285) · [MCP](../gateway/yanzhi_gateway/server.py#L218-L230) · [CLI](../gateway/yanzhi_gateway/report.py#L735-L757) |
| `--locked` | **已修。** | Claude Code、Codex 启动配置和报告示例均带 `--locked`。`uv lock --check --offline` 通过。宿主启动未实测。 [Claude Code](../.mcp.json#L4-L12) · [Codex](../.codex-plugin/mcp.json#L4-L12) · [CLI 示例](../commands/report.md#L21) |
| 空模块判定 | **状态已修。** | 实测单个空模块或全 `null` 财报使报告为 `partial`，三个都空时为 `failed`。三个都空的诊断页仍缺逐模块说明。 [判定](../gateway/yanzhi_gateway/report.py#L238-L270) · [诊断页](../gateway/yanzhi_gateway/report.py#L694-L711) |
| 旧缓存不可复用 | **v1 升级隔离已修。** | 实测有效 v1 行无法命中，过期 v1 行遇源故障也无法兜底。第四轮的同版本旧观测覆盖仍可复现。v2 中 14:00／100 先写入，13:50／90 后写入，下一次命中仍返回 90。 [读取与兜底](../gateway/yanzhi_gateway/server.py#L69-L89) · [SQLite 写入条件](../gateway/yanzhi_gateway/cache.py#L67-L84) |
