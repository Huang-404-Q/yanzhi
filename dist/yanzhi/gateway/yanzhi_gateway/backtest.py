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
from decimal import Decimal, ROUND_HALF_UP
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
    open_price: float | None = None,
) -> bool:
    """Whether the execution is blocked at a price limit.

    all_day: only a sealed day (high == low) blocks.
    strict: a sealed day, an open at the limit, or the execution price at the
    limit blocks (conservative when the stock traded off the limit).
    """
    # Exchange limit prices round half-up to the 0.01 tick; Python's round()
    # uses banker's rounding and can be one cent low (1.125 -> 1.12).
    up = float(
        (Decimal(str(prev_close)) * (Decimal(1) + Decimal(str(limit_pct)))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )
    down = float(
        (Decimal(str(prev_close)) * (Decimal(1) - Decimal(str(limit_pct)))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )

    def at_limit(value: float | None) -> bool:
        if value is None:
            return False
        if side == "buy":
            return value >= up - 1e-6
        return value <= down + 1e-6

    if policy == "all_day":
        if high is None or low is None or abs(high - low) > 0.005:
            return False
        return at_limit(price)
    if at_limit(price):
        return True
    return at_limit(open_price)


def _participation_cap_weight(
    i: int, volumes: list[float | None], amounts: list[float | None],
    raw_price: float, exec_price: float, log_equity: float,
    participation: float, capital: float,
) -> float | None:
    """Max tradable weight of current equity under the daily share volume.

    The cap is a share count first: volume * participation. Turnover/price is
    only a fallback when volume is missing, because an intraday range makes
    amount/close overstate the tradable shares. Converting the count to a
    weight uses the raw price, so a split/hfq scale factor cannot quietly
    double the shares traded; the execution notional is fill / ratio.
    """
    volume = volumes[i] if i < len(volumes) else None
    max_units = volume * participation if volume and volume > 0 else None
    if max_units is None:
        amount = amounts[i] if i < len(amounts) else None
        if not amount or not raw_price or raw_price <= 0:
            return None
        max_units = (amount * participation) / raw_price
    if not raw_price or raw_price <= 0:
        return None
    try:
        equity_value = math.exp(log_equity) * capital
    except OverflowError:
        return 0.0
    return (max_units * exec_price) / equity_value if equity_value > 0 else 1.0


def _limit_band(limit_pct, before, change_date: str, date_value: str):
    if before is not None and change_date and date_value < change_date:
        return before
    return limit_pct


def _infer_historical_st_band(
    band: float | None, date_value: str, ref_close: float | None,
    price: float | None, high: float | None, low: float | None,
) -> float | None:
    """Infer a 5% ST band on a sealed main-board day before 2026-07-06.

    Historical ST status is not in the daily OHLCV feed and the current name
    may already have been cleaned. A sealed day whose move is exactly the old
    ST limit is strong evidence; treating it as 5% is conservative (it can only
    block a fill that a 5% limit would have blocked).
    """
    if (
        band is not None and abs(band - 0.10) < 1e-12
        and date_value < "2026-07-06"
        and ref_close and price and high is not None and low is not None
        and abs(high - low) <= 0.005
    ):
        move = price / ref_close - 1
        if 0.045 <= abs(move) <= 0.055:
            return 0.05
    return band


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
    limit_pct_before: float | None = None,
    limit_change_date: str = "",
    infer_historical_st: bool = True,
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
    bars = [dict(row) for row in rows]
    # Rebase an adjusted series to its first raw price. The adapter does this
    # too; doing it here keeps direct engine callers honest when they pass
    # hfq/qfq rows with raw_* fields.
    anchor = next(
        (
            row for row in bars
            if _valid_price(row.get("raw_close")) and _valid_price(row.get("close"))
        ),
        None,
    )
    if anchor:
        scale = float(anchor["close"]) / float(anchor["raw_close"])
        if scale > 0 and math.isfinite(scale) and abs(scale - 1.0) > 1e-12:
            for row in bars:
                for field in ("open", "high", "low", "close", "vwap", "amount"):
                    value = _valid_price(row.get(field))
                    if value is not None:
                        row[field] = value / scale
                row["adjust_scale"] = scale
    if len(bars) < 3:
        raise ValueError("backtest needs at least 3 valid closes")
    if strategy == "ma_cross":
        if fast < 1 or slow <= fast:
            raise ValueError("ma_cross requires 1 <= fast < slow")
        if len(bars) <= slow + 1:
            raise ValueError(f"ma_cross needs more than {slow + 1} bars")
    first_exec_bar = 0 if strategy == "buy_hold" else 1
    if execution == "next_open":
        missing_open = [
            str(row.get("date")) for row in bars[first_exec_bar:]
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
            for row in bars[first_exec_bar:]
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
    raw_closes = [(_valid_price(row.get("raw_close")) or closes[i]) for i, row in enumerate(bars)]
    raw_opens = [(_valid_price(row.get("raw_open")) or opens[i]) for i, row in enumerate(bars)]
    raw_highs = [(_valid_price(row.get("raw_high")) or highs[i]) for i, row in enumerate(bars)]
    raw_lows = [(_valid_price(row.get("raw_low")) or lows[i]) for i, row in enumerate(bars)]
    amounts_raw = [
        (_valid_price(row.get("amount_raw")) or _valid_price(row.get("amount")))
        for row in bars
    ]
    ref_closes = [
        (_valid_price(row.get("ref_close")) or (raw_closes[i - 1] if i else raw_closes[i]))
        for i, row in enumerate(bars)
    ]
    vwaps = []
    for row in bars:
        vwap = _valid_price(row.get("vwap"))
        if vwap is None:
            amount = _valid_price(row.get("amount"))
            volume = _valid_price(row.get("volume"))
            if amount is not None and volume:
                vwap = amount / volume
        vwaps.append(vwap)
    raw_vwaps = []
    for i, row in enumerate(bars):
        amount = _valid_price(row.get("amount_raw"))
        volume = volumes[i]
        raw_vwaps.append(amount / volume if amount and volume else raw_closes[i])
    dates = [str(row.get("date")) for row in bars]
    n = len(closes)
    if len(set(dates)) != n:
        raise ValueError("窗口内存在重复日期，无法按交易日回测")
    if any(dates[i] <= dates[i - 1] for i in range(1, n)):
        raise ValueError("日线日期必须严格递增，无法按交易日回测")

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
    # A fee is paid out of cash, so the largest notional that can be bought
    # without borrowing is 1/(1+fee) of equity.
    solvency_cap = 1 / (1 + fee) if fee > 0 else 1.0
    intraday_exec = execution in {"next_open", "next_vwap"}
    trades: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    partial_fills: list[dict[str, Any]] = []
    log_equity = 0.0
    daily_returns: list[float | None] = []
    daily_logs: list[float] = []
    exposure_sum = 0.0
    entry_date = entry_price = None
    entry_weight_sum = 0.0
    trade_units = 0.0
    exit_units = 0.0
    exit_proceeds = 0.0
    order_units = 0.0
    order_side = ""
    open_position: dict[str, Any] | None = None

    def expm1_or_none(value: float) -> float | None:
        if not math.isfinite(value) or value > 709.7:
            return None
        try:
            result = math.expm1(value)
        except OverflowError:
            return None
        return result if math.isfinite(result) else None

    def equity_now_value() -> float:
        try:
            return math.exp(log_equity)
        except OverflowError:
            return 1e308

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
            "weight_pct": round(min(1.0, entry_weight_sum or weight) * 100, 2),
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

    def target_held(target: float) -> float:
        """Post-fee position weight that a pre-fee notional target implies."""
        target = max(0.0, min(target, solvency_cap))
        return target / (1 - fee * target) if target > 0 else 0.0

    def trade_notional(held_weight: float, wanted: float) -> float:
        """Pre-fee notional needed to move post-fee weight held -> wanted."""
        if wanted >= held_weight:
            return (wanted - held_weight) / (1 + fee * wanted)
        return (held_weight - wanted) / (1 - fee * wanted)

    def grow(held_weight: float, log_return: float) -> float:
        nonlocal log_equity
        growth = _log_growth(held_weight, log_return)
        log_equity += growth
        if held_weight > 0:
            # Actual weight drifts with the invested sleeve; daily mode then
            # rebalances back to its target, none holds the drift.
            log_new_weight = math.log(held_weight) + log_return - growth
            return math.exp(log_new_weight) if log_new_weight > -745 else 0.0
        return held_weight

    # buy_hold enters on the first bar; timing strategies start flat.
    held = 0.0
    held_before_day = 0.0
    if strategy == "buy_hold":
        first_raw = (
            vwaps[0] if execution == "next_vwap"
            else opens[0] if execution == "next_open"
            else closes[0]
        ) or closes[0]
        raw_first = (
            raw_vwaps[0] if execution == "next_vwap"
            else raw_opens[0] if execution == "next_open"
            else raw_closes[0]
        ) or raw_closes[0]
        blocked_first = False
        if limit_pct:
            band = _limit_band(limit_pct, limit_pct_before, limit_change_date, dates[0])
            if infer_historical_st:
                band = _infer_historical_st_band(
                    band, dates[0], ref_closes[0], raw_first, raw_highs[0], raw_lows[0]
                )
            locked = _locked_limit(
                "buy", raw_first, raw_highs[0], raw_lows[0],
                ref_closes[0], band, limit_policy, raw_opens[0],
            )
            if locked:
                blocked.append(
                    {
                        "date": dates[0],
                        "side": "buy",
                        "reason": (
                            "涨跌停封板，无法成交"
                            if raw_highs[0] is not None and raw_lows[0] is not None
                            and abs(raw_highs[0] - raw_lows[0]) <= 0.005
                            else "strict 拒单（开盘或执行价触及涨跌停）"
                        ),
                        "price": round(raw_first, 4),
                    }
                )
                order_side, order_units = "buy", weight * initial_capital / raw_first
                blocked_first = True
        if not blocked_first:
            exec_price = first_raw * (1 + trade_slip)
            cap = _participation_cap_weight(
                0, volumes, amounts_raw, raw_first, exec_price, 0.0,
                participation, initial_capital,
            )
            fill = min(weight, solvency_cap)
            if cap is not None:
                fill = min(fill, cap)
            fee_factor = 1 - fee * fill
            log_equity += math.log1p(-fee * fill)
            w_exec = fill / fee_factor
            log_equity += _log_growth(w_exec, _log_ratio(exec_price, first_raw))
            ratio = first_raw / exec_price if exec_price else 1.0
            position_value = fill * ratio
            cash_value = 1 - fill - fee * fill
            held = position_value / (position_value + cash_value) if position_value + cash_value > 0 else 0.0
            entry_date, entry_price = dates[0], exec_price
            entry_weight_sum = fill
            trade_units = fill * initial_capital / exec_price
            if cap is not None and cap < weight:
                partial_fills.append(
                    {
                        "date": dates[0],
                        "side": "buy",
                        "filled_pct": round(fill * 100, 4),
                        "filled_units": round(fill * initial_capital / exec_price, 2),
                        "volume_pct": round(
                            (fill * initial_capital / exec_price) / volumes[0] * 100, 4
                        ) if volumes and volumes[0] else None,
                    }
                )
                order_side, order_units = (
                    "buy", (weight - fill) * initial_capital / raw_first
                )
            if intraday_exec:
                held = grow(held, _log_ratio(first_raw, closes[0]))
    log_marks = [0.0]
    if strategy == "buy_hold":
        log_marks.append(log_equity)
    # Sharp/daily returns are close-to-close: the first interval is bar 0's
    # close to bar 1's close. Entry-day costs stay in total return and drawdown,
    # but an intraday open->close move must not leak into the first interval.
    prev_log = log_marks[-1]

    for i in range(1, n):
        held_before_day = held
        raw_exec = (
            vwaps[i] if execution == "next_vwap"
            else opens[i] if execution == "next_open"
            else closes[i]
        ) or closes[i]
        raw_exec_raw = (
            raw_vwaps[i] if execution == "next_vwap"
            else raw_opens[i] if execution == "next_open"
            else raw_closes[i]
        ) or raw_closes[i]
        # Before the trade: move from the previous close to the execution price.
        if intraday_exec and held > 0:
            held = grow(held, _log_ratio(closes[i - 1], raw_exec))
        elif execution == "next_close" and held > 0:
            held = grow(held, _log_ratio(closes[i - 1], closes[i]))

        desired_state = signals[i - 1]
        desired_target = weight if desired_state else 0.0
        if rebalance == "daily":
            order_units, order_side = 0.0, ""
        carried_order = order_units > 0 and bool(order_side)
        if order_units > 0 and order_side:
            equity_now = equity_now_value()
            current_units = (
                held * equity_now * initial_capital / raw_exec_raw
                if raw_exec_raw else 0.0
            )
            target_units = (
                current_units + order_units
                if order_side == "buy"
                else max(0.0, current_units - order_units)
            )
            target = (
                target_units * raw_exec_raw / (equity_now * initial_capital)
                if equity_now else 0.0
            )
            if (order_side == "buy" and desired_state == 0) or (
                order_side == "sell" and desired_state == 1
            ):
                order_units, order_side = 0.0, ""
                target = desired_target
        else:
            target = desired_target
        target_h = target_held(target)
        if rebalance == "none":
            should_trade = (
                (target_h > 0 and held <= 0)
                or (target_h == 0 and held > 0)
                or order_units > 0
            )
        else:
            should_trade = abs(target_h - held) > 1e-12
        traded_here = False
        if should_trade:
            side = order_side or ("buy" if target_h > held else "sell")
            band = _limit_band(limit_pct, limit_pct_before, limit_change_date, dates[i])
            if infer_historical_st:
                band = _infer_historical_st_band(
                    band, dates[i], ref_closes[i], raw_exec_raw, raw_highs[i], raw_lows[i]
                )
            locked = False
            if band:
                locked = _locked_limit(
                    side, raw_exec_raw, raw_highs[i], raw_lows[i],
                    ref_closes[i], band, limit_policy, raw_opens[i],
                )
            if locked:
                blocked.append(
                    {
                        "date": dates[i],
                        "side": side,
                        "reason": (
                            "涨跌停封板，无法成交"
                            if raw_highs[i] is not None and raw_lows[i] is not None
                            and abs(raw_highs[i] - raw_lows[i]) <= 0.005
                            else "strict 拒单（开盘或执行价触及涨跌停）"
                        ),
                        "price": round(raw_exec_raw, 4),
                    }
                )
            else:
                fill = trade_notional(held, target_h)
                equity_for_cap = equity_now_value()
                exec_price = (
                    raw_exec * (1 + trade_slip) if side == "buy"
                    else raw_exec * (1 - trade_slip)
                )
                cap = _participation_cap_weight(
                    i, volumes, amounts_raw, raw_exec_raw, exec_price,
                    log_equity, participation, initial_capital,
                )
                ratio = raw_exec / exec_price if exec_price else 1.0
                fill_exec = fill if side == "buy" else fill / ratio
                cap_binding = cap is not None and fill_exec > cap
                if cap_binding:
                    fill_exec = cap
                    fill = fill_exec if side == "buy" else fill_exec * ratio
                if side == "buy" and fill > solvency_cap:
                    fill = solvency_cap
                    fill_exec = fill
                if fill <= 1e-12:
                    blocked.append(
                        {
                            "date": dates[i],
                            "side": side,
                            "reason": "成交量参与率上限，委托未成交",
                            "price": round(raw_exec_raw, 4),
                        }
                    )
                else:
                    equity_now = equity_for_cap
                    desired_units = (
                        fill * equity_now * initial_capital / raw_exec_raw
                        if raw_exec_raw else 0.0
                    )
                    if side == "buy":
                        fee_factor = 1 - fee * fill_exec
                        log_equity += math.log1p(-fee * fill_exec)
                        w_exec = fill_exec / fee_factor
                        before, after = exec_price, raw_exec
                        log_equity += _log_growth(w_exec, _log_ratio(before, after))
                    else:
                        # Sell proceeds become cash, not a re-marked position:
                        # equity after the sale is the unsold position at raw
                        # plus cash plus net proceeds.
                        post_equity = 1 - fill + fill_exec * (1 - fee)
                        log_equity += math.log(post_equity) if post_equity > 0 else -745.0
                        fee_factor = 1.0
                        w_exec = 0.0
                    if side == "buy":
                        filled_units = fill_exec * equity_now * initial_capital / exec_price
                        if held > 0 and entry_price and trade_units > 0:
                            entry_price = (
                                entry_price * trade_units + exec_price * filled_units
                            ) / (trade_units + filled_units)
                            trade_units += filled_units
                        else:
                            entry_date, entry_price = dates[i], exec_price
                            trade_units = filled_units
                        position_value = held + fill * ratio
                        cash_value = 1 - held - fill - fee * fill
                        held = (
                            position_value / (position_value + cash_value)
                            if position_value + cash_value > 0
                            else 0.0
                        )
                        entry_weight_sum = min(1.0, entry_weight_sum + fill)
                    else:
                        sold_units = fill_exec * equity_now * initial_capital / exec_price
                        exit_units += sold_units
                        exit_proceeds += sold_units * exec_price
                        position_value = max(0.0, held - fill)
                        cash_value = 1 - held + fill_exec - fee * fill_exec
                        held = (
                            position_value / (position_value + cash_value)
                            if position_value > 0 and position_value + cash_value > 0
                            else 0.0
                        )
                        if held <= 1e-12:
                            avg_exit = (
                                exit_proceeds / exit_units
                                if exit_units > 0
                                else exec_price
                            )
                            close_trade(dates[i], avg_exit, open_trade=False)
                            entry_date = entry_price = None
                            entry_weight_sum = 0.0
                            trade_units = exit_units = exit_proceeds = 0.0
                            held = 0.0
                    traded_here = True
                    if rebalance == "none":
                        remaining_pct = trade_notional(held, target_h)
                        remaining_units = (
                            max(0.0, remaining_pct * equity_now * initial_capital / raw_exec_raw)
                            if raw_exec_raw else 0.0
                        )
                        if cap_binding and remaining_units > 1.0:
                            order_side, order_units = side, remaining_units
                            partial_fills.append(
                                {
                                    "date": dates[i],
                                    "side": side,
                                    "filled_pct": round(fill * 100, 4),
                                    "filled_units": round(fill_exec * equity_now * initial_capital / exec_price, 2),
                                    "volume_pct": (
                                        round((fill_exec * equity_now * initial_capital / exec_price) / volumes[i] * 100, 4)
                                        if volumes[i] else None
                                    ),
                                    "remaining_pct": round(remaining_units * raw_exec_raw / (equity_now * initial_capital) * 100, 4) if equity_now else None,
                                    "window_end_unfilled": i == n - 1,
                                }
                            )
                        else:
                            if carried_order and traded_here and cap_binding:
                                partial_fills.append(
                                    {
                                        "date": dates[i],
                                        "side": side,
                                        "filled_pct": round(fill * 100, 4),
                                        "filled_units": round(fill_exec * equity_now * initial_capital / exec_price, 2),
                                        "volume_pct": (
                                            round((fill_exec * equity_now * initial_capital / exec_price) / volumes[i] * 100, 4)
                                            if volumes[i] else None
                                        ),
                                        "remaining_pct": 0.0,
                                        "carried_completion": True,
                                    }
                                )
                            order_side, order_units = "", 0.0
                    else:
                        remaining_pct = trade_notional(held, target_h)
                        if cap_binding and remaining_pct > 1e-9:
                            partial_fills.append(
                                {
                                    "date": dates[i],
                                    "side": side,
                                    "filled_pct": round(fill * 100, 4),
                                    "filled_units": round(fill_exec * equity_now * initial_capital / exec_price, 2),
                                    "volume_pct": (
                                        round((fill_exec * equity_now * initial_capital / exec_price) / volumes[i] * 100, 4)
                                        if volumes[i] else None
                                    ),
                                    "remaining_pct": round(remaining_pct * 100, 4),
                                    "window_end_unfilled": i == n - 1,
                                }
                            )

        # After the trade: open -> close belongs to the new position.
        if intraday_exec and held > 0:
            held = grow(held, _log_ratio(raw_exec, closes[i]))

        if execution == "next_close":
            day_held = held_before_day
        else:
            # Open/VWAP trades happen at the start of the day; exposure for
            # that day is the post-trade weight, not the previous close.
            day_held = held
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
        if open_position is not None:
            open_position["weight_pct"] = round(held * 100, 2)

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
    benchmark_start = (
        vwaps[0] if execution == "next_vwap"
        else opens[0] if execution == "next_open"
        else closes[0]
    ) or closes[0]
    benchmark = expm1_or_none(_log_ratio(benchmark_start, closes[-1]))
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
        f"每次仓位变化按成交名义金额收取 {fee_bps} bps 手续费（现金支出，满仓最多投入 1/(1+费率)）+ {slippage_bps} bps 滑点 + {impact_bps} bps 冲击成本",
        f"单日成交量参与率上限 {max_participation_pct:g}%（按成交股数/当日成交量，初始资金 {initial_capital:g} 元折算股数）；超限部分按日顺延，见 partial_fills；复权价与原始价在窗口内偏离时，filled_units/volume_pct 是真实股数口径，filled_pct 是复权权重口径",
        (
            f"按涨跌停幅度 {limit_pct * 100:.0f}% 检查封板（{limit_policy}）；封板日不成交并顺延"
            + (
                "；主板 2026-07-06 前封板且涨跌幅约 5% 时按历史 ST 5% 档保守处理"
                if infer_historical_st else ""
            )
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


def parameter_sweep(
    rows: list[dict[str, Any]],
    fast_values: list[int],
    slow_values: list[int],
    **params: Any,
) -> dict[str, Any]:
    """Run ma_cross over a (fast, slow) grid and report plateau robustness.

    This is a robustness view, not a new strategy: every cell is the same
    engine and the same data window. A single best cell is not evidence.
    """
    grid: list[dict[str, Any]] = []
    for fast in fast_values:
        for slow in slow_values:
            if fast >= slow:
                continue
            try:
                result = run_backtest(
                    rows, strategy="ma_cross", fast=fast, slow=slow, **params
                )
            except ValueError as exc:
                grid.append({"fast": fast, "slow": slow, "error": str(exc)})
                continue
            metrics = result["metrics"]
            grid.append(
                {
                    "fast": fast,
                    "slow": slow,
                    "total_return_pct": metrics.get("total_return_pct"),
                    "max_drawdown_pct": metrics.get("max_drawdown_pct"),
                    "sharpe": metrics.get("sharpe"),
                    "trades": metrics.get("trades"),
                }
            )
    valid = [
        item for item in grid
        if isinstance(item.get("total_return_pct"), (int, float))
    ]
    if not valid:
        raise ValueError("parameter sweep produced no valid cells")
    best = max(valid, key=lambda item: item["total_return_pct"])
    fast_axis = sorted(set(fast_values))
    slow_axis = sorted(set(slow_values))
    fast_neighbors = {
        fast_axis[j] for j in (
            fast_axis.index(best["fast"]) - 1,
            fast_axis.index(best["fast"]),
            fast_axis.index(best["fast"]) + 1,
        ) if 0 <= j < len(fast_axis)
    }
    slow_neighbors = {
        slow_axis[j] for j in (
            slow_axis.index(best["slow"]) - 1,
            slow_axis.index(best["slow"]),
            slow_axis.index(best["slow"]) + 1,
        ) if 0 <= j < len(slow_axis)
    }
    neighbors = [
        item for item in valid
        if item["fast"] in fast_neighbors and item["slow"] in slow_neighbors
    ]
    positives = sum(1 for item in valid if item["total_return_pct"] > 0)
    near_best = sum(
        1 for item in valid
        if item["total_return_pct"] >= best["total_return_pct"] - 5.0
    )
    return {
        "grid": grid,
        "cells": len(grid),
        "valid_cells": len(valid),
        "best": best,
        "best_neighbors": neighbors,
        "neighbor_median_return_pct": (
            round(
                sorted(item["total_return_pct"] for item in neighbors)[
                    len(neighbors) // 2
                ],
                4,
            )
            if neighbors
            else None
        ),
        "positive_cell_share": round(positives / len(valid), 4),
        "near_best_share": round(near_best / len(valid), 4),
        "note": (
            "参数平原用于观察稳定性，不是选参证明；单点最优可能来自噪声，"
            "需结合邻域、样本长度与成本假设。"
        ),
    }
