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
EXECUTIONS = ("next_close", "next_open", "next_vwap")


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
    prev_close: float, limit_pct: float, policy: str = "all_day",
) -> bool:
    """Whether the execution is blocked at a price limit.

    all_day: only a sealed day (high == low) blocks.
    strict: any execution price at the limit blocks (conservative when the
    stock opened at the limit and later traded off it).
    """
    if policy == "all_day" and (high is None or low is None or abs(high - low) > 0.005):
        return False
    up = round(prev_close * (1 + limit_pct), 2)
    down = round(prev_close * (1 - limit_pct), 2)
    if side == "buy":
        return price >= up - 0.005
    return price <= down + 0.005


def _participation_cap_weight(
    i: int, price: float, volumes: list[float | None],
    log_equity: float, participation: float, capital: float,
) -> float | None:
    """Max tradable weight of current equity under the volume cap."""
    if participation >= 1:
        return None
    volume = volumes[i]
    if not volume:
        return None
    try:
        equity_value = math.exp(log_equity) * capital
    except OverflowError:
        return 0.0
    return (volume * price * participation) / equity_value if equity_value > 0 else 1.0


def run_backtest(
    rows: list[dict[str, Any]],
    *,
    strategy: str = "ma_cross",
    fast: int = 20,
    slow: int = 60,
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    impact_bps: float = 0.0,
    position_pct: float = 100.0,
    execution: str = "next_close",
    limit_pct: float | None = None,
    limit_policy: str = "all_day",
    max_participation_pct: float = 100.0,
    initial_capital: float = 1_000_000.0,
    rebalance: str = "daily",
) -> dict[str, Any]:
    if strategy not in STRATEGIES:
        raise ValueError(f"unsupported strategy: {strategy}")
    if execution not in EXECUTIONS:
        raise ValueError("execution must be next_close, next_open or next_vwap")
    if rebalance not in {"daily", "none"}:
        raise ValueError("rebalance must be daily or none")
    if limit_policy not in {"all_day", "strict"}:
        raise ValueError("limit_policy must be all_day or strict")
    for name, value in (
        ("fee_bps", fee_bps),
        ("slippage_bps", slippage_bps),
        ("impact_bps", impact_bps),
    ):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative number")
    if not math.isfinite(position_pct) or not 0 < position_pct <= 100:
        raise ValueError("position_pct must be in (0, 100]")
    if not math.isfinite(max_participation_pct) or not 0 < max_participation_pct <= 100:
        raise ValueError("max_participation_pct must be in (0, 100]")
    if not math.isfinite(initial_capital) or initial_capital <= 0:
        raise ValueError("initial_capital must be a positive number")
    weight = position_pct / 100
    participation = max_participation_pct / 100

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
    if execution == "next_vwap":
        missing_vwap = [
            str(row.get("date"))
            for row in bars[1:]
            if _valid_price(row.get("vwap")) is None
            and not (
                _valid_price(row.get("amount")) is not None
                and _valid_price(row.get("volume")) is not None
                and float(row["volume"]) > 0
            )
        ]
        if missing_vwap:
            raise ValueError(
                "next_vwap 执行需要每根日线的成交额/成交量（或 vwap）；缺失："
                + "、".join(missing_vwap[:5])
            )

    closes = [float(row["close"]) for row in bars]
    opens = [_valid_price(row.get("open")) for row in bars]
    highs = [_valid_price(row.get("high")) for row in bars]
    lows = [_valid_price(row.get("low")) for row in bars]
    volumes = [_valid_price(row.get("volume")) for row in bars]
    vwaps = []
    for row in bars:
        vwap = _valid_price(row.get("vwap"))
        if vwap is None:
            amount = _valid_price(row.get("amount"))
            volume = _valid_price(row.get("volume"))
            if amount is not None and volume:
                vwap = amount / volume
        vwaps.append(vwap)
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
    trade_slip = (slippage_bps + impact_bps) / 10_000
    intraday_exec = execution in {"next_open", "next_vwap"}
    trades: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    partial_fills: list[dict[str, Any]] = []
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
        first_raw = (
            vwaps[0] if execution == "next_vwap"
            else opens[0] if execution == "next_open"
            else closes[0]
        ) or closes[0]
        if _participation_cap_weight(
            0, first_raw, volumes, 0.0, participation, initial_capital
        ) == 0:
            blocked.append(
                {
                    "date": dates[0],
                    "side": "buy",
                    "reason": "成交量参与率上限，委托未成交",
                    "price": round(first_raw, 4),
                }
            )
        else:
            cap = _participation_cap_weight(
                0, first_raw, volumes, 0.0, participation, initial_capital
            )
            fill = weight if cap is None else min(weight, cap)
            exec_price = first_raw * (1 + trade_slip)
            log_equity += math.log1p(-fee * fill)
            log_equity += _log_growth(fill, _log_ratio(exec_price, first_raw))
            held = fill
            entry_date, entry_price = dates[0], exec_price
            if fill < weight:
                partial_fills.append(
                    {"date": dates[0], "side": "buy", "filled_pct": round(fill * 100, 4)}
                )
            if intraday_exec:
                log_equity += _log_growth(held, _log_ratio(first_raw, closes[0]))
    log_marks = [0.0]
    if strategy == "buy_hold":
        log_marks.append(log_equity)
    prev_log = 0.0
    order_target: float | None = None
    if strategy == "buy_hold" and 1e-12 < held < weight - 1e-12:
        order_target = weight

    def grow(held_weight: float, log_return: float) -> float:
        nonlocal log_equity
        growth = _log_growth(held_weight, log_return)
        log_equity += growth
        if rebalance == "none" and held_weight > 0:
            # Weight drifts with the invested sleeve; cash stays fixed.
            log_new_weight = math.log(held_weight) + log_return - growth
            return math.exp(log_new_weight) if log_new_weight > -745 else 0.0
        return held_weight

    for i in range(1, n):
        held_before_day = held
        raw_exec = (
            vwaps[i] if execution == "next_vwap"
            else opens[i] if execution == "next_open"
            else closes[i]
        ) or closes[i]
        # Before the trade: move from the previous close to the execution price.
        if intraday_exec and held > 0:
            held = grow(held, _log_ratio(closes[i - 1], raw_exec))
        elif execution == "next_close" and held > 0:
            held = grow(held, _log_ratio(closes[i - 1], closes[i]))

        desired_state = signals[i - 1]
        desired_target = weight if desired_state else 0.0
        if order_target is not None and abs(order_target - desired_target) > 1e-12:
            order_target = None  # signal flipped: cancel the unfilled remainder
        target = order_target if order_target is not None else desired_target
        if rebalance == "none":
            should_trade = (
                (target > 0 and held <= 0)
                or (target == 0 and held > 0)
                or (order_target is not None and abs(target - held) > 1e-12)
            )
        else:
            should_trade = abs(target - held) > 1e-12
        traded_here = False
        if should_trade:
            side = "buy" if target > held else "sell"
            prev_close = closes[i - 1]
            locked = False
            if limit_pct:
                locked = _locked_limit(
                    side, raw_exec, highs[i], lows[i], prev_close, limit_pct,
                    limit_policy,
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
                fill = abs(target - held)
                cap = _participation_cap_weight(
                    i, raw_exec, volumes, log_equity, participation, initial_capital
                )
                if cap is not None and fill > cap:
                    fill = cap
                if fill <= 1e-12:
                    blocked.append(
                        {
                            "date": dates[i],
                            "side": side,
                            "reason": "成交量参与率上限，委托未成交",
                            "price": round(raw_exec, 4),
                        }
                    )
                else:
                    log_equity += math.log1p(-fee * fill)
                    exec_price = raw_exec * (1 + trade_slip) if side == "buy" else raw_exec * (1 - trade_slip)
                    before, after = (
                        (exec_price, raw_exec) if side == "buy" else (raw_exec, exec_price)
                    )
                    log_equity += _log_growth(fill, _log_ratio(before, after))
                    if side == "buy":
                        if held > 0 and entry_price:
                            entry_price = (entry_price * held + exec_price * fill) / (held + fill)
                        else:
                            entry_date, entry_price = dates[i], exec_price
                        held += fill
                    else:
                        held -= fill
                        if held <= 1e-12:
                            close_trade(dates[i], exec_price, open_trade=False)
                            entry_date = entry_price = None
                            held = 0.0
                    traded_here = True
                    if abs(target - held) > 1e-12:
                        order_target = target
                        partial_fills.append(
                            {
                                "date": dates[i],
                                "side": side,
                                "filled_pct": round(fill * 100, 4),
                                "remaining_pct": round(abs(target - held) * 100, 4),
                            }
                        )
                    else:
                        order_target = None
                traded_here = True

        # After the trade: open -> close belongs to the new position.
        if intraday_exec and held > 0:
            held = grow(held, _log_ratio(raw_exec, closes[i]))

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
            else "信号收盘计算，下一交易日成交量加权均价（VWAP）成交"
            if execution == "next_vwap"
            else "信号收盘计算，下一交易日收盘价成交"
        ),
        f"目标仓位 {position_pct:g}%（{'买入后不再平衡，权重随价格漂移' if rebalance == 'none' else '按日再平衡'}，其余现金收益按 0）",
        f"每次仓位变化按成交名义金额收取 {fee_bps} bps 手续费 + {slippage_bps} bps 滑点 + {impact_bps} bps 冲击成本",
        f"单日成交量参与率上限 {max_participation_pct:g}%（按初始资金 {initial_capital:g} 元折算名义金额）；超限部分按日顺延，见 partial_fills",
        (
            f"按涨跌停幅度 {limit_pct * 100:.0f}% 检查封板（{limit_policy}）；封板日不成交并顺延"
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
            "impact_bps": impact_bps,
            "position_pct": position_pct,
            "execution": execution,
            "limit_pct": limit_pct,
            "limit_policy": limit_policy,
            "max_participation_pct": max_participation_pct,
            "initial_capital": initial_capital,
            "rebalance": rebalance,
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
        "partial_fills": partial_fills[:100],
        "partial_fills_count": len(partial_fills),
        "trades_detail": trades[:100],
        "trades_truncated": len(trades) > 100,
        "open_position": open_position,
        "assumptions": assumptions,
    }
