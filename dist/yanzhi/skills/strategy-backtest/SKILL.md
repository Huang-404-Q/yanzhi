---
name: strategy-backtest
description: 用日线历史回测 buy_hold 或均线交叉策略，输出收益、回撤、夏普、交易次数与假设。当用户问「回测一下」「这个策略过去表现如何」「均线交叉能不能赚钱（只看历史统计）」时使用；不预测未来、不构成建议。
---

# 日线策略回测（可信版）

> 历史价格统计，不构成投资建议，不预测未来收益。

## 硬规则

1. **除 `reset_run_manifest` / `get_run_manifest` / `get_history` 外，只调用 `run_backtest(...)`**；所有指标来自工具，两个运行摘要必须取自 `get_run_manifest`。参数：`symbol, strategy, fast, slow, days, fee_bps, slippage_bps, impact_bps, position_pct, execution, adjust, price_limit_pct, limit_policy, max_participation_pct, initial_capital, rebalance, allow_calendar_gaps, run_id`。`symbol` 必须是完整证券标识；`000` 开头裸码必须带交易所，指数/板块名称不得静默替换成个股。
2. **必须按回包 `params` 与 `assumptions` 转述执行假设**（不要自己套默认值）：
   - `buy_hold` 在窗口首个可执行价建仓并持有到期末；`ma_cross` 严格上穿买入、严格下穿卖出，相等保持仓位；窗口开头已在上方不追买。
   - `execution=next_close`：信号收盘、下一交易日收盘成交；`next_open`：下一交易日开盘成交；`next_vwap`：下一交易日成交额/成交量 VWAP 成交（日级近似，不是逐笔）。
   - `position_pct` + `rebalance=daily/none`：每日再平衡到目标仓位，或买入后权重随价格漂移；其余现金收益按 0。
   - 每次仓位变化按成交名义金额收 `fee_bps` 手续费 + `slippage_bps` 滑点 + `impact_bps` 冲击成本；手续费是现金支出，满仓买入时最多投入 `1/(1+费率)` 的资金，不会出现负现金。
   - `max_participation_pct` 是**单日成交股数**上限（成交额×参与率÷成交价）；窗口内送转导致的复权因子漂移会使回包股数为复权口径，严格原始股数需分段回测；超限部分按日部分成交、剩余委托顺延，见 `partial_fills`。`initial_capital` 用于把净值折算成股数。
   - `adjust=qfq/hfq` 表示使用复权价（分红/拆股已调整）；`none` 为未复权，必须显式说明；复权源失败会退回未复权并降级。
   - 涨跌停按板块与 ST 状态计算；`limit_policy=all_day` 只拦全天封板，`strict` 在开盘或执行价触板时也保守拒单；封板日不成交、信号顺延。当前简称已摘帽时无法确认历史 ST，主板 2026-07-06 前若封板日涨跌幅约 5%，按 5% 档保守处理。
   - 年化按 252 日；夏普为 n−1 段日收益，波动不可辨识时为空。
3. **必须同时给出基准** `benchmark_buy_hold_pct`，不得只报策略收益；说明**基准与交易明细 `ret_pct` 是毛收益**，`net_ret_pct` 才是扣费后；`open=true` 的是**期末未平仓估值**，`mark_price` 不是卖出成交价，且未扣卖出费。
4. `overflow_metrics` 非空时，**只对其中列出的字段**写「超出可表示范围，未给出数值」。必须说明均线预热（`slow-1` 根无法形成信号）。样本不足、参数非法、窗口过短（仅 `ma_cross` 要求 `days > slow + 1`）、`days` 超出 5–500、窗口内缺收盘价、主源缺交易日、**交易日历显示两源共缺且未确认停牌**时工具会报错；不要硬凑。`history_shortfall_days` 非 0 必须原样说明；`calendar_unverified_gaps` 非空且用了 `allow_calendar_gaps=true` 时必须说明“成交可能顺延”。
5. **身份与降级**：`history_identity_verified=false` 时首行警示并只作参考；`demo=true` 或来源 `fixture` 时首行写「演示数据 · 非真实行情」；`degraded` 首行降级；`stale` 写时点与年龄。只有第二源**核对到同日收盘价**才算身份已验证，仅有成交量相同不算。**`live_cross_check` 非空时必须单独写「本轮实时比对：conflict/…」；不得用过期缓存的 `cross_check=ok` 冒充本轮校验结果。**
6. **禁止**：预测未来收益、推荐策略、给目标价、暗示“能赚钱”。只描述历史统计与假设敏感性。
7. 交易明细最多展示前 100 笔（`trades_truncated=true` 时说明被截断）；**未平仓交易以顶层 `open_position` 为准**（即使被截断也不会丢）；`partial_fills_count` 非 0 时说明“因参与率上限部分成交”；`window_end_unfilled=true` 表示窗口末日仍有未完成委托，不会在窗口外补成交；`carried_completion=true` 表示顺延委托在后续日完成。不要把它说成完全未成交。
8. 末尾固定：`以上为历史回测统计，不构成投资建议。对外转发前请确认数据源再分发许可。`

