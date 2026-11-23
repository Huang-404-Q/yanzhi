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

import math
from fractions import Fraction
from typing import Any

STRATEGIES = ("buy_hold", "ma_cross")


def _log_ratio(before: float, after: float) -> float:
    """log(after/before) without losing a tiny difference to log rounding.

    Sterbenz: when before and after are close, their difference is exact, so
    log1p((after-before)/before) keeps precision that log(after)-log(before) loses.
    """
    rel = (after - before) / before
    if rel > -1 and math.isfinite(rel):
        return math.log1p(rel)
    return math.log(after) - math.log(before)


def _ma(values: list[float], window: int) -> list[Fraction | None]:
    """Exact moving average of the binary floats.

    Float averages make economically equal lines differ by an ulp, while genuine
    tiny crosses can be only 1–2 ulp. Exact rational sums separate the two
    without an arbitrary tolerance (and cannot overflow).
    """
    # Use the decimal text, not the binary value: 10.08/10.06/10.04 average to
    # 10.05 economically, while their binary floats differ by ~1e-16.
    exact = [Fraction(str(value)) for value in values]
    out: list[Fraction | None] = []
    running = Fraction(0)
    for i, value in enumerate(exact):
        running += value
        if i >= window:
            running -= exact[i - window]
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
    if not math.isfinite(fee_bps) or fee_bps < 0:
        raise ValueError("fee_bps must be a finite non-negative number")
    # Missing/zero closes are trading halts, not "no move". Compressing them
    # would turn a two-day gap into one day's return and mis-date every later
    # execution, so refuse the window instead of silently dropping rows.
    invalid = []
    for row in rows:
        try:
            value = float(row.get("close"))
        except (TypeError, ValueError):
            invalid.append(str(row.get("date")))
            continue
        if not math.isfinite(value) or value <= 0:
            invalid.append(str(row.get("date")))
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
        # Strict crossover state: long only after the fast line has been at or
        # below the slow line and then rises above it. A window that starts
        # already above does not back-fill an entry.
        signals: list[int] = []
        armed = False
        state = 0
        for i in range(n):
            if fast_ma[i] is None or slow_ma[i] is None:
                signals.append(0)
                continue
            if fast_ma[i] < slow_ma[i]:
                # Strict death cross: equality alone does not exit.
                armed = True
                state = 0
            elif fast_ma[i] > slow_ma[i]:
                state = 1 if armed else 0
            else:
                # Equality is "at or below" for the next entry, but does not
                # change an existing position.
                armed = True
            signals.append(state)

    fee = fee_bps / 10_000
    trades: list[dict[str, Any]] = []
    log_equity = 0.0
    daily_returns: list[float | None] = []
    daily_logs: list[float] = []
    held_intervals = 0
    entry_date = entry_price = None

    open_position: dict[str, Any] | None = None

    def expm1_or_none(value: float) -> float | None:
        # exp(709.78) is the largest finite float; only reject beyond that, and
        # still verify the result (rounding at the boundary can overflow).
        if not math.isfinite(value) or value > 709.7:
            return None
        try:
            result = math.expm1(value)
        except OverflowError:
            return None
        return result if math.isfinite(result) else None


    def pct(value: float | None) -> float | None:
        if value is None:
            return None
        rounded = round(value * 100, 4)
        return rounded if math.isfinite(rounded) else None

    def close_trade(exit_date: str, exit_price: float, *, open_trade: bool) -> None:
        nonlocal open_position
        if entry_date is None or not entry_price:
            return
        # Work in logs: `exit/entry` can overflow even when both prices are finite.
        log_gross = _log_ratio(entry_price, exit_price)
        sides = 1 if open_trade else 2
        log_net = log_gross + sides * math.log1p(-fee)
        trade: dict[str, Any] = {
            "entry_date": entry_date,
            "entry": entry_price,
            "ret_pct": pct(expm1_or_none(log_gross)),
            "net_ret_pct": pct(expm1_or_none(log_net)),
        }
        if open_trade:
            # Not a sale: the last close is a valuation mark, not an exit price,
            # and the exit fee has not been charged.
            trade.update(
                {
                    "open": True,
                    "realized": False,
                    "mark_date": exit_date,
                    "mark_price": exit_price,
                }
            )
            open_position = dict(trade)
        else:
            trade.update(
                {"exit_date": exit_date, "exit": exit_price, "realized": True}
            )
        trades.append(trade)

    # buy_hold is invested from the first close; timing strategies start flat.
    held = 0
    if strategy == "buy_hold":
        log_equity += math.log1p(-fee)
        held = 1
        entry_date, entry_price = dates[0], closes[0]
    log_marks = [0.0]
    if strategy == "buy_hold":
        # Record the post-entry mark so the entry fee appears as a drawdown even
        # if the next bar rallies above the starting capital.
        log_marks.append(log_equity)
    prev_log = 0.0

    for i in range(1, n):
        # The close-to-close move belongs to the position held BEFORE today's
        # trade; today's trade happens at today's close and earns nothing yet.
        # Log differences neither overflow nor cancel for extreme moves.
        if held:
            log_equity += _log_ratio(closes[i - 1], closes[i])
            held_intervals += 1
        target = signals[i - 1]  # signal seen at yesterday's close
        if target != held:
            log_equity += math.log1p(-fee)
            if target == 1:
                entry_date, entry_price = dates[i], closes[i]
            else:
                close_trade(dates[i], closes[i], open_trade=False)
                entry_date = entry_price = None
            held = target
        # The first sample is measured from initial capital, so an entry fee
        # paid at the first close is part of the return series (and Sharpe),
        # not hidden by taking the post-fee equity as the starting mark.
        delta = log_equity - prev_log
        if abs(delta) < 1e-15:
            delta = 0.0  # economically zero (fee vs one-tick move cancels)
        daily_returns.append(expm1_or_none(delta))
        daily_logs.append(delta)
        prev_log = log_equity
        log_marks.append(log_equity)

    if held == 1 and entry_date is not None and entry_price:
        close_trade(dates[-1], closes[-1], open_trade=True)

    total = expm1_or_none(log_equity)
    growth_days = max(1, n - 1)
    cagr = expm1_or_none(log_equity * 252 / growth_days)
    peak_log, max_dd = 0.0, 0.0
    for mark in log_marks:
        peak_log = max(peak_log, mark)
        max_dd = min(max_dd, math.expm1(mark - peak_log))
    sharpe = None
    if daily_logs and max(daily_logs) > 709.7:
        # At least one simple return is not representable. Compare segments in
        # a common exponent space instead of capping them to the same value.
        max_log = max(daily_logs)
        scaled = [math.exp(delta - max_log) for delta in daily_logs]
        mean_s = sum(scaled) / len(scaled)
        var_s = sum((r - mean_s) ** 2 for r in scaled) / len(scaled)
        if len(scaled) >= 2 and var_s > 1e-27:
            sharpe = mean_s / (var_s ** 0.5) * (252 ** 0.5)
    else:
        finite_returns = [r for r in daily_returns if r is not None]
        scale = max((abs(r) for r in finite_returns), default=0.0)
        if len(finite_returns) >= 2 and scale > 0 and math.isfinite(scale):
            scaled = [r / scale for r in finite_returns]
            mean_s = sum(scaled) / len(scaled)
            var_s = sum((r - mean_s) ** 2 for r in scaled) / len(scaled)
            if var_s > 1e-27:
                sharpe = mean_s / (var_s ** 0.5) * (252 ** 0.5)
    exposure = held_intervals / (n - 1)
    benchmark = expm1_or_none(_log_ratio(closes[0], closes[-1]))
    total_pct = pct(total)
    cagr_pct = pct(cagr)
    max_dd_pct = pct(max_dd)
    benchmark_pct = pct(benchmark)
    overflow_metrics = [
        name
        for name, value in (
            ("total_return_pct", total_pct),
            ("cagr_pct", cagr_pct),
            ("benchmark_buy_hold_pct", benchmark_pct),
        )
        if value is None
    ]

    return {
        "strategy": strategy,
        "params": {"fast": fast, "slow": slow, "fee_bps": fee_bps} if strategy == "ma_cross" else {"fee_bps": fee_bps},
        "window": {"start": dates[0], "end": dates[-1], "observations": n},
        "metrics": {
            "total_return_pct": total_pct,
            "cagr_pct": cagr_pct,
            "max_drawdown_pct": max_dd_pct,
            "sharpe": round(sharpe, 4) if sharpe is not None and math.isfinite(sharpe) else None,
            "exposure_pct": pct(exposure),
            "trades": len(trades),
        },
        "benchmark_buy_hold_pct": benchmark_pct,
        "overflow_metrics": overflow_metrics,
        "trades_detail": trades[:100],
        "trades_truncated": len(trades) > 100,
        # Kept outside the 100-row cap: truncation must not hide that a position
        # is still open at the end of the window.
        "open_position": open_position,
        "assumptions": [
            "buy_hold 在窗口首个收盘价建仓并持有到窗口末；期末不强制卖出，不扣卖出费",
            "ma_cross 严格上穿买入、严格下穿卖出；fast 等于 slow 时保持原仓位，窗口开头已在上方不会追买",
            "买入日从买入收盘起计收益；卖出日计到卖出收盘为止（卖出前当日涨跌仍归原持仓）",
            f"每次仓位变化按成交时净值收取 {fee_bps} bps 手续费，未计滑点",
            "全仓、仅收盘成交；未模拟停牌、涨跌停无法成交、滑点与冲击成本",
            "使用源站未复权日收盘价，未计分红与拆股调整",
            "年化按 252 个交易日折算；夏普用 n−1 段相邻收盘区间收益（首段含首个收盘建仓费），无风险利率按 0，收益段不足 2 或波动为 0 时为空",
            "基准与交易明细 ret_pct 为毛收益；net_ret_pct 已扣该笔手续费；open=true 为未平仓估值",
        ],
    }
