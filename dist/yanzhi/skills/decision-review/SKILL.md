---
name: decision-review
description: 复盘已记录的研究建议/评级在后续真实行情中的表现：方向是否正确、相对沪深300 alpha、最大不利波动、按动作分组的命中率。当用户问「之前的建议准不准」「复盘一下我的判断」「记录这个观点」时使用；不做组合回测、不预测未来、不构成投资建议。
---

# 建议复盘（决策质量，不是组合回测）

> 只评估已经记录的建议；不预测未来，不构成投资建议。

## 硬规则

1. **记录**：只调用 `record_decision(symbol, analysis_date, action, horizon_days, confidence, entry_price, stop_loss, target_price, note, run_id)`。`action` 只能是 `buy/add/hold/reduce/sell/watch/avoid`；`analysis_date` 是做出判断的交易日；`horizon_days` 1–250。重复记录由工具去重。
2. **评估**：只调用 `evaluate_decisions(symbol?, as_of?, window_days?, limit?)`。入场价固定为**判断日之后的第一个收盘价**；收益优先按前复权价计算；若回包 `price_basis` 为 `mixed_or_fallback`，必须说明不是前复权，不得声称 qfq。基准为沪深300。`window_days` 非 0 会覆盖每条建议自己的持有期，输出必须标明 `window_overridden=true`；同一 `(代码, 判断日, 动作, 持有期)` 只评一次，`duplicate_records_skipped` 要说明。入场日若封板/停牌会顺延，`entry_delay_bars`/`exit_delay_bars` 非 0 时必须说明；`effective_window_days` 是实际使用的窗口。`suspended_days_in_window` 非空时说明持有期被停牌压缩；`horizon_compressed_by_suspension=true` 时不得把它当作完整持有期。出场封板且 10 根内无可成交价时工具返回 `unable`，不得补价。
3. **这不是组合回测**：不计算年化、夏普、净值曲线，也不构造仓位；持有窗口可能重叠，样本可能有选择偏差。禁止把这些数字说成“策略收益”。
4. **样本不足**：`summary.sample_is_meaningful=false` 或 `direction_sample_is_meaningful=false`（<20）时，只展示计数并写「样本不足，仅供观察」，不得下结论、不得排名。
5. **不能评估**：`eval_status=insufficient_data/unable` 必须如实说明原因（后续行情不足、基准缺失、历史超出 500 日窗口），**不得当成 0% 或算作失败**。
6. **方向口径**：`buy/add` 看多、`sell/reduce/avoid` 看空、`hold/watch` 不表态；±2% 内为 neutral。方向正确率的**分母只算有方向且非 neutral 的样本**（`directional_evaluable`），neutral 单列 `directional_neutral`，不得算作错误；同时给出 `alpha_correct`（相对沪深300，按方向加权、±2% 内为中性）；`avg_directional_alpha_pct` 是方向调整后的 alpha，`avg_alpha_pct` 是原始标的减基准，禁止把后者的负值说成“看空判断错误”。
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
> 入场：判断日后第一个**可成交**收盘（封板/停牌会顺延，写 `entry_delay_bars`）；明细 `entry_price/exit_price` 是**原始价**，`*_adjusted` 是重定标后的复权价；收益/alpha 用复权价计算，价格口径取回包 `price_basis`/`price_basis_detail`（回退/混合时明确写，不得一律称前复权）；基准：沪深300。

## 汇总
| 指标 | 值 |
|---|---|
| 已记录 / 可评估 | … / …（跳过重复：…；`records_truncated=true` 时说明只评估最近 `records_limit` 条） |
| 有方向样本 / 可判定方向 | … / …（neutral：…） |
| 方向正确率 | …（样本 <20 时写“样本不足，仅供观察”） |
| 平均方向调整 alpha | …%（`avg_directional_alpha_pct`；原始 alpha 另列，不得把看空正确的负值说成错误） |
| 原始平均 alpha | …%（`avg_alpha_pct`，仅作标的-基准参考） |
| 持有窗口 | 每条 `horizon_days`；`window_days` 覆盖时写 `window_overridden=true` 与 `effective_window_days` |
| 样本是否充分 | 是/否（门槛 20） |

## 按动作
| 动作 | 数量 | 方向正确率 | 方向调整 alpha | 原始 alpha |
|---|---|---|---|---|
| buy | … | … | …% | …% |

## 明细（最多 20 条）
| 判断日 | 动作 | 入场日/原始价 | 出场日/原始价 | 标的收益（复权） | 沪深300 | alpha（方向调整） | 方向 |
|---|---|---|---|---|---|---|---|
| … | … | … | … | …% | …% | …% | 正确/错误/中性/无法评估 |

## 说明
- 无法评估：…（逐条原因）
- 持有窗口可能重叠，样本可能有选择偏差；不能据此推断未来。
```

末尾固定：`以上为历史建议的统计复盘，不构成投资建议。`