## 执行流程

1. `reset_run_manifest` → `run_id`
2. `run_backtest(symbol, strategy=..., fast=..., slow=..., days=..., fee_bps=..., slippage_bps=..., position_pct=..., execution=..., adjust=..., run_id=...)`
3. `get_run_manifest(expected_run_id=run_id, symbol=代码)`
4. 按模板输出

## 输出模板

```markdown
# <名称>（<代码>）策略回测

> 演示数据 · 非真实行情（仅当 `data.demo=true` 时保留此行；真实数据删除此行）
> 历史回测统计，不构成投资建议。
> 策略：<strategy> ｜ 参数：fast/slow/fee/slippage/position/execution/adjust ｜ 窗口：<start> 至 <end>（N 个交易日）｜ run_id：…

## 指标
| 指标 | 策略 | 基准（买入持有） |
|---|---|---|
| 总收益 | …% | …% |
| 年化（CAGR） | …% | — |
| 最大回撤 | …% | — |
| 夏普 | … | — |
| 仓位暴露 | …% | 100% |
| 交易次数 | … | 1 |

## 交易明细（前 100 笔）
| 入场 | 出场 | 入场价 | 出场价 | 仓位 | 毛收益 | 净收益（扣费） |
|---|---|---|---|---|---|---|
| … | … | … | … | …% | …% | …% |
| … | 未平仓 | … | 期末 … | …% | …% | …%（未实现） |

未平仓头寸：入场 … ｜ 期末标记 … ｜ 未实现净收益 …%（见 `open_position`）
未成交：… 笔（`blocked_trades.reason` 区分“封板”“strict 拒单（开盘或执行价触板）”“参与率零成交”）；部分成交：… 笔（见 `partial_fills`；`filled_units` 为复权口径成交股数，`volume_pct` 为按复权股数占当日成交量，`filled_pct` 是复权权重口径；窗口内送转使复权因子漂移时，原始股数=复权股数×当日复权因子，若需要严格原始股数请分段回测；`carried_completion` 表示顺延委托当日完成）

## 执行假设
- `buy_hold` 首个可执行价建仓并持有到窗口末；`ma_cross` 严格上穿买入、严格下穿卖出（相等保持仓位）
- 成交时点：…（`next_close` / `next_open` / `next_vwap`）
- 目标仓位：…%（`daily` 每日再平衡 / `none` 买入后漂移；现金收益 0）
- 手续费 … bps + 滑点 … bps + 冲击 … bps（现金支出，满仓不会负现金）；单日参与率上限 …%（按成交股数/成交量，`initial_capital` 折算）
- 价格口径：…（`qfq`/`hfq`/未复权）；未复权时明确说明不含分红拆股
- 涨跌停：…（板块/ST 幅度；`all_day` 或 `strict`；封板日顺延）
- 年化按 252 个交易日；夏普 n−1 段日收益，无风险利率 0；波动不可辨识时为空
- 基准与交易明细毛收益未扣费；净收益见 `net_ret_pct`；未平仓交易未扣卖出费

## 数据说明
- 样本：请求 … 个交易日，实际 … 个（`history_shortfall_days` 非 0 时必须写明）
- 价格口径：…；交易日历：…（`calendar_status`）
- 停牌：…；未确认缺口：…（`calendar_unverified_gaps` 非空必须说明）
- 历史身份：…（未验证时首行警示；盘中未收盘的当日行已剔除）
- 交叉校验：…；本轮实时比对（`live_cross_check`）：…；降级/缓存：…

## 复现
- run_id：… ｜ 数据摘要：… ｜ 证据摘要：…

以上为历史回测统计，不构成投资建议。对外转发前请确认数据源再分发许可。
```
