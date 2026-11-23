# 财报解读集成审查 R1

本地静态审查。P0 0 项，P1 3 项。

## P1 `/earnings` 的执行步骤漏掉 `get_run_manifest`

命令要求重置 manifest、并行查数、输出两个摘要，却没有在查数完成后读取 manifest。网关的重置接口只返回 `ok` 和新 `run_id`，三个数据接口各自返回数据和溯源信息。按命令列出的步骤执行，无法取得本轮的 `data_digest` 和 `evidence_digest`，两个摘要依赖宿主加载 skill 并补执行其中的步骤。建议让命令在从 `$ARGUMENTS` 提取证券代码后直接委托 skill 执行完整流程，由 skill 在三项查询结束后调用 `get_run_manifest`，再输出 `run_id` 和两个摘要。证据见 [命令执行步骤](../commands/earnings.md#L6-L15)、[skill 执行流程](../skills/earnings-review/SKILL.md#L21-L29)、[网关 manifest 接口](../gateway/yanzhi_gateway/server.py#L259-L269)和[数据接口返回位置](../gateway/yanzhi_gateway/server.py#L152-L154)。

## P1 两项 skill 对财报提问的自动触发条件重叠

`earnings-review` 的 description 将「财报怎么样」列为触发示例，`stock-snapshot` 则将「最近财报如何」列为触发示例。用户问「600519 最近财报怎么样」时，两条描述都匹配，命中速览时会按四期模板列指标，缺少财报解读所需的同报告期同比和单季推导。建议将近期财报、收入利润变化、同比和单季等分析意图交给 `earnings-review`，将行情、公司信息、综合基本面和一页纸速览交给 `stock-snapshot`，并同步修改两条 description。证据见 [earnings-review 触发描述](../skills/earnings-review/SKILL.md#L3)、[stock-snapshot 触发描述](../skills/stock-snapshot/SKILL.md#L3)和[速览查询及输出流程](../skills/stock-snapshot/SKILL.md#L29-L35)。

## P1 README 将已提供入口的财报解读标为尚未实现

README 的「当前状态」把财报解读列为尚未实现，「使用」只列出 `/yanzhi:stock` 和 `/yanzhi:report`。用户按 README 判断功能是否可用或查找入口时，会被误导跳过这项能力。发布时应更新状态，登记 Claude Code 命令 `/yanzhi:earnings 600519` 和自然语言示例，并在架构清单补充 skill 与命令文件。Codex 继续按 README 的实验性口径说明。证据见 [README 功能状态](../README.md#L26)、[README 使用示例](../README.md#L78-L87)、[README 架构清单](../README.md#L128-L134)和[财报命令文件](../commands/earnings.md#L1-L10)。
