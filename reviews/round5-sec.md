# 研值 YanZhi 第五轮安全确认

## 1. 还有 P0 吗

**本轮未发现安全 P0。** 全程离线，pytest 一次运行，50 项通过。另用模拟回包和临时 SQLite 核对了财报、缓存、脱敏与报告状态。Claude Code 和 Codex 宿主启动未实测。

## 2. 第四轮问题是否已修

- **缓存 schema v2｜已修。** 网关将 `v2` 纳入缓存键。 [版本与键](../gateway/yanzhi_gateway/server.py#L28-L58)
- **Sina 财报身份未验证时不计双源证据｜已修。** 模拟回包验证了自动模式跳过新浪的双源比对，仅在可验证身份的来源全部失败时带降级提示兜底。显式选择 `sina` 时，MCP 返回的 `fields.identity_verified` 为 `false`，但报告不提示身份未验证，数据也可写入 `v2` 缓存并再次命中。 [新浪身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L229-L240) · [多源判定](../gateway/yanzhi_gateway/adapters/multi.py#L121-L176) · [直接选源](../gateway/yanzhi_gateway/registry.py#L19-L26) · [报告提示](../gateway/yanzhi_gateway/report.py#L318-L324)
- **Bearer / JSON 脱敏｜部分修复。** 第四轮的常规 Bearer 与 JSON `token` 样例已通过。含 `+` 或 `/` 的 Bearer 值仍可残留后半段，JSON `access_token` 仍会原样保留。非法证券代码也仍原样返回并进入运行清单。 [脱敏](../gateway/yanzhi_gateway/utils.py#L114-L136) · [错误返回](../gateway/yanzhi_gateway/server.py#L136-L144)
- **报告 `complete` 状态｜已修。** HTML、MCP 和 CLI 共用 `report_state`。有可用内容且部分模块为空、降级或使用过期缓存时，返回 `partial`，正文显示「本次运行是否完整：否」。运行清单的同名字段仍表示工具调用全部成功。 [判定](../gateway/yanzhi_gateway/report.py#L256-L270) · [正文](../gateway/yanzhi_gateway/report.py#L396-L399) · [MCP](../gateway/yanzhi_gateway/server.py#L218-L234) · [CLI](../gateway/yanzhi_gateway/report.py#L735-L757) · [运行清单](../gateway/yanzhi_gateway/provenance.py#L195-L204)
- **`--locked`｜启动和文档已修。** 两宿主 MCP 配置、`/report` 和 skill 的 CLI 回退、README 的启动示例均使用 `--locked`，离线锁文件检查通过。隔离构建的 `hatchling` 仍只约束为 `>=1.18,<2`。 [Claude](../.mcp.json#L3-L15) · [Codex](../.codex-plugin/mcp.json#L3-L15) · [命令](../commands/report.md#L18-L22) · [skill](../skills/stock-snapshot/SKILL.md#L87-L95) · [示例](../README.md#L164-L180) · [构建配置](../gateway/pyproject.toml#L20-L22)
- **空模块判定｜已修。** 行情、公司资料、财报的空回包分别复核为 `empty`。有其他可用模块时报告为 `partial`，三个模块均不可用时为 `failed`。 [模块判定](../gateway/yanzhi_gateway/report.py#L238-L270) · [空模块提示](../gateway/yanzhi_gateway/report.py#L443-L447)
- **旧缓存不可复用｜已修。** 写入未过期和已过期的合成 `v1` 记录后，普通查询和实时源失败后的过期回退均未读取它们。记录仍留在 SQLite 中。 [缓存读取与回退](../gateway/yanzhi_gateway/server.py#L69-L99)
