"""Transparent daily backtest over the gateway's own history rows.

Rules are deliberately simple and stated in the output:
- signal is computed on a close, position changes execute at the NEXT close;
- a position earns only the close-to-close move it was actually held through,
  so the execution day's own move before the trade is never credited;
- fee_bps is charged on the traded notional (all-in) at each position change,
  per side, no slippage;
- prices are the source's unadjusted daily closes; dividends are ignored.
No look-ahead: a position taken at close i only earns returns after close i.
"""

from __future__ import annotations

from typing import Any

STRATEGIES = ("buy_hold", "ma_cross")


def _ma(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    running = 0.0
    for i, value in enumerate(values):
        running += value
        if i >= window:
            running -= values[i - window]
        out.append(running / window if i >= window - 1 else None)
    return out


def run_backtest(
    rows: list[dict[str, Any]],
    *,
    strategy: str = "ma_cross",
    fast: int = 20,
    slow: int = 60,
    fee_bps: float = 5.0,
) -> dict[str, Any]:
    if strategy not in STRATEGIES:
        raise ValueError(f"unsupported strategy: {strategy}")
    # Missing/zero closes are trading halts, not "no move". Compressing them
    # would turn a two-day gap into one day's return and mis-date every later
    # execution, so refuse the window instead of silently dropping rows.
    invalid = [str(row.get("date")) for row in rows if row.get("close") is None or row.get("close") <= 0]
    if invalid:
        sample = "、".join(invalid[:5]) + ("…" if len(invalid) > 5 else "")
        raise ValueError(f"窗口内存在缺失/无效收盘价（{sample}），无法按交易日回测")
    bars = list(rows)
    if len(bars) < 3:
        raise ValueError("backtest needs at least 3 valid closes")
    if strategy == "ma_cross":
        if fast < 1 or slow <= fast:
            raise ValueError("ma_cross requires 1 <= fast < slow")
        if len(bars) <= slow + 1:
            raise ValueError(f"ma_cross needs more than {slow + 1} bars")

    closes = [float(row["close"]) for row in bars]
    dates = [str(row.get("date")) for row in bars]
    n = len(closes)

    if strategy == "buy_hold":
        signals = [1] * n
    else:
        fast_ma, slow_ma = _ma(closes, fast), _ma(closes, slow)
        signals = [
            1 if (fast_ma[i] is not None and slow_ma[i] is not None and fast_ma[i] > slow_ma[i]) else 0
            for i in range(n)
        ]

    fee = fee_bps / 10_000
    trades: list[dict[str, Any]] = []
    equity = 1.0
    daily_returns: list[float] = []
    held_intervals = 0
    entry_date = entry_price = None

    def close_trade(exit_date: str, exit_price: float, *, open_trade: bool) -> None:
        if entry_date is None or not entry_price:
            return
        gross = exit_price / entry_price - 1
        # All-in: entry fee shrinks the stake, a closed trade also pays an exit
        # fee. ret_pct stays gross; net_ret_pct is the same trade after fees.
        sides = 1 if open_trade else 2
        net = (1 + gross) * (1 - fee) ** sides - 1
        trade = {
            "entry_date": entry_date,
            "exit_date": exit_date,
            "entry": entry_price,
            "exit": exit_price,
            "ret_pct": round(gross * 100, 4),
            "net_ret_pct": round(net * 100, 4),
        }
        if open_trade:
            trade["open"] = True
        trades.append(trade)

    # buy_hold is invested from the first close; timing strategies start flat.
    held = 0
    if strategy == "buy_hold":
        if fee:
            equity *= 1 - fee
        held = 1
        entry_date, entry_price = dates[0], closes[0]
    equity_curve = [equity]

    for i in range(1, n):
        before = equity
        # The close-to-close move belongs to the position held BEFORE today's
        # trade; today's trade happens at today's close and earns nothing yet.
        equity *= 1 + held * (closes[i] / closes[i - 1] - 1)
        if held:
            held_intervals += 1
        target = signals[i - 1]  # signal seen at yesterday's close
        if target != held:
            equity *= 1 - fee
            if target == 1:
                entry_date, entry_price = dates[i], closes[i]
            else:
                close_trade(dates[i], closes[i], open_trade=False)
                entry_date = entry_price = None
            held = target
        daily_returns.append(equity / before - 1)
        equity_curve.append(equity)

    if held == 1 and entry_date is not None and entry_price:
        close_trade(dates[-1], closes[-1], open_trade=True)

    total = equity_curve[-1] - 1
    growth_days = max(1, n - 1)
    cagr = (equity_curve[-1]) ** (252 / growth_days) - 1 if equity_curve[-1] > 0 else -1
    peak, max_dd = equity_curve[0], 0.0
    for value in equity_curve[1:]:
        peak = max(peak, value)
        max_dd = min(max_dd, value / peak - 1)
    mean = sum(daily_returns) / len(daily_returns) if daily_returns else 0.0
    variance = (
        sum((r - mean) ** 2 for r in daily_returns) / len(daily_returns)
        if daily_returns
        else 0.0
    )
    std = variance ** 0.5
    sharpe = (mean / std * (252 ** 0.5)) if len(daily_returns) >= 2 and std > 0 else None
    exposure = held_intervals / (n - 1)
    benchmark = closes[-1] / closes[0] - 1

    return {
        "strategy": strategy,
        "params": {"fast": fast, "slow": slow, "fee_bps": fee_bps} if strategy == "ma_cross" else {"fee_bps": fee_bps},
        "window": {"start": dates[0], "end": dates[-1], "observations": n},
        "metrics": {
            "total_return_pct": round(total * 100, 4),
            "cagr_pct": round(cagr * 100, 4),
            "max_drawdown_pct": round(max_dd * 100, 4),
            "sharpe": round(sharpe, 4) if sharpe is not None else None,
            "exposure_pct": round(exposure * 100, 4),
            "trades": len(trades),
        },
        "benchmark_buy_hold_pct": round(benchmark * 100, 4),
        "trades_detail": trades[:100],
        "trades_truncated": len(trades) > 100,
        "assumptions": [
            "信号在收盘价计算，下一交易日收盘执行（无未来函数）",
            "成交日只计成交后的涨跌；成交前当日涨跌不归策略",
            f"每次仓位变化按成交时净值收取 {fee_bps} bps 手续费，未计滑点",
            "使用源站未复权日收盘价，未计分红与拆股调整",
            "年化按 252 个交易日折算；夏普以真实日收益计算、无风险利率按 0，收益段不足 2 或波动为 0 时为空",
            "基准与交易明细 ret_pct 为毛收益；net_ret_pct 已扣该笔手续费",
        ],
    }
