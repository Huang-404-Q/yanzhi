# 研值 YanZhi 第五轮打包复核

## 1. 还有 P0 吗

**打包范围内未发现 P0。** 离线运行一次 `pytest`，50 项通过。离线锁文件检查通过，宿主安装与 MCP 握手仍待实测。 [第四轮打包复核](round4-packaging.md)

## 2. 第四轮问题是否已修

- **缓存 schema v2｜已修。** 网关在适配器指纹中使用 `v2`，读取和写入采用同一版本化缓存键。 [缓存版本](../gateway/yanzhi_gateway/server.py#L30) · [缓存键](../gateway/yanzhi_gateway/server.py#L56)
- **Sina 未验证身份的财报不计双源证据｜已修。** 多源跳过这种回包的比对，可验证源均无结果时才带身份告警降级返回。显式选择 `sina` 时仍可返回并缓存该财报，身份标记在 `provenance.fields`，未设置 `degraded`。 [身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L234) · [多源财报](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [单源配置](../gateway/yanzhi_gateway/registry.py#L22) · [缓存写入](../gateway/yanzhi_gateway/server.py#L100)
- **Bearer 和 JSON 凭据脱敏｜部分已修。** 第四轮的常见格式用例通过。合成用例中，含 `+` 的 Bearer 凭据和含转义引号的 JSON 字符串仍会留下凭据后缀。 [脱敏代码](../gateway/yanzhi_gateway/utils.py#L114) · [回归用例](../gateway/tests/test_round1_fixes.py#L141)
- **报告 `complete` 状态｜已修。** HTML、CLI、MCP 使用同一报告状态。离线验证空财报和降级财报均为 `partial`，HTML 均显示「本次运行是否完整：否」。 [状态判定](../gateway/yanzhi_gateway/report.py#L256) · [HTML](../gateway/yanzhi_gateway/report.py#L399) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L218)
- **`--locked`｜已修。** 双宿主 MCP 配置、README 启动示例、报告命令和 skill 回退均已带 `--locked`。构建后端 `hatchling` 设有版本区间，具体版本仍可在区间内变化。 [Codex](../.codex-plugin/mcp.json#L7) · [Claude](../.mcp.json#L7) · [README](../README.md#L86) · [命令](../commands/report.md#L21) · [Skill](../skills/stock-snapshot/SKILL.md#L94) · [构建配置](../gateway/pyproject.toml#L20)
- **空模块判定｜已修。** 行情缺价格、公司资料缺名称和行业、财报无非空指标均判为 `empty`。有其他可用模块时报告为 `partial`，所有模块均不可用时为 `failed`。 [模块与报告判定](../gateway/yanzhi_gateway/report.py#L238)
- **旧缓存不可复用｜已修。** 同一 SQLite 文件中，未过期 `v1` 条目读不到，上游失败时也不会回退到过期 `v1` 条目。两条路径均已用合成旧条目验证。 [网关读缓存](../gateway/yanzhi_gateway/server.py#L70) · [SQLite 精确键查询](../gateway/yanzhi_gateway/cache.py#L40)
