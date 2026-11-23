# 第五轮可复现复核

## 1. 还有 P0 吗

**本轮离线复核未发现 P0。** 重放第四轮的反例，次源价格从 100 改为 75 时，核对结果由 `ok` 变为 `conflict`，`data_digest` 相同，`evidence_digest` 不同。第四轮的旧缓存和新浪财报双源误计也未复现。仓库测试离线执行一次，50 项通过。随后用合成回包和临时 SQLite 复核当前实现。 [第四轮复核](round4-repro.md) · [证据摘要](../gateway/yanzhi_gateway/provenance.py#L71)

## 2. 第四轮问题是否已修

| 项目 | 结论与依据 |
| --- | --- |
| 缓存 schema v2 | **已修。** `SCHEMA_VERSION` 为 `v2`，版本进入缓存键。受控财报请求以 `v2` 写入，下一次命中。 [缓存键](../gateway/yanzhi_gateway/server.py#L30) |
| 新浪财报身份未验证不计证据 | **已修。** 合成同值财报的核对结果为 `unavailable`，核对项为空。所有可验证来源失败时，新浪仍可作为降级结果使用，热缓存保留身份未验证标记。显式选用新浪时，网关与生成的报告也标注身份无法验证。 [多源比较](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [网关身份标记](../gateway/yanzhi_gateway/server.py#L101) |
| Bearer / JSON 脱敏 | **部分修复。** 第四轮的普通 Bearer 和 JSON token 样式已遮蔽。含 `+`、`/`、`=` 的 Bearer 和含转义引号的 JSON 值仍可留下凭据片段，合成值在工具返回、HTML 和 SQLite 中均可见。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) |
| 报告 `complete` 状态 | **第四轮反例已修。** 空模块、降级或过期缓存使有可用内容的报告进入 `partial`。HTML 的完整性标记随报告状态变化，空财报样例的 MCP 状态和 CLI 状态均为 `partial`，CLI 退出码为 `1`。 [报告状态](../gateway/yanzhi_gateway/report.py#L256) · [HTML 标记](../gateway/yanzhi_gateway/report.py#L399) |
| `--locked` | **启动与示例已修。** 两端 MCP、报告回退和 README 的 `uv run` 示例均带 `--locked`，`uv lock --check --offline` 通过。构建后端 `hatchling` 仍使用版本区间，隔离构建未锁定到具体版本。 [Claude](../.mcp.json#L7) · [Codex](../.codex-plugin/mcp.json#L7) · [报告回退](../commands/report.md#L21) · [README](../README.md#L171) · [构建配置](../gateway/pyproject.toml#L20) |
| 空模块判定 | **部分修复。** 三类空载荷和全空指标财报都判为 `empty`，全空报告为 `failed`。仅有总股本的公司资料仍被判空，只有展示期之外数值的合成财报仍可被判为 `ok`。 [模块判定](../gateway/yanzhi_gateway/report.py#L238) · [财报展示](../gateway/yanzhi_gateway/report.py#L529) |
| 旧缓存不可复用 | **已修。** 将含错误 EPS 99 的 `v1` 记录分别置于有效期内和过期回退窗口内。新版在上游失败时均返回 `SOURCE_ERROR`，上游恢复后以 `miss` 读取 EPS 1。 [热读与过期回退](../gateway/yanzhi_gateway/server.py#L70) |
