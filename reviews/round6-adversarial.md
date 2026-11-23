# 第六轮对抗复核

## 1. 还有 P0 吗？

**未发现 P0。** 沿用第五轮分级，本轮离线复核未发现无需特殊前提即可造成大范围静默误报或不可逆动作的路径。在项目虚拟环境执行一次 `pytest`，51 项通过。边界用例使用合成回包和临时 SQLite。

## 2. 四项判定

| 项目 | 判定与证据 |
| --- | --- |
| 显式 `sina` 身份警示 | **部分成立。** 新取财报及其后续命中均返回 `identity_verified=False`、`degraded=True`，HTML 提示身份无法验证。第五轮格式的有效 v2 缓存仍直接命中，既无警示也无降级。新写入的财报在过期兜底时仍有 `degraded=True`，但身份警示被实时源失败原因覆盖，网关和 HTML 均不再显示该警示。 [新浪财报](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [网关缓存与警示](../gateway/yanzhi_gateway/server.py#L76) · [报告警示](../gateway/yanzhi_gateway/report.py#L319) |
| 缓存 v2 | **v1 隔离成立。** 实测有效 v1 行不能直接命中，过期 v1 行遇源失败也不能兜底。第五轮写入的同版本 v2 不会失效。同一 v2 键仍按写入时间覆盖，实测 14:00／100 先写、13:50／90 后写，下一次命中返回 90。 [缓存版本](../gateway/yanzhi_gateway/server.py#L28) · [读取与兜底](../gateway/yanzhi_gateway/server.py#L69) · [SQLite 写入](../gateway/yanzhi_gateway/cache.py#L67) |
| 脱敏 | **部分成立。** 常见 Bearer 和普通 JSON 凭据通过现有用例。含 `+`、`/`、`=` 的合成 Bearer 和含转义引号的 JSON 凭据仍有后缀残留，实测同时进入网关错误和 HTML 诊断页。 [脱敏规则](../gateway/yanzhi_gateway/utils.py#L114) · [网关错误](../gateway/yanzhi_gateway/server.py#L143) · [诊断页](../gateway/yanzhi_gateway/report.py#L694) |
| 报告完整状态 | **成立。** 行情、公司信息、财报都有可展示内容，且均未降级、未用过期缓存时才为 `complete`。仍有可用模块时，模块为空、失败、降级或使用过期缓存均为 `partial`。三个模块均不可用时为 `failed`。离线样本中 HTML、MCP 和 CLI 判定一致。 [状态判定](../gateway/yanzhi_gateway/report.py#L238) · [HTML](../gateway/yanzhi_gateway/report.py#L282) · [MCP](../gateway/yanzhi_gateway/server.py#L225) · [CLI](../gateway/yanzhi_gateway/report.py#L735) |
