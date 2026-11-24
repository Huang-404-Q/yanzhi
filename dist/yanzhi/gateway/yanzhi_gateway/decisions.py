"""Advice/decision outcome evaluation, separate from strategy simulation.

A logged decision is scored against the first close after the decision date and
the following N trading days. This is decision quality (direction, alpha versus
CSI 300, adverse excursion), not a portfolio backtest: no equity curve, Sharpe
or annualisation. That distinction mirrors TradingAgents' backtest and the
A-share fork's performance ledger.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

ACTIONS = ("buy", "add", "hold", "reduce", "sell", "watch", "avoid")
DIRECTION = {"buy": 1, "add": 1, "sell": -1, "reduce": -1, "avoid": -1, "hold": 0, "watch": 0}
NEUTRAL_BAND_PCT = 2.0


def decisions_path() -> Path:
    env = os.environ.get("YANZHI_DECISIONS")
    return Path(env) if env else Path.home() / ".yanzhi" / "decisions.db"


class DecisionStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or decisions_path())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    analysis_date TEXT NOT NULL,
                    action TEXT NOT NULL,
                    horizon_days INTEGER NOT NULL,
                    confidence REAL,
                    entry_price REAL,
                    stop_loss REAL,
                    target_price REAL,
                    note TEXT NOT NULL DEFAULT '',
                    run_id TEXT NOT NULL DEFAULT '',
                    data_digest TEXT NOT NULL DEFAULT '',
                    UNIQUE(symbol, analysis_date, action, horizon_days, run_id)
                )
                """
            )

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def record(self, **row: Any) -> dict[str, Any]:
        required = ("symbol", "analysis_date", "action", "horizon_days")
        missing = [key for key in required if row.get(key) in (None, "")]
        if missing:
            raise ValueError(f"missing decision fields: {', '.join(missing)}")
        action = str(row["action"]).lower()
        if action not in ACTIONS:
            raise ValueError(f"action must be one of {', '.join(ACTIONS)}")
        horizon = int(row.get("horizon_days") or 0)
        if not 1 <= horizon <= 250:
            raise ValueError("horizon_days must be 1–250")
        confidence = row.get("confidence")
        if confidence is not None:
            confidence = float(confidence)
            if not 0 <= confidence <= 100:
                raise ValueError("confidence must be 0–100")
        values = {
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "symbol": str(row["symbol"]),
            "analysis_date": str(row["analysis_date"]),
            "action": action,
            "horizon_days": horizon,
            "confidence": confidence,
            "entry_price": _finite(row.get("entry_price")),
            "stop_loss": _finite(row.get("stop_loss")),
            "target_price": _finite(row.get("target_price")),
            "note": str(row.get("note") or ""),
            "run_id": str(row.get("run_id") or ""),
            "data_digest": str(row.get("data_digest") or ""),
        }
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO decisions
                    (created_at, symbol, analysis_date, action, horizon_days,
                     confidence, entry_price, stop_loss, target_price, note, run_id, data_digest)
                VALUES (:created_at, :symbol, :analysis_date, :action, :horizon_days,
                        :confidence, :entry_price, :stop_loss, :target_price, :note, :run_id, :data_digest)
                """,
                values,
            )
            row = conn.execute(
                """
                SELECT * FROM decisions
                WHERE symbol=? AND analysis_date=? AND action=? AND horizon_days=? AND run_id=?
                """,
                (
                    values["symbol"],
                    values["analysis_date"],
                    values["action"],
                    values["horizon_days"],
                    values["run_id"],
                ),
            ).fetchone()
            columns = [item[0] for item in conn.execute("SELECT * FROM decisions LIMIT 0").description]
        return dict(zip(columns, row))

    def list(self, symbol: str = "", limit: int = 500) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if symbol:
                rows = conn.execute(
                    "SELECT * FROM decisions WHERE symbol=? ORDER BY analysis_date, id LIMIT ?",
                    (symbol, int(limit)),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM decisions ORDER BY analysis_date, id LIMIT ?", (int(limit),)
                ).fetchall()
            columns = [item[0] for item in conn.execute("SELECT * FROM decisions LIMIT 0").description]
        return [dict(zip(columns, row)) for row in rows]


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and number not in (float("inf"), float("-inf")) else None


def _pct(value: float | None) -> float | None:
    return None if value is None else round(value * 100, 4)


def evaluate_decision(
    decision: dict[str, Any],
    bars: list[dict[str, Any]],
    benchmark: list[dict[str, Any]] | None = None,
    *,
    window_days: int | None = None,
    neutral_band_pct: float = NEUTRAL_BAND_PCT,
) -> dict[str, Any]:
    """Score one decision against forward bars. No annualisation, no Sharpe."""
    action = str(decision.get("action") or "").lower()
    direction = DIRECTION.get(action, 0)
    analysis_date = str(decision.get("analysis_date") or "")
    horizon = int(window_days or decision.get("horizon_days") or 0)
    result: dict[str, Any] = {
        "decision": decision,
        "action": action,
        "direction": direction,
        "eval_status": "unable",
        "window_days": horizon,
    }
    if horizon <= 0:
        result["unable_reason"] = "invalid_horizon"
        return result
    forward = [b for b in bars if str(b.get("date") or "") > analysis_date]
    forward = [b for b in forward if _finite(b.get("close"))]
    if len(forward) < horizon + 1:
        result["eval_status"] = "insufficient_data"
        result["unable_reason"] = f"需要 {horizon + 1} 根收盘，实得 {len(forward)}"
        return result

    entry_bar = forward[0]
    window = forward[1 : horizon + 1]
    entry = float(entry_bar["close"])
    exit_bar = window[-1]
    exit_price = float(exit_bar["close"])
    stock_return = exit_price / entry - 1
    entry_date = str(entry_bar.get("date"))
    exit_date = str(exit_bar.get("date"))

    bench_return = None
    if benchmark:
        by_date = {str(item.get("date")): item for item in benchmark if _finite(item.get("close"))}
        start, end = by_date.get(entry_date), by_date.get(exit_date)
        if start and end:
            bench_return = float(end["close"]) / float(start["close"]) - 1
    alpha = stock_return - bench_return if bench_return is not None else None

    highs = [float(b["high"]) for b in window if _finite(b.get("high"))]
    lows = [float(b["low"]) for b in window if _finite(b.get("low"))]
    max_high = max(highs) if highs else None
    min_low = min(lows) if lows else None
    adverse = None
    if direction > 0 and min_low is not None:
        adverse = min_low / entry - 1
    elif direction < 0 and max_high is not None:
        adverse = max_high / entry - 1

    band = neutral_band_pct / 100
    if abs(stock_return) <= band:
        outcome = "neutral"
        direction_correct = None
    elif direction > 0:
        outcome = "up"
        direction_correct = True
    elif direction < 0:
        outcome = "down"
        direction_correct = True
    else:
        outcome = "not_down" if stock_return >= -band else "down"
        direction_correct = None

    alpha_correct = None
    if direction and alpha is not None:
        alpha_correct = alpha * direction > 0

    stop_loss = _finite(decision.get("stop_loss"))
    target_price = _finite(decision.get("target_price"))
    stop_hit = bool(direction > 0 and stop_loss and min_low is not None and min_low <= stop_loss)
    target_hit = bool(direction > 0 and target_price and max_high is not None and max_high >= target_price)
    first_hit = ""
    simulated_return = None
    if direction > 0:
        first_date, first_kind = "", ""
        for bar in window:
            low, high = _finite(bar.get("low")), _finite(bar.get("high"))
            hit_stop = stop_loss and low is not None and low <= stop_loss
            hit_target = target_price and high is not None and high >= target_price
            if hit_stop and hit_target:
                first_date, first_kind = str(bar.get("date")), "ambiguous"
                break
            if hit_stop:
                first_date, first_kind = str(bar.get("date")), "stop"
                break
            if hit_target:
                first_date, first_kind = str(bar.get("date")), "target"
                break
        first_hit = first_kind
        if first_kind == "stop" and stop_loss:
            simulated_return = stop_loss / entry - 1
        elif first_kind == "target" and target_price:
            simulated_return = target_price / entry - 1
        elif first_kind == "ambiguous" and stop_loss:
            simulated_return = stop_loss / entry - 1
        else:
            simulated_return = stock_return

    result.update(
        {
            "eval_status": "completed",
            "entry_date": entry_date,
            "entry_price": round(entry, 4),
            "exit_date": exit_date,
            "exit_price": round(exit_price, 4),
            "stock_return_pct": _pct(stock_return),
            "benchmark_return_pct": _pct(bench_return),
            "alpha_pct": _pct(alpha),
            "outcome": outcome,
            "direction_correct": direction_correct,
            "alpha_correct": alpha_correct,
            "max_high": max_high,
            "min_low": min_low,
            "max_adverse_excursion_pct": _pct(adverse),
            "stop_loss": stop_loss,
            "target_price": target_price,
            "hit_stop_loss": stop_hit,
            "hit_take_profit": target_hit,
            "first_hit": first_hit,
            "simulated_return_pct": _pct(simulated_return),
            "engine": "decision-eval-v1",
        }
    )
    return result


def summarize(results: Iterable[dict[str, Any]], min_sample: int = 20) -> dict[str, Any]:
    rows = [item for item in results if item.get("eval_status") == "completed"]
    directional = [item for item in rows if item.get("direction")]
    correct = [item for item in directional if item.get("direction_correct") is True]
    alpha_rows = [item for item in rows if item.get("alpha_pct") is not None]
    by_action: dict[str, dict[str, Any]] = {}
    for action in ACTIONS:
        group = [item for item in rows if item.get("action") == action]
        if not group:
            continue
        group_dir = [item for item in group if item.get("direction")]
        group_correct = [item for item in group_dir if item.get("direction_correct") is True]
        alphas = [item["alpha_pct"] for item in group if item.get("alpha_pct") is not None]
        by_action[action] = {
            "count": len(group),
            "direction_accuracy": round(len(group_correct) / len(group_dir), 4) if group_dir else None,
            "avg_alpha_pct": round(sum(alphas) / len(alphas), 4) if alphas else None,
        }
    return {
        "total": len(results),
        "completed": len(rows),
        "directional": len(directional),
        "direction_accuracy": round(len(correct) / len(directional), 4) if directional else None,
        "avg_alpha_pct": round(sum(item["alpha_pct"] for item in alpha_rows) / len(alpha_rows), 4)
        if alpha_rows
        else None,
        "sample_is_meaningful": len(rows) >= min_sample,
        "direction_sample_is_meaningful": len(directional) >= min_sample,
        "min_meaningful_sample": min_sample,
        "by_action": by_action,
        "note": "决策质量统计，不是组合回测；不计算年化/夏普，持有窗口可能重叠。",
    }
