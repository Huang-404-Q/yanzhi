"""Equal-weight momentum rotation over a fixed universe.

This is a portfolio simulator, separate from the single-name decision review.
It is deliberately simple: monthly/weekly close signals, next-close execution,
equal weights, optional defensive asset or cash, turnover costs, no shorting.
"""

from __future__ import annotations

import math
from typing import Any

def _pct(value: float | None) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value * 100, 4)


def _month_key(date: str) -> str:
    return date[:7]


def _week_key(date: str) -> str:
    from datetime import date as _date

    try:
        return _date.fromisoformat(date).strftime("%G-W%V")
    except ValueError:
        return date


def _drawdown(curve: list[dict[str, Any]]) -> float:
    peak = 0.0
    worst = 0.0
    for point in curve:
        value = point["value"]
        peak = max(peak, value)
        if peak:
            worst = min(worst, value / peak - 1)
    return worst


def _metrics(curve: list[dict[str, Any]], label: str) -> dict[str, Any]:
    if not curve:
        return {}
    total = curve[-1]["value"] / curve[0]["value"] - 1
    days = max(1, len(curve) - 1)
    cagr = (1 + total) ** (252 / days) - 1 if total > -1 else None
    if cagr is not None and not math.isfinite(cagr):
        cagr = None
    logs = [
        math.log(curve[i]["value"] / curve[i - 1]["value"])
        for i in range(1, len(curve))
        if curve[i]["value"] > 0 and curve[i - 1]["value"] > 0
    ]
    sharpe = None
    if len(logs) >= 2:
        mean = sum(logs) / len(logs)
        var = sum((x - mean) ** 2 for x in logs) / len(logs)
        if var > 1e-18:
            sharpe = mean / math.sqrt(var) * math.sqrt(252)
    return {
        "label": label,
        "total_return_pct": _pct(total),
        "cagr_pct": _pct(cagr) if cagr is not None else None,
        "max_drawdown_pct": _pct(_drawdown(curve)),
        "sharpe": round(sharpe, 4) if sharpe is not None and math.isfinite(sharpe) else None,
    }


