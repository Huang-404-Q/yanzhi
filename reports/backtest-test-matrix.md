# 回测能力与测试矩阵

测试文件：`gateway/tests/test_backtest.py`、`test_round1_fixes.py`、`test_sources.py`。当前 **230 项测试通过**；下表把每项能力对到回归测试和真实场景。

| 能力 | 关键行为 | 回归测试 | 真实场景 |
|---|---|---|---|
| 买入持有 | 首个可执行价建仓、期末估值不强制卖出 | `test_buy_hold_metrics`、`test_entry_fee_*` | A/B/C/D |
| 严格均线交叉 | 先严格 fast<slow，再 fast>slow 买入；相等保持；严格下穿卖出 | `test_ma_cross_*`、`test_decimal_equal_*`、`test_two_ulp_cross_*` | E/F/G/H/I |
| 次日收盘成交 | 信号收盘、下一根日线收盘成交；成交日只计成交后涨跌 | `test_ma_cross_execution_day_earns_nothing`、`test_sell_day_move_*` | A/B/D/E/G/H/I |
| 次日开盘成交 | 下一根日线开盘成交，开盘→收盘归新仓位 | `test_next_open_execution_uses_the_open_price`、`test_ma_cross_next_open_uses_next_open` | C/F |
| 日级 VWAP 成交 | 成交额/成交量得到 VWAP，按 VWAP 成交 | `test_next_vwap_execution_uses_daily_vwap` | 真实 VWAP 场景 |
| 手续费 | 按成交名义金额双边收取；部分仓位按权重 | `test_fee_is_charged_on_traded_notional`、`test_partial_fee_*` | A–I |
| 滑点/冲击 | 买卖价反向调整，计入账户与交易明细 | `test_slippage_worsens_the_entry_price`、`test_impact_cost_is_charged_like_slippage` | D/F |
| 成交量参与率 | 超单日成交量比例部分成交、剩余顺延；`initial_capital` 折算 | `test_participation_cap_partially_fills_then_carries` | 真实参与率场景（8 次部分成交） |
| 仓位漂移 | `rebalance=none` 买入后权重随价格漂移 | `test_position_drift_is_not_daily_rebalanced` | 真实漂移场景 |
| 部分仓位 | 目标仓位按日再平衡，其余现金 0 收益 | `test_partial_position_*` | D/F |
| 前复权/后复权 | 复权价用于回测，原始价用于双源身份核对 | `test_adjusted_history_*` | A/C/D/E/F/G/H/I |
| 复权源失败 | 退回未复权并降级标注 | `test_adjust_falls_back_to_raw_with_a_warning` | 限流时自动触发 |
| 涨跌停买入 | 封板日不成交、信号顺延 | `test_locked_limit_up_defers_the_buy` | 规则/单元 |
| 涨跌停卖出 | 封板日不卖出、后续顺延 | `test_locked_limit_down_defers_the_sell` | 规则/单元 |
| 板块/ST 幅度 | 主板 10%、创业板/科创 20%、北交所 30%、ST 主板 10% | `test_board_price_limits`、`test_st_price_limits_are_detected` | H |
| 封板策略 | `all_day` 只拦全天封板；`strict` 开盘触板也拒单 | `test_strict_limit_policy_blocks_an_opened_limit_day` | 规则/单元 |
| 关闭/覆盖涨跌停 | `price_limit_pct=0` 关闭，数值覆盖 | `test_price_limit_override_and_disable`、`test_limit_check_can_be_disabled` | — |
| 交易日历 | 两源共缺的交易日可被发现 | `test_calendar_flags_a_day_both_sources_miss` | 所有真实场景 |
| 停牌占位 | 零量零额占位行不算数据缺口 | `test_calendar_gap_with_suspension_placeholder_*`、`test_suspension_placeholder_*` | 规则/单元 |
| 日历不可用 | 在线失败时用内置日历；仍不可用才降级 | `test_calendar_bundled_fallback_works_offline`、`test_calendar_unavailable_degrades_*` | — |
| 未确认缺口 | 默认拒绝；`allow_calendar_gaps=true` 才继续并说明顺延 | `test_backtest_refuses_unverified_calendar_gaps`、`test_backtest_can_proceed_*` | — |
| 缺收盘/主源缺日 | 直接报错，不压缩成一日 | `test_missing_close_is_rejected_*`、`test_primary_missing_*` | — |
| 盘中/未来行 | 15:30 前剔除当日未完成行；未来日期剔除 | `test_intraday_*`、`test_future_and_intraday_*` | 所有真实场景 |
| 缓存 | 历史按实际适配器/复权口径分键；旧观测不覆盖新观测；结算窗口不用缓存 | `test_history_cache_*`、`test_delayed_stale_*` | 重复运行 |
| 错误/边界 | 裸 000、指数、参数、窗口、非有限数、极值 | `test_invalid_*`、`test_ambiguous_*`、`test_non_finite_*`、`test_cagr_*` | J/K/L |
| MCP 与清单 | 错误 `isError`、参数严格、失败入清单/归档、淘汰 run_id 报错 | `test_registered_mcp_*`、`test_mcp_*`、`test_evicted_*` | 安装版 MCP 调用 |
| 指标 | 收益/年化/回撤/夏普/暴露/基准/未平仓/溢出披露 | `test_*metrics*`、`test_sharpe_*`、`test_overflow_*` | A–I |

## 未覆盖的真实世界情形（已披露）

- 逐笔/盘口撮合与部分成交队列：`next_vwap` 是日级近似，`max_participation_pct` 按日部分成交并顺延剩余，但仍不是逐笔队列；`strict` 在开盘触板时保守拒单。
- 新浪上游 `dropna` 导致的行缺失只能靠交易日历发现；内置日历覆盖 1990–2026，之后需在线更新。
