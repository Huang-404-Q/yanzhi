# 研值 YanZhi 工程复核 · 第五轮

## 1. 还有 P0 吗

**有，1 项。显式直连新浪仍会无警示地把未验证身份的财报归到请求证券名下。** 离线请求 `600519.SH`，给新浪适配器一份无证券标识、EPS 为 99 的回包。MCP 首次读取和 `v2` 缓存热命中均返回该值，归属为 `600519`。身份标记仅在 `provenance.fields.identity_verified=false`，响应仍为 `degraded=false`，且无交叉校验说明。生成的 HTML 展示 EPS 99.00，却没有证券身份提示。默认多源路径已排除该源的双源证据，只有所有身份可验证的财报源都失败时才带警示回退。第四轮工程 P0 的 `v1` 缓存复用路径已封闭。 [第四轮工程复核](round4-eng.md#1-是否还有-p0) · [第四轮数据复核](round4-data.md#1-p0) · [直连路由](../gateway/yanzhi_gateway/registry.py#L22) · [新浪财报返回](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [网关缓存与溯源](../gateway/yanzhi_gateway/server.py#L94) · [报告警示](../gateway/yanzhi_gateway/report.py#L318)

## 2. 七项修复是否成立

| 项目 | 结论与证据 |
| --- | --- |
| 缓存 schema v2 | **已修。** 缓存键统一包含 `@v2`，财报键仍区分请求期数。 [版本与键生成](../gateway/yanzhi_gateway/server.py#L28) · [财报键变体](../gateway/yanzhi_gateway/server.py#L184) |
| 新浪财报身份未验证不计证据 | **双源证据已修，直连身份提示未修。** 新浪标记 `identity_verified=false`。多源正常与回退场景均实测为 `unavailable`、无已核对项。直连仍发布未验证数字，见上。 [身份标记](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [多源选择与比较](../gateway/yanzhi_gateway/adapters/multi.py#L121) |
| Bearer / JSON 脱敏 | **部分已修。** 第四轮常见 Bearer 和 JSON 字符串凭据已遮盖。离线合成值确认，含 `+` 或 `/` 的 Bearer 和含转义引号的 JSON 字符串仍会漏出凭据后缀。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) · [现有回归测试](../gateway/tests/test_round1_fixes.py#L141) |
| 报告 `complete` 状态 | **已修。** HTML 完整性文字、MCP 报告状态与 CLI 共用 `report_state`。正常样本为 `complete`，空财报、降级和过期缓存样本为 `partial`，HTML 显示「本次运行是否完整：否」。 [报告状态](../gateway/yanzhi_gateway/report.py#L256) · [HTML 文字](../gateway/yanzhi_gateway/report.py#L399) · [MCP](../gateway/yanzhi_gateway/server.py#L213) · [CLI](../gateway/yanzhi_gateway/report.py#L735) |
| `--locked` | **已修。** 两端 MCP、Skill、`/report` 和 README 的启动示例均带该参数。锁文件离线检查通过。 [Claude](../.mcp.json#L4) · [Codex](../.codex-plugin/mcp.json#L4) · [Skill](../skills/stock-snapshot/SKILL.md#L94) · [命令](../commands/report.md#L21) · [README](../README.md#L64) |
| 空模块判定 | **部分已修。** 财报指标全为 `None` 会判空。只有上市日期和总股本的公司资料也被误判为空并隐藏。反过来，有指标值但无报告期的合成财报被判为 `ok`，渲染器却显示无可展示指标。 [模块判定](../gateway/yanzhi_gateway/report.py#L238) · [公司资料渲染](../gateway/yanzhi_gateway/report.py#L512) · [财报渲染](../gateway/yanzhi_gateway/report.py#L529) |
| 旧缓存不可复用 | **已修。** 在 SQLite 植入第四轮形式的 `v1` 财报（EPS 123）。未过期时当前网关走 `miss` 并从东财回包取已验身份的 EPS 1。仅保留已过期的 `v1` 缓存且令上游失败时，返回 `SOURCE_ERROR`。 [热读与过期回退](../gateway/yanzhi_gateway/server.py#L64) · [东财身份过滤](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L145) |

断网运行现有 pytest 一次，**50 项通过**。其余结论用离线替身回包、临时 SQLite 和生成的 HTML 核查。宿主实际启动未测。
