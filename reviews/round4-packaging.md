# 研值 YanZhi 第四轮打包复核

**（1）未发现仍有证据支持的 P0。** 本轮离线核对，未安装插件或依赖。

- **（2）Codex `mcpServers` 绑定成立。** 清单显式指向 `./.codex-plugin/mcp.json`，目标配置声明一个 `yanzhi-data`。第三轮 `plugin/read` 已验证显式绑定的优先级。[清单](../.codex-plugin/plugin.json#L17) · [第三轮证据](round3-packaging.md#L9)
- **`${PLUGIN_ROOT}` 配置成立。** Codex 的 `${PLUGIN_ROOT}/gateway` 与 Claude 的 `${CLAUDE_PLUGIN_ROOT}/gateway` 各自作为单个 `--project` 参数。Codex 安装后的变量展开与 MCP 握手未实测。[Codex MCP](../.codex-plugin/mcp.json#L8) · [Claude MCP](../.mcp.json#L8)
- **fixture 入包配置成立。** `600519.json` 位于 Hatchling 选定的 `yanzhi_gateway` 包内，适配器按包内路径读取。本轮核对样本与第三轮通过验证的独立包副本一致，未检验实际 wheel 归档。[构建配置](../gateway/pyproject.toml#L24) · [样本](../gateway/yanzhi_gateway/fixtures/600519.json) · [加载路径](../gateway/yanzhi_gateway/adapters/fixture.py#L11)
- **`$ARGUMENTS` 成立。** Claude 两条快捷命令都读取 `$ARGUMENTS`，取首个证券代码并保留用户显式提供的市场标识。[速览命令](../commands/stock.md#L6) · [报告命令](../commands/report.md#L6)
- **README 本地安装命令的语法成立。** 两端 CLI 帮助均接受本地路径。Bash 通过带空格路径的参数检查，Claude PowerShell 写法也传入单个路径，`yanzhi@yanzhi` 与清单匹配。Codex 的 `/plugins` 安装流程未实测。[安装说明](../README.md#L28) · [marketplace](../.claude-plugin/marketplace.json#L2)
- **`uv --locked` 在两端 MCP 启动与 README 依赖同步中成立。** `uv lock --project gateway --check --offline --no-python-downloads` 通过。README 的离线演示和首次自检仍以未加 `--locked` 的 `uv run --extra akshare` 启动，环境未预热时可能尝试联网同步。[Codex MCP](../.codex-plugin/mcp.json#L6) · [Claude MCP](../.mcp.json#L6) · [锁定同步](../README.md#L64) · [离线演示](../README.md#L91) · [首次自检](../README.md#L167)
