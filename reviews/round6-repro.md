# 第六轮可复现复核

## 1. 还有 P0 吗？

**本轮离线复核未发现 P0。** 重放第五轮摘要用例，主源价格固定为 100，次源从 100 改为 75，校验由 `ok` 变为 `conflict`，`data_digest` 相同，`evidence_digest` 变化。禁用网络连接及 DNS 后运行一次 pytest，**51 passed in 2.00s**。其余结果以合成回包、临时 SQLite 和生成的 HTML 验证。 [第五轮复核](round5-repro.md) · [证据摘要](../gateway/yanzhi_gateway/provenance.py#L71)

## 2. 四项确认

| 项目 | 离线实测结论 |
| --- | --- |
| 显式 `sina` 身份警示 | **部分成立。** 显式选择 `sina` 时，有指标的财报在首次请求和热缓存命中时均返回 `identity_verified=false`，工具和 HTML 显示无法验证身份。财报源失败并回退到过期缓存时，工具仍保留该布尔标记，但提示原因和 HTML 都只显示过期警示。财报无指标时，HTML 也省略身份警示。 [网关](../gateway/yanzhi_gateway/server.py#L84) · [报告](../gateway/yanzhi_gateway/report.py#L299) |
| 缓存 v2 | **成立。** 新数据按 `v2` 键写入，重复请求命中。仅存在 `v1` 记录时，上游失败后，无论旧记录仍有效还是处于过期回退窗口，均返回 `SOURCE_ERROR`。上游恢复后读取新值，状态为 `miss`。 [缓存键及读取](../gateway/yanzhi_gateway/server.py#L30) |
| 脱敏 | **部分成立。** 常规 Bearer 与 JSON `token` 值已遮蔽。含 `+`、`/`、`=` 的合成 Bearer 值，以及含转义引号的合成 JSON 值，仍有片段进入工具返回的降级原因、HTML 和 SQLite。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) · [降级原因](../gateway/yanzhi_gateway/adapters/multi.py#L44) |
| 报告完整状态 | **部分成立。** 正常数据为 `complete`，单模块空、降级或过期缓存均为 `partial`，全空为 `failed`，MCP 与 CLI 一致，CLI 对应退出码为 0、1、2，HTML 对应显示完整、不完整或诊断页。第五轮的边界仍在，仅有总股本的公司资料被判空，财报数值只存在于展示期之外时仍被判为 `complete`，HTML 的财报数值格实际为空。 [模块与报告状态](../gateway/yanzhi_gateway/report.py#L238) · [财报渲染](../gateway/yanzhi_gateway/report.py#L529) |
