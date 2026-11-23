# 财报解读第五轮确认（integration）

**未通过，0 P0 / 1 P1。** 已离线逐条复核第四轮三项 P1，网关 59 项测试通过，并用本地 MCP stdio 验证取数与运行清单。Claude Code 和 Codex 的宿主路由仅做静态核对。 [第四轮审查](skill-earnings-r4-integration.md)

## 仍未解决的 P1

### P1 · 其他运行的四期财报仍会改变本次财报的双摘要（R4 P1 残余）

在同一 MCP 进程内，对 `600519` 启动 `generate_report`，在其四期财报请求取数时暂停。另启财报解读，带新 `run_id` 完成八期财报、行情与资料三项调用，再放行 HTML 请求。财报清单从三条增为四条，包含 `periods=4` 和 `periods=8`，仍返回 `consistent=true`、`complete=true`。两份摘要都改变，HTML 工具也返回了财报解读的 `run_id` 和受污染的双摘要。另验证了显式携带 `run_id` 的四期请求在等待期间遇到 20 次重置、原清单被淘汰时，也会进入新财报清单。带有效且仍保留的 `run_id` 的速览重叠调用已能隔离。 [HTML 取数](../gateway/yanzhi_gateway/report.py#L218) · [清单淘汰与回退](../gateway/yanzhi_gateway/server.py#L29) · [调用完成后记账](../gateway/yanzhi_gateway/server.py#L199)

HTML 入口未传递自己的 `run_id`，网关对缺失或已淘汰的 `run_id` 都使用当前清单。当前清单只核对运行号与证券，财报技能只检查调用数下限，命令也未核对条目参数和返回证据。因此混入同证券调用后，正常的财报解读仍会展示归属错误的双摘要。 [清单校验](../gateway/yanzhi_gateway/server.py#L312) · [技能流程](../skills/earnings-review/SKILL.md#L65) · [命令流程](../commands/earnings.md#L15) · [README 并发限制](../README.md#L202)
