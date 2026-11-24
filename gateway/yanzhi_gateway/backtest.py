"""Transparent daily backtest over the gateway's own history rows.

Rules are stated in the output, not hidden in the code:
- signal at a close; execution at the next close or next open;
- a position earns only the price move it was held through (open/close segments);
- fees and slippage are charged on the traded notional;
- position_pct is a daily-rebalanced target weight; the rest is cash earning 0;
- optional price-limit check blocks fills on a locked limit-up/limit-down day;
- prices may be adjusted upstream; this engine receives whatever basis it is given.
No look-ahead: a signal at bar i is executed at bar i+1.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

STRATEGIES = ("buy_hold", "ma_cross")
EXECUTIONS = ("next_close", "next_open")


def _log_ratio(before: float, after: float) -> float:
    """log(after/before) without losing a tiny difference to log rounding."""
    rel = (after - before) / before
    if rel > -1 and math.isfinite(rel):
        return math.log1p(rel)
    return math.log(after) - math.log(before)


def _log_growth(weight: float, log_return: float) -> float:
    """log(1 + weight * (exp(log_return) - 1)), safe for extreme moves."""
    if weight <= 0:
        return 0.0
    if weight >= 1:
        return log_return
    if log_return > 700:
        # w * exp(r) dominates the (1-w) cash term.
        return math.log(weight) + log_return
    return math.log1p(weight * math.expm1(log_return))


def _ma(values: list[float], window: int) -> list[Fraction | None]:
    """Exact moving average of the decimal prices.

    Float averages make economically equal lines differ by an ulp, while genuine
    tiny crosses can be only 1–2 ulp. Exact rational sums separate the two
    without an arbitrary tolerance (and cannot overflow).
    """
    exact = [Fraction(str(value)) for value in values]
    out: list[Fraction | None] = []
    running = Fraction(0)
    for i, value in enumerate(exact):
        running += value
        if i >= window:
            running -= exact[i - window]
        out.append(running / window if i >= window - 1 else None)
    return out


def _valid_price(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _locked_limit(
    side: str, price: float, high: float | None, low: float | None,
    prev_close: float, limit_pct: float,
) -> bool:
    """A locked limit day has high == low at the limit price."""
    if high is None or low is None:
        return False
    if abs(high - low) > 0.005:
        return False
    up = round(prev_close * (1 + limit_pct), 2)
    down = round(prev_close * (1 - limit_pct), 2)
    if side == "buy":
        return price >= up - 0.005
    return price <= down + 0.005


def run_backtest(
    rows: list[dict[str, Any]],
    *,
    strategy: str = "ma_cross",
    fast: int = 20,
    slow: int = 60,
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    position_pct: float = 100.0,
    execution: str = "next_close",
    limit_pct: float | None = None,
) -> dict[str, Any]:
    if strategy not in STRATEGIES:
        raise ValueError(f"unsupported strategy: {strategy}")
    if execution not in EXECUTIONS:
        raise ValueError("execution must be next_close or next_open")
    for name, value in (("fee_bps", fee_bps), ("slippage_bps", slippage_bps)):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative number")
    if not math.isfinite(position_pct) or not 0 < position_pct <= 100:
        raise ValueError("position_pct must be in (0, 100]")
    weight = position_pct / 100

    invalid = []
    for row in rows:
        if _valid_price(row.get("close")) is None:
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
    if execution == "next_open":
        missing_open = [
            str(row.get("date")) for row in bars[1:]
            if _valid_price(row.get("open")) is None
        ]
        if missing_open:
            raise ValueError(
                "next_open 执行需要每根日线的开盘价；缺失："
                + "、".join(missing_open[:5])
            )

    closes = [float(row["close"]) for row in bars]
    opens = [_valid_price(row.get("open")) for row in bars]
    highs = [_valid_price(row.get("high")) for row in bars]
    lows = [_valid_price(row.get("low")) for row in bars]
    dates = [str(row.get("date")) for row in bars]
    n = len(closes)

    if strategy == "buy_hold":
        signals = [1] * n
    else:
        fast_ma, slow_ma = _ma(closes, fast), _ma(closes, slow)
        signals: list[int] = []
        armed = False
        state = 0
        for i in range(n):
            if fast_ma[i] is None or slow_ma[i] is None:
                signals.append(0)
                continue
            if fast_ma[i] < slow_ma[i]:
                armed = True
                state = 0
            elif fast_ma[i] > slow_ma[i]:
                state = 1 if armed else 0
            # Equality neither arms an entry nor exits.
            signals.append(state)

    fee = fee_bps / 10_000
    slippage = slippage_bps / 10_000
    trades: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    log_equity = 0.0
    daily_returns: list[float | None] = []
    daily_logs: list[float] = []
    exposure_sum = 0.0
    entry_date = entry_price = None
    open_position: dict[str, Any] | None = None

    def expm1_or_none(value: float) -> float | None:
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
        log_gross = _log_ratio(entry_price, exit_price)
        sides = 1 if open_trade else 2
        log_net = log_gross + sides * math.log1p(-fee)
        trade: dict[str, Any] = {
            "entry_date": entry_date,
            "entry": round(entry_price, 4),
            "ret_pct": pct(expm1_or_none(log_gross)),
            "net_ret_pct": pct(expm1_or_none(log_net)),
            "weight_pct": round(weight * 100, 2),
        }
        if open_trade:
            trade.update(
                {
                    "open": True,
                    "realized": False,
                    "mark_date": exit_date,
                    "mark_price": round(exit_price, 4),
                }
            )
            open_position = dict(trade)
        else:
            trade.update(
                {
                    "exit_date": exit_date,
                    "exit": round(exit_price, 4),
                    "realized": True,
                }
            )
        trades.append(trade)

    # buy_hold enters on the first bar; timing strategies start flat.
    held = 0.0
    held_before_day = 0.0
    if strategy == "buy_hold":
        first_raw = (opens[0] if execution == "next_open" else closes[0]) or closes[0]
        exec_price = first_raw * (1 + slippage)
        log_equity += math.log1p(-fee * weight)
        log_equity += _log_growth(weight, _log_ratio(exec_price, first_raw))
        held = weight
        entry_date, entry_price = dates[0], exec_price
        if execution == "next_open":
            log_equity += _log_growth(weight, _log_ratio(first_raw, closes[0]))
    log_marks = [0.0]
    if strategy == "buy_hold":
        log_marks.append(log_equity)
    prev_log = 0.0

    for i in range(1, n):
        held_before_day = held
        raw_exec = (opens[i] if execution == "next_open" else closes[i]) or closes[i]
        # Before the trade: move from the previous close to the execution price.
        if execution == "next_open" and held > 0:
            log_equity += _log_growth(held, _log_ratio(closes[i - 1], raw_exec))
        elif execution == "next_close" and held > 0:
            log_equity += _log_growth(held, _log_ratio(closes[i - 1], closes[i]))

        target = weight if signals[i - 1] else 0.0
        traded_here = False
        if abs(target - held) > 1e-12:
            side = "buy" if target > held else "sell"
            prev_close = closes[i - 1]
            locked = False
            if limit_pct:
                locked = _locked_limit(
                    side, raw_exec, highs[i], lows[i], prev_close, limit_pct
                )
            if locked:
                blocked.append(
                    {
                        "date": dates[i],
                        "side": side,
                        "reason": "涨跌停封板，无法成交",
                        "price": round(raw_exec, 4),
                    }
                )
            else:
                log_equity += math.log1p(-fee * abs(target - held))
                exec_price = raw_exec * (1 + slippage) if side == "buy" else raw_exec * (1 - slippage)
                # Mark the traded slice at the actual fill, not at the raw price.
                before, after = (
                    (exec_price, raw_exec) if side == "buy" else (raw_exec, exec_price)
                )
                log_equity += _log_growth(
                    abs(target - held), _log_ratio(before, after)
                )
                if side == "buy":
                    entry_date, entry_price = dates[i], exec_price
                else:
                    close_trade(dates[i], exec_price, open_trade=False)
                    entry_date = entry_price = None
                held = target
                traded_here = True

        # After the trade: open -> close belongs to the new position.
        if execution == "next_open" and held > 0:
            log_equity += _log_growth(held, _log_ratio(raw_exec, closes[i]))

        if execution == "next_close":
            day_held = held_before_day
        else:
            day_held = held_before_day if held_before_day > 0 else (held if traded_here else 0.0)
        exposure_sum += day_held

        delta = log_equity - prev_log
        if abs(delta) < 1e-15:
            delta = 0.0
        daily_returns.append(expm1_or_none(delta))
        daily_logs.append(delta)
        prev_log = log_equity
        log_marks.append(log_equity)

    if held > 0 and entry_date is not None and entry_price:
        close_trade(dates[-1], closes[-1], open_trade=True)

    total = expm1_or_none(log_equity)
    growth_days = max(1, n - 1)
    cagr = expm1_or_none(log_equity * 252 / growth_days)
    peak_log, max_dd = 0.0, 0.0
    for mark in log_marks:
        peak_log = max(peak_log, mark)
        max_dd = min(max_dd, math.expm1(mark - peak_log))

    sharpe = None
    sharpe_reason = ""
    if daily_logs and max(daily_logs) > 709.7:
        max_log = max(daily_logs)
        scaled = [math.exp(delta - max_log) for delta in daily_logs]
        mean_s = sum(scaled) / len(scaled)
        var_s = sum((r - mean_s) ** 2 for r in scaled) / len(scaled)
        if len(scaled) >= 2 and var_s > 1e-18:
            sharpe = mean_s / (var_s ** 0.5) * (252 ** 0.5)
        else:
            sharpe_reason = "零或不可辨识的日收益波动"
    else:
        finite_returns = [r for r in daily_returns if r is not None]
        scale = max((abs(r) for r in finite_returns), default=0.0)
        if len(finite_returns) < 2:
            sharpe_reason = "有效收益段不足 2"
        elif scale == 0 or not math.isfinite(scale):
            sharpe_reason = "零或不可辨识的日收益波动"
        else:
            scaled = [r / scale for r in finite_returns]
            mean_s = sum(scaled) / len(scaled)
            var_s = sum((r - mean_s) ** 2 for r in scaled) / len(scaled)
            if var_s > 1e-18:
                sharpe = mean_s / (var_s ** 0.5) * (252 ** 0.5)
            else:
                sharpe_reason = "零或不可辨识的日收益波动"

    exposure = exposure_sum / (n - 1)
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
    assumptions = [
        "buy_hold 在窗口首个可执行价建仓并持有到窗口末；期末不强制卖出，不扣卖出费",
        "ma_cross 严格上穿买入、严格下穿卖出；fast 等于 slow 时保持原仓位；窗口开头已在上方不会追买",
        (
            "信号收盘计算，下一交易日开盘价成交"
            if execution == "next_open"
            else "信号收盘计算，下一交易日收盘价成交"
        ),
        f"目标仓位 {position_pct:g}%（按日再平衡，其余现金收益按 0）",
        f"每次仓位变化按成交名义金额收取 {fee_bps} bps 手续费 + {slippage_bps} bps 滑点",
        (
            f"按涨跌停幅度 {limit_pct * 100:.0f}% 检查封板；封板日不成交并顺延"
            if limit_pct
            else "未启用涨跌停封板检查"
        ),
        "年化按 252 个交易日；夏普用 n−1 段日收益，无风险利率按 0，波动不可辨识时为空",
        "基准与交易明细 ret_pct 为毛收益；net_ret_pct 已扣手续费；open=true 为未平仓估值",
    ]
    return {
        "strategy": strategy,
        "params": {
            "fee_bps": fee_bps,
            "slippage_bps": slippage_bps,
            "position_pct": position_pct,
            "execution": execution,
            "limit_pct": limit_pct,
            **({"fast": fast, "slow": slow} if strategy == "ma_cross" else {}),
        },
        "window": {"start": dates[0], "end": dates[-1], "observations": n},
        "metrics": {
            "total_return_pct": total_pct,
            "cagr_pct": cagr_pct,
            "max_drawdown_pct": max_dd_pct,
            "sharpe": round(sharpe, 4) if sharpe is not None and math.isfinite(sharpe) else None,
            "sharpe_reason": sharpe_reason or None,
            "exposure_pct": pct(exposure),
            "trades": len(trades),
        },
        "benchmark_buy_hold_pct": benchmark_pct,
        "overflow_metrics": overflow_metrics,
        "blocked_trades": blocked[:100],
        "blocked_trades_count": len(blocked),
        "trades_detail": trades[:100],
        "trades_truncated": len(trades) > 100,
        "open_position": open_position,
        "assumptions": assumptions,
    }
