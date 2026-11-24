---
name: decision-review
description: 复盘已记录的研究建议/评级在后续真实行情中的表现：方向是否正确、相对沪深300 alpha、最大不利波动、按动作分组的命中率。当用户问「之前的建议准不准」「复盘一下我的判断」「记录这个观点」时使用；不做组合回测、不预测未来、不构成投资建议。
---

# 建议复盘（决策质量，不是组合回测）

> 只评估已经记录的建议；不预测未来，不构成投资建议。

## 硬规则

1. **记录**：只调用 `record_decision(symbol, analysis_date, action, horizon_days, confidence, entry_price, stop_loss, target_price, note, run_id)`。`action` 只能是 `buy/add/hold/reduce/sell/watch/avoid`；`analysis_date` 是做出判断的交易日；`horizon_days` 1–250。重复记录由工具去重。
2. **评估**：只调用 `evaluate_decisions(symbol?, as_of?, window_days?, limit?)`。入场价固定为**判断日之后的第一个收盘价**；收益按前复权价计算；基准为沪深300。
3. **这不是组合回测**：不计算年化、夏普、净值曲线，也不构造仓位；持有窗口可能重叠，样本可能有选择偏差。禁止把这些数字说成“策略收益”。
4. **样本不足**：`summary.sample_is_meaningful=false` 或 `direction_sample_is_meaningful=false`（<20）时，只展示计数并写「样本不足，仅供观察」，不得下结论、不得排名。
5. **不能评估**：`eval_status=insufficient_data/unable` 必须如实说明原因（后续行情不足、基准缺失、历史超出 500 日窗口），**不得当成 0% 或算作失败**。
6. **方向口径**：`buy/add` 看多、`sell/reduce/avoid` 看空、`hold/watch` 不表态；±2% 内为 neutral。方向正确率只统计有方向的建议；同时给出 `alpha_correct`（相对沪深300）。
7. **禁止**：用复盘结果推荐未来操作、挑选表现好的样本展示、删除不利样本、给目标价。

## 流程

用户说「记录这个判断」：
1. 确认 `symbol / analysis_date / action / horizon_days / confidence`；
2. `record_decision(...)`，把返回的 `decision.id` 告诉用户；
3. 不自动生成投资建议。

用户说「复盘之前的建议」：
1. `evaluate_decisions(symbol?, as_of?, window_days?)`；
2. 按模板输出汇总和最多 20 条明细；
3. 样本不足时只做描述。

## 输出模板

```markdown
# 建议复盘（截至 <as_of>）

> 决策质量统计，不是组合回测；不计算年化/夏普，不构成投资建议。
> 入场：判断日后第一个收盘；价格口径：前复权；基准：沪深300。

## 汇总
| 指标 | 值 |
|---|---|
| 已记录 / 可评估 | … / … |
| 有方向样本 | … |
| 方向正确率 | …（样本 <20 时写“样本不足，仅供观察”） |
| 平均 alpha | …% |
| 样本是否充分 | 是/否（门槛 20） |

## 按动作
| 动作 | 数量 | 方向正确率 | 平均 alpha |
|---|---|---|---|
| buy | … | … | …% |

## 明细（最多 20 条）
| 判断日 | 动作 | 入场日/价 | 出场日/价 | 标的收益 | 沪深300 | alpha | 方向 |
|---|---|---|---|---|---|---|---|
| … | … | … | … | …% | …% | …% | 正确/错误/中性/无法评估 |

## 说明
- 无法评估：…（逐条原因）
- 持有窗口可能重叠，样本可能有选择偏差；不能据此推断未来。
```

末尾固定：`以上为历史建议的统计复盘，不构成投资建议。`
