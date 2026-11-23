# 研值 YanZhi 第四轮安全确认

**P0：未发现。** 离线复核第三轮记录和当前代码，本地 47 项测试通过。Claude Code 和 Codex 宿主端到端启动及 CLI 回退由宿主生成命令的行为未实测。

- **HTML 转义成立。** 报告中的来源文本、错误、降级说明及校验理由均经转义，日期属性也已转义。回归和离线合成检查通过。 [渲染器](../gateway/yanzhi_gateway/report.py#L119-L215) · [错误与降级渲染](../gateway/yanzhi_gateway/report.py#L318-L386)
- **错误脱敏不成立。** Bearer 和 JSON token 格式仍会保留凭据原值。离线用合成值确认换源错误进入 MCP 返回、HTML 和 SQLite，非法证券代码也会原样回显并进入运行清单。 [脱敏](../gateway/yanzhi_gateway/utils.py#L114-L128) · [换源](../gateway/yanzhi_gateway/adapters/multi.py#L38-L95) · [网关](../gateway/yanzhi_gateway/server.py#L101-L144)
- **命令引号部分成立。** `/report` 与 skill 的 CLI 回退模板都给路径和代码加了双引号，默认调用使用类型化 MCP 参数。回退仍依赖宿主拼接 shell 字符串，双引号不足以保证任意路径安全传参。 [命令](../commands/report.md#L6-L22) · [skill](../skills/stock-snapshot/SKILL.md#L87-L95)
- **token 不落盘仅在正常路径成立。** Tushare SDK 初始化以内存参数传入 token，常规缓存键只存截断哈希。若上游错误含 token，合成复核确认原值能写入 SQLite 并出现在 HTML。SDK 的首跳仍以 HTTP 发送 token。 [适配器](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24-L43) · [缓存键和写入](../gateway/yanzhi_gateway/server.py#L33-L113) · [传输说明](../README.md#L187)
- **直连禁跳转成立。** 腾讯、新浪直连行情在离线模拟中均拒绝 301、302、303、307、308，只发起一次请求。AKShare 与 Tushare 的 SDK 请求仍可跟随跳转。 [腾讯](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L23-L54) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L26-L78) · [第三轮 SDK 证据](round3-sec.md#r3-p1-03-sdk-请求仍能越出配置的数据源边界)
- **锁定启动部分成立。** 两个宿主的 MCP 配置及 skill 回退均用 `--locked`，`uv lock --offline --check` 通过。`/report` 回退及 README 的若干 CLI 示例仍缺 `--locked`，隔离构建的 `hatchling` 仍未锁定。 [Claude](../.mcp.json#L3-L15) · [Codex](../.codex-plugin/mcp.json#L3-L15) · [skill](../skills/stock-snapshot/SKILL.md#L91-L95) · [命令](../commands/report.md#L18-L22) · [示例](../README.md#L84-L95) · [构建配置](../gateway/pyproject.toml#L20-L22)
