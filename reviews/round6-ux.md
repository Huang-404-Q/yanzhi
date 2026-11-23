# 第六轮最终确认（UX）

**(1) 还有 1 项 P0。** 显式选择 `sina` 时，警示补丁前写入的 `v2` 热缓存仍可用，补丁后写入的 `v2` 缓存在过期回退时会覆盖身份警示。离线用无证券代码的模拟回包复现，两条路径都在 `600519.SH` 的 HTML 报告中显示 EPS 99.00，均未提示证券身份未验证。 [新浪回包](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [缓存读取与回退](../gateway/yanzhi_gateway/server.py#L76) · [报告警示](../gateway/yanzhi_gateway/report.py#L318)

**(2) 四项确认**

- **显式 `sina` 身份警示部分成立。** 新抓取及其热命中会显示「无法验证证券身份，仅作参考」，旧 `v2` 热命中及新 `v2` 过期回退仍缺警示。 [网关](../gateway/yanzhi_gateway/server.py#L76)
- **缓存 `v2` 成立。** 缓存键包含 `v2`，离线复核确认 `v1` 条目在热读与过期回退中均不会复用。同为 `v2` 的旧条目仍可命中。 [缓存键](../gateway/yanzhi_gateway/server.py#L30)
- **脱敏部分成立。** 常见 Bearer 和 JSON 凭据格式可脱敏。离线确认含 `+` 或 `/` 的 Bearer 值，以及含转义引号的 JSON 凭据，仍会留下片段。 [脱敏逻辑](../gateway/yanzhi_gateway/utils.py#L114)
- **报告完整状态部分成立。** HTML、CLI、MCP 共用状态判定，有其余可用模块时，空指标、降级或过期模块会使报告为 `partial`。财报缺少展示期或只有展示期外有值时，仍可误判 `complete`，正文显示「是否完整：是」。 [状态判定](../gateway/yanzhi_gateway/report.py#L238) · [财报渲染](../gateway/yanzhi_gateway/report.py#L529) · [CLI](../gateway/yanzhi_gateway/report.py#L735) · [MCP](../gateway/yanzhi_gateway/server.py#L225)

离线 pytest 使用项目 `.venv` 跑完，51 项通过。首次使用系统 Python 时，MCP 版本不符，收集阶段中止。
