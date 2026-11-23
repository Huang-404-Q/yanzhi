# 研值 YanZhi 第六轮产品确认

## （1）还有 P0 吗

**还有 1 个 P0。** 显式选择 `sina` 时，升级后仍会命中第五轮写入的 `v2` 财报缓存。网关直接采用缓存中的 `degraded=false`，即使 `fields.identity_verified=false`。离线复现中，HTML 在 `600519` 名下展示无证券代码的模拟 EPS `99.00`，页面没有证券身份警示。实时源失败后回退到本轮写入的过期缓存，也会丢失身份警示，页面只提示缓存已过期。 [第五轮评审](round5-product.md) · [热命中与过期回退](../gateway/yanzhi_gateway/server.py#L76) · [HTML 警示](../gateway/yanzhi_gateway/report.py#L318)

## （2）四项确认

- **显式 `sina` 身份警示 · 部分成立。** 新抓取和本轮写入的缓存热命中均标记降级，HTML 明示「无法验证证券身份，仅作参考」。第五轮 `v2` 热命中及本轮 `v2` 过期回退均缺少身份警示。 [新浪回包](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [网关标注](../gateway/yanzhi_gateway/server.py#L101)
- **缓存 `v2` · 成立。** 缓存键含 `v2`，已验证 `v1` 的有效和过期条目均未被采用。第五轮和第六轮共用 `v2` 键，升级风险见上。 [缓存键](../gateway/yanzhi_gateway/server.py#L30) · [缓存读取](../gateway/yanzhi_gateway/server.py#L69)
- **凭据脱敏 · 部分成立。** 普通 Bearer 和简单 JSON 凭据会遮盖。含 `+` 或 `/` 的 Bearer 值、含转义引号的 JSON 凭据值仍可残留后缀。 [脱敏实现](../gateway/yanzhi_gateway/utils.py#L114)
- **报告完整状态 · 成立。** 三模块均有可展示内容且均未降级、未过期时，状态为 `complete`，HTML 标为完整。单模块全空值、降级或过期时为 `partial`，三模块均无可展示内容时为 `failed` 并生成诊断页。 [状态判定](../gateway/yanzhi_gateway/report.py#L238) · [HTML 完整性标记](../gateway/yanzhi_gateway/report.py#L399)

全程离线。运行一次 pytest，51 项通过。上述缓存、脱敏与报告路径另用模拟回包和临时 SQLite 核验。