def run_rotation(
    prices: dict[str, dict[str, float]],
    *,
    lookback: int = 20,
    top_n: int = 2,
    rebalance: str = "monthly",
    defensive: str = "",
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    buffer: float = 0.0,
    max_weight: float = 1.0,
) -> dict[str, Any]:
    """Simulate a fixed-universe rotation on aligned closing prices.

    `prices[symbol][date]` must contain the same aligned date grid (the server
    builds the intersection); `defensive` is only a fallback asset.
    """
    if rebalance not in {"weekly", "monthly"}:
        raise ValueError("rebalance must be weekly or monthly")
    if lookback < 1:
        raise ValueError("lookback must be >= 1")
    if top_n < 1:
        raise ValueError("top_n must be >= 1")
    symbols = [s for s in prices if s != defensive]
    if not symbols:
        raise ValueError("rotation needs at least one risky symbol")
    date_sets = [set(prices[s]) for s in prices]
    dates = sorted(set.intersection(*date_sets)) if date_sets else []
    if len(dates) <= lookback + 2:
        raise ValueError("aligned history is too short for the lookback")
    fee = fee_bps / 10_000
    slip = slippage_bps / 10_000

    key_fn = _month_key if rebalance == "monthly" else _week_key
    buckets: dict[str, str] = {}
    for date in dates:
        buckets[key_fn(date)] = date
    signal_dates = set(buckets.values())

    holdings: dict[str, float] = {}
    cash = 1.0
    pending: dict[str, float] | None = None
    pending_signal = ""
    equity: list[dict[str, Any]] = []
    rebalances: list[dict[str, Any]] = []
    turnover_sum = 0.0
    rebalance_count = 0

    def value_at(date: str) -> float:
        return cash + sum(
            units * prices[symbol][date] for symbol, units in holdings.items()
        )

    for index, date in enumerate(dates):
        # Execute the previous close's signal at today's close.
        if pending is not None and index:
            current = value_at(date)
            current_values = {
                symbol: units * prices[symbol][date]
                for symbol, units in holdings.items()
            }
            current_weights = {
                symbol: current_values.get(symbol, 0.0) / current
                for symbol in set(pending) | set(holdings)
            }
            target_weights = dict(pending)
            target_cash = max(0.0, 1.0 - sum(target_weights.values()))
            current_cash = max(0.0, 1.0 - sum(current_weights.values()))
            turnover = 0.5 * (
                sum(
                    abs(target_weights.get(symbol, 0.0) - current_weights.get(symbol, 0.0))
                    for symbol in set(target_weights) | set(current_weights)
                )
                + abs(target_cash - current_cash)
            )
            cost = turnover * (fee + slip)
            post = current * (1 - cost)
            holdings = {}
            for symbol, weight in pending.items():
                if weight <= 0 or post <= 0:
                    continue
                price = prices[symbol][date]
                if price > 0:
                    holdings[symbol] = weight * post / price
            invested = sum(
                units * prices[symbol][date] for symbol, units in holdings.items()
            )
            cash = post - invested
            turnover_sum += turnover
            rebalance_count += 1
            rebalances.append(
                {
                    "signal_date": pending_signal,
                    "execute_date": date,
                    "turnover_pct": round(turnover * 100, 4),
                    "cost_pct": round(cost * 100, 4),
                    "holdings": {
                        symbol: round(weight * 100, 4)
                        for symbol, weight in pending.items()
                        if weight > 0
                    },
                }
            )
            pending = None
            pending_signal = ""

        # Signal at this close; executed at the next common close.
        if date in signal_dates and index + 1 < len(dates) and index >= lookback:
            scores: dict[str, float] = {}
            for symbol in symbols:
                past = prices[symbol].get(dates[index - lookback])
                now = prices[symbol].get(date)
                if past and now and past > 0:
                    scores[symbol] = now / past - 1
            ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
            selected = [
                symbol for symbol, score in ranked[:top_n] if score > buffer
            ]
            if selected:
                weight = min(1.0 / len(selected), max_weight)
                target = {symbol: weight for symbol in selected}
            elif defensive and defensive in prices and date in prices[defensive]:
                target = {defensive: min(1.0, max_weight)}
            else:
                target = {}
            pending = dict(target)
            pending_signal = date

        equity.append({"date": date, "value": round(value_at(date), 8)})

    # Benchmark: equal-weight buy and hold of the risky universe.
    bench_units = {
        symbol: 1.0 / len(symbols) / prices[symbol][dates[0]]
        for symbol in symbols
    }
    bench_curve = [
        {
            "date": date,
            "value": round(
                sum(units * prices[symbol][date] for symbol, units in bench_units.items()),
                8,
            ),
        }
        for date in dates
    ]

    return {
        "symbols": symbols,
        "defensive": defensive,
        "aligned_dates": len(dates),
        "start": dates[0],
        "end": dates[-1],
        "metrics": _metrics(equity, "rotation"),
        "benchmark": _metrics(bench_curve, "equal_weight_buy_hold"),
        "equity_curve": equity,
        "benchmark_curve": bench_curve,
        "rebalances": rebalances[-100:],
        "rebalance_count": rebalance_count,
        "avg_turnover_pct": round(
            (turnover_sum / rebalance_count * 100) if rebalance_count else 0.0, 4
        ),
        "assumptions": [
            "信号在周/月最后一个共同交易日的收盘计算，下一共同交易日收盘成交",
            f"按 {lookback} 日动量排序，取前 {top_n} 等权；绝对动量 <= {buffer:.2%} 时空仓或用防守资产",
            f"换手按 0.5×Σ|目标-当前| 计，成本 {fee_bps:g} bps 手续费 + {slippage_bps:g} bps 滑点，现金收益 0",
            "只使用共同交易日；缺失日不插值、不带入未来数据，不做空",
        ],
    }
