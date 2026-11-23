---
description: 生成一只 A 股的 HTML 研究简报（带溯源、交叉校验与双摘要）
argument-hint: <6 位 A 股代码，如 600519>
---

用户输入：`$ARGUMENTS`

**先校验参数**：取第一个证券代码 token，**保留用户显式写的交易所后缀**（`600519` / `600519.SH` / `SZ000001`），不要自行改写市场。若不符合，停止并让用户重新提供。

优先调用 MCP 工具：

```text
generate_report(symbol="<代码>")
```

它会返回 `status`、`path`、`data_digest`、`evidence_digest`，Claude Code 与 Codex 通用，不需要拼 shell 路径。

只有 MCP 工具不可用时，才退回 CLI（把 `<插件根绝对路径>` 换成实际路径）：

```bash
uv run --locked --project "<插件根绝对路径>/gateway" --extra akshare yanzhi-report --symbol "<代码>"
```

执行后：

1. 先看 `status`：`complete`（三项齐全）、`partial`（部分模块失败）或 `failed`（诊断页）。
2. 把报告绝对路径、`data_digest`、`evidence_digest` 告诉用户。
3. 若出现「演示数据」「降级提示」「存在分歧」，用一句话说明影响范围，**不要删改报告内容**。
4. 不要手工改写 HTML；报告必须由网关数据直接生成。

`failed` 时把文件当作诊断页而不是研报交付。不要用记忆中的数据补报告。
