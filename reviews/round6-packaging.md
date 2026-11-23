# 研值 YanZhi 第六轮打包复核

## 1. 还有 P0 吗

**打包范围内未发现 P0。** 离线运行一次 `pytest`，51 项通过。本轮验证了报告工具的本地调用，宿主安装和 MCP 握手仍未实测。 [第五轮打包复核](round5-packaging.md)

## 2. 四项是否成立

- **显式 `sina` 身份警示：部分成立。** 用合成新浪财报验证，新取回包及本轮写入的缓存命中均标记 `degraded=true`，并提示「数据源回包无法验证证券身份，仅作参考」。过期回退保留 `identity_verified=false`，但身份警示被过期提示覆盖。模拟第五轮写入的未过期 `v2` 条目仍会命中，且只在 `fields` 保留身份标记。 [新浪身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L234) · [缓存命中与回退](../gateway/yanzhi_gateway/server.py#L75) · [警示写入](../gateway/yanzhi_gateway/server.py#L101)
- **缓存 `v2`：成立。** 读取、写入和过期回退使用同一个 `v2` 键。用同一 SQLite 文件中的合成条目验证，有效 `v1` 不会命中，源失败时也不会回退到过期 `v1`。 [缓存版本](../gateway/yanzhi_gateway/server.py#L30) · [网关缓存键](../gateway/yanzhi_gateway/server.py#L56) · [SQLite 精确键查询](../gateway/yanzhi_gateway/cache.py#L40)
- **凭据脱敏：部分成立。** 常见 Bearer 和 JSON 凭据格式通过。用合成凭据复测，含 `+` 的 Bearer 凭据和含转义引号的 JSON 凭据仍会留下后缀。 [脱敏实现](../gateway/yanzhi_gateway/utils.py#L114) · [现有测试](../gateway/tests/test_round1_fixes.py#L141)
- **报告完整状态：成立。** 离线验证 HTML、CLI 和 MCP 报告工具的结果一致。三模块可用且未降级为 `complete`，空财报或降级财报为 `partial`，三模块均不可用为 `failed`。 [状态判定](../gateway/yanzhi_gateway/report.py#L256) · [HTML](../gateway/yanzhi_gateway/report.py#L399) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L218)
