# 财报解读集成审查 R2

P0 0 项，P1 2 项。复核范围为首轮集成问题和财报入口的清单归属。离线核对文件，并以 fixture 直接调用网关验证清单。技能路由依据 description 静态判断。

## 首轮 P1 逐条确认

| 首轮 P1 | 状态 | 复核依据 |
| --- | --- | --- |
| `/earnings` 漏调用 `get_run_manifest` | FIXED | 命令与 skill 均在三项取数之后读取清单。离线独立运行返回与重置一致的 `run_id` 和两个摘要。见[命令](../commands/earnings.md#L10-L16)及[技能流程](../skills/earnings-review/SKILL.md#L31-L40)。 |
| 财报提问的两项技能触发条件重叠 | PARTIAL | 同比、单季和变化解读已有明确路由。泛问最近财报仍可能进入速览，见下方 P1。 |
| README 将财报解读列为尚未实现 | FIXED | 已登记功能状态、`/yanzhi:earnings 600519` 和两个文件路径，Codex 继续标为实验性。见[功能状态](../README.md#L21-L27)、[使用](../README.md#L79-L87)及[文件清单](../README.md#L134-L137)。 |

## 仍有实际影响的 P1

### P1 泛问最近财报仍可能路由到公司速览

「600519 最近财报怎么样」没有显式要求同比、单季或变化分析。财报技能的触发描述侧重这些分析意图，速览仍覆盖宽泛的「怎么样」并提供最近财报。若命中速览，只走四期关键指标模板，用户得不到财报解读的同比和单季推导。两条 description 应明确把以财报为主的泛问交给 `earnings-review`。 [财报描述](../skills/earnings-review/SKILL.md#L3) · [速览描述](../skills/stock-snapshot/SKILL.md#L3) · [速览流程](../skills/stock-snapshot/SKILL.md#L27-L35)

### P1 共用网关时可能把速览的双摘要标为本次财报证据

命令和技能均直接使用 `get_run_manifest` 的返回值。离线交错调用复现了归属错误。财报取完 `periods=8` 后，速览在同一网关进程重置清单并完成 `periods=4` 查询，随后财报读到速览的 `run_id` 和两个摘要，且清单显示 `complete=true`、`tool_calls=3`。README 已记录进程级限制。展示摘要前应核对重置所得 `run_id` 和清单条目是否对应本轮三项请求。无法确认归属时将摘要标为「未获取」。 [财报命令](../commands/earnings.md#L12-L16) · [技能流程](../skills/earnings-review/SKILL.md#L31-L40) · [清单接口](../gateway/yanzhi_gateway/server.py#L259-L269) · [README 限制](../README.md#L202)
