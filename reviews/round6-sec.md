# 研值 YanZhi 第六轮安全确认

## 1. 还有 P0 吗

**本轮复核未发现 P0。** 全程离线。pytest 运行一次，41 项通过，10 项因 Windows 拒绝访问默认 pytest 临时目录，在 `tmp_path` 准备阶段报错。另用模拟回包和临时 SQLite 完成下列核对。

## 2. 四项结论

- **显式 `sina` 身份警示｜部分成立。** 首次抓取及命中修复后写入的缓存时，MCP 和 HTML 均提示财报无法验证证券身份。修复前写入且仍有效的 v2 条目命中时缺少警示。过期回退会覆盖降级原因，MCP 和 HTML 只提示缓存过期。两个例外均保留 `fields.identity_verified=false`。 [网关](../gateway/yanzhi_gateway/server.py#L76-L136) · [报告警示](../gateway/yanzhi_gateway/report.py#L318-L324)
- **缓存 v2｜成立。** 普通命中和过期回退都使用含 `v2` 的键，模拟的有效及过期 `v1` 条目均未被读取。 [缓存键和读取](../gateway/yanzhi_gateway/server.py#L28-L99)
- **脱敏｜部分成立。** 普通 Bearer 和 JSON `token` 可脱敏。含 `+` 或 `/` 的 Bearer 值仍可残留后缀，JSON `access_token` 仍可原样保留，非法证券代码仍原样回传并写入运行清单。 [脱敏函数](../gateway/yanzhi_gateway/utils.py#L114-L136) · [错误回传](../gateway/yanzhi_gateway/server.py#L143-L150)
- **报告完整状态｜成立。** HTML、MCP、CLI 共用判定。三个模块均可用且无降级或过期缓存时为 `complete`。有可用模块且存在空、失败、降级或过期模块时为 `partial`，正文显示「本次运行是否完整：否」。三个模块均不可用时为 `failed`。运行清单的 `complete` 表示工具调用全部成功。 [状态判定](../gateway/yanzhi_gateway/report.py#L238-L270) · [HTML](../gateway/yanzhi_gateway/report.py#L396-L399) · [MCP](../gateway/yanzhi_gateway/server.py#L223-L241) · [CLI](../gateway/yanzhi_gateway/report.py#L735-L757) · [运行清单](../gateway/yanzhi_gateway/provenance.py#L195-L204)
