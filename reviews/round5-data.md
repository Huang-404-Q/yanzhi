# 第五轮金融数据复核

## (1) 还有 P0 吗

**有，P0-1 仍可经新浪直连复现。** 设 `YANZHI_ADAPTER=sina`，用无证券身份、EPS 为 99 的合成新浪回包调用 MCP `get_financials("600519")`。首次响应将 EPS 99 归到 600519，`degraded=false`，`cross_check={}`，仅在 `provenance.fields.identity_verified` 留有 `false`。第二次命中 v2 缓存，仍返回同样的数据和标记。直连选择绕过了多源适配器的身份降级逻辑。 [第四轮复核](round4-data.md) · [源选择](../gateway/yanzhi_gateway/registry.py#L22) · [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [网关写缓存](../gateway/yanzhi_gateway/server.py#L100)

## (2) 七项复核

| 项目 | 结论 |
| --- | --- |
| 缓存 schema v2 | 已修。网关生成的缓存键包含 `v2`。 [缓存键](../gateway/yanzhi_gateway/server.py#L30) |
| 新浪财报身份未验证不计证据 | 双源核对已修。合成同值回包得到 `unavailable`，无已核对字段。可验证身份的源全部失败时，多源路径带降级提示返回新浪数据，命中缓存后也保留提示。直连仍有上述 P0。 [多源财报](../gateway/yanzhi_gateway/adapters/multi.py#L121) |
| Bearer / JSON 脱敏 | 部分修复。常见 Bearer 和普通 JSON 字符串 token 已脱敏。离线验证含 `+`、`/`、`~` 的 Bearer 值以及含转义双引号的 JSON token 仍会残留凭据后缀。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) |
| 报告 `complete` 状态 | 已修。三模块均有数据且无降级、无过期缓存才是 `complete`。CLI、MCP 和 HTML 均据此判定。离线验证了完整、降级和过期分支。 [报告状态](../gateway/yanzhi_gateway/report.py#L256) · [HTML](../gateway/yanzhi_gateway/report.py#L399) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L218) |
| `--locked` | 已修。Claude Code、Codex 的 MCP 配置及报告 CLI 示例均带该选项，离线锁文件检查通过。 [Claude Code](../.mcp.json#L7) · [Codex](../.codex-plugin/mcp.json#L7) · [报告命令](../commands/report.md#L21) |
| 空模块判定 | 已修。空响应及全空财报指标判为 `empty`。有可用模块时为 `partial`，全部不可用时为 `failed`。 [模块判定](../gateway/yanzhi_gateway/report.py#L238) |
| 旧缓存不可复用 | 已修。将有效和过期的 v1 财报记录写入临时 SQLite 后，验证两者分别无法命中常规读取和换源失败后的回退。 [缓存读取与回退](../gateway/yanzhi_gateway/server.py#L69) |

全程离线。单次 pytest 为 41 通过、9 项在设置阶段因 Windows 拒绝访问默认 pytest 临时目录而未执行。上述定向复核独立通过。
