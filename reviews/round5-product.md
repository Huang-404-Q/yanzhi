# 研值 YanZhi 第五轮产品确认

## （1）还有 P0 吗

**还有 1 个 P0。** README 支持的新浪直连模式会把身份无法核验的财报归到请求证券名下。离线模拟无证券代码的新浪回包，合成 EPS 99 被归到 `600519` 并写入 `v2` 缓存，后续 HTML 直接展示该值，页面没有提示证券身份未经验证。默认多源模式会显著标注这类兜底。 [README](../README.md#L147) · [直连选择](../gateway/yanzhi_gateway/registry.py#L22) · [网关写缓存](../gateway/yanzhi_gateway/server.py#L101) · [报告提示](../gateway/yanzhi_gateway/report.py#L319)

## （2）第四轮问题是否已修

- **缓存 schema v2、旧缓存不可复用 · 已修。** 版本进入缓存键，热命中和过期回退共用新键。离线写入两种 `v1` 记录，均未被采用。 [缓存键](../gateway/yanzhi_gateway/server.py#L30) · [读取与回退](../gateway/yanzhi_gateway/server.py#L69)
- **新浪未验证财报不计双源证据 · 已修。** 多源跳过未验证来源，只有可验证源均未返回时才显著标注后兜底。直连路径仍有上面的 P0。 [新浪适配器](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L228) · [多源财报](../gateway/yanzhi_gateway/adapters/multi.py#L121)
- **Bearer/JSON 脱敏 · 部分修复。** 普通 Bearer 和简单 JSON 字符串已遮盖。离线合成测试确认，带合法 `+` 或 `/` 字符的 Bearer 值，以及含转义引号的 JSON 凭据值，仍会残留部分原文。 [脱敏](../gateway/yanzhi_gateway/utils.py#L114)
- **报告 `complete` 和空模块判定 · 已修。** 三模块均有可展示内容且未降级、未过期才算完整。单个财报模块全空值返回 `partial`，三模块均无可展示内容返回 `failed`。已离线核验状态和 HTML 完整性标记。 [状态](../gateway/yanzhi_gateway/report.py#L238) · [HTML 标记](../gateway/yanzhi_gateway/report.py#L399)
- **`--locked` · 启动与示例已修。** 两端 MCP、README 和 CLI 回退均带 `--locked`，离线锁文件检查通过。隔离构建用的 `hatchling` 仍为版本区间。 [.mcp.json](../.mcp.json#L7) · [Codex MCP](../.codex-plugin/mcp.json#L7) · [README](../README.md#L167) · [命令](../commands/report.md#L21) · [构建配置](../gateway/pyproject.toml#L20)
- **第四轮产品口径 · 部分修复。** 财报单位与累计／期末口径已对齐，冲突规则已要求写明两源及时点，样例解释了行情首屏与表格的核对数量差异。热缓存的价格徽标仍省略原核对时点，Skill 回执仍将 `partial` 按模块失败说明。README 已收紧 Codex 安装承诺，Skill 仍称两端通用。 [第四轮产品评审](round4-product.md) · [Skill](../skills/stock-snapshot/SKILL.md#L19) · [行情样例](../reports/600519-live.html#L95) · [价格徽标](../gateway/yanzhi_gateway/report.py#L421) · [Skill 回执](../skills/stock-snapshot/SKILL.md#L89)

本轮全程离线。一次 pytest 得到 41 项通过，9 项因系统临时目录权限在准备阶段出错。重点路径另用模拟回包和工作区内的临时 SQLite 验证。宿主与实时数据源未实测。
