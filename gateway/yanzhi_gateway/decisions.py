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
        try:
            analysis_day = date.fromisoformat(str(row["analysis_date"]))
        except ValueError as exc:
            raise ValueError("analysis_date must be YYYY-MM-DD") from exc
        from .provenance import CST

        if analysis_day > datetime.now(CST).date():
            raise ValueError("analysis_date cannot be in the future")
        horizon = int(row.get("horizon_days") or 0)
        if not 1 <= horizon <= 250:
            raise ValueError("horizon_days must be 1–250")
        for name in ("entry_price", "stop_loss", "target_price"):
            value = row.get(name)
            if value is not None:
                number = _finite(value)
                if number is None or number <= 0:
                    raise ValueError(f"{name} must be a positive finite number")
        stop = _finite(row.get("stop_loss"))
        target = _finite(row.get("target_price"))
        if action in {"buy", "add"} and stop and target and stop >= target:
            raise ValueError("for a long decision, stop_loss must be below target_price")
        if action in {"sell", "reduce", "avoid"} and stop and target and stop <= target:
            raise ValueError("for a short decision, stop_loss must be above target_price")
        confidence = row.get("confidence")
        if confidence is not None:
            confidence = float(confidence)
            if not 0 <= confidence <= 100:
                raise ValueError("confidence must be 0–100")
        values = {
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "symbol": str(row["symbol"]),
            "analysis_date": analysis_day.isoformat(),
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
            existing = conn.execute(
                """
                SELECT id, stop_loss, target_price FROM decisions
                WHERE symbol=? AND analysis_date=? AND action=? AND horizon_days=? AND run_id=?
                """,
                (
                    values["symbol"], values["analysis_date"], values["action"],
                    values["horizon_days"], values["run_id"],
                ),
            ).fetchone()
            merged_stop = values["stop_loss"] if values["stop_loss"] is not None else (
                existing[1] if existing else None
            )
            merged_target = values["target_price"] if values["target_price"] is not None else (
                existing[2] if existing else None
            )
            if action in {"buy", "add"} and merged_stop and merged_target and merged_stop >= merged_target:
                raise ValueError("for a long decision, stop_loss must be below target_price")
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
            if existing is not None:
                # A re-recording may add stop/target/confidence that the first
                # call omitted; fill blanks instead of discarding them.
                conn.execute(
                    """
                    UPDATE decisions SET
                        confidence=COALESCE(confidence, ?),
                        entry_price=COALESCE(entry_price, ?),
                        stop_loss=COALESCE(stop_loss, ?),
                        target_price=COALESCE(target_price, ?),
                        note=CASE WHEN note='' THEN ? ELSE note END,
                        data_digest=CASE WHEN data_digest='' THEN ? ELSE data_digest END
                    WHERE id=?
                    """,
                    (
                        values["confidence"], values["entry_price"],
                        values["stop_loss"], values["target_price"],
                        values["note"], values["data_digest"], existing[0],
                    ),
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
        result = dict(zip(columns, row))
        result["deduplicated"] = existing is not None
        return result

    def list(
        self, symbol: str = "", limit: int = 500, before: str = ""
    ) -> list[dict[str, Any]]:
        # Newest first among *eligible* rows: a limit must never silently drop
        # the most recent judgement or let today's not-yet-due rows consume it.
        with self._conn() as conn:
            where, params = [], []
            if symbol:
                where.append("symbol=?")
                params.append(symbol)
            if before:
                where.append("analysis_date <= ?")
                params.append(before)
            clause = f" WHERE {' AND '.join(where)}" if where else ""
            rows = conn.execute(
                "SELECT * FROM decisions" + clause
                + " ORDER BY analysis_date DESC, id DESC LIMIT ?",
                (*params, int(limit)),
            ).fetchall()
            columns = [item[0] for item in conn.execute("SELECT * FROM decisions LIMIT 0").description]
        return [dict(zip(columns, row)) for row in rows]

    def count(self, symbol: str = "", before: str = "") -> int:
        with self._conn() as conn:
            where, params = [], []
            if symbol:
                where.append("symbol=?")
                params.append(symbol)
            if before:
                where.append("analysis_date <= ?")
                params.append(before)
            clause = f" WHERE {' AND '.join(where)}" if where else ""
            return int(
                conn.execute("SELECT COUNT(*) FROM decisions" + clause, tuple(params)).fetchone()[0]
            )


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
    limit_pct: float | None = None,
    limit_pct_before: float | None = None,
    limit_change_date: str = "",
    suspended_days: list[str] | None = None,
) -> dict[str, Any]:
    """Score one decision against forward bars. No annualisation, no Sharpe."""
    action = str(decision.get("action") or "").lower()
    direction = DIRECTION.get(action, 0)
    analysis_date = str(decision.get("analysis_date") or "")
    decision_horizon = int(decision.get("horizon_days") or 0)
    horizon = int(window_days or decision_horizon)
    result: dict[str, Any] = {
        "decision": decision,
        "action": action,
        "direction": direction,
        "eval_status": "unable",
        "window_days": horizon,
        "decision_horizon_days": decision_horizon,
        "window_overridden": bool(window_days and window_days != decision_horizon),
    }
    if horizon <= 0:
        result["unable_reason"] = "invalid_horizon"
        return result
    ordered = sorted(bars, key=lambda item: str(item.get("date") or ""))
    prev_close = {}
    last_close = None
    for item in ordered:
        close = _finite(item.get("raw_close")) or _finite(item.get("close"))
        if close is not None:
            prev_close[str(item.get("date"))] = last_close
            last_close = close

    def blocked(bar: dict, side: str) -> bool:
        """A sealed limit day blocks the side that would have to queue."""
        if not limit_pct or side not in {"buy", "sell"}:
            return False
        high = _finite(bar.get("raw_high")) or _finite(bar.get("high"))
        low = _finite(bar.get("raw_low")) or _finite(bar.get("low"))
        close = _finite(bar.get("raw_close")) or _finite(bar.get("close"))
        prev = _finite(bar.get("ref_close")) or prev_close.get(str(bar.get("date")))
        if high is None or low is None or close is None or prev is None:
            return False
        if abs(high - low) > 0.005:
            return False
        band = (
            limit_pct_before
            if limit_pct_before is not None
            and limit_change_date
            and str(bar.get("date")) < limit_change_date
            else limit_pct
        )
        if abs(high - low) <= 0.005 and abs(band - 0.10) < 1e-12:
            move = close / prev - 1
            if 0.045 <= abs(move) <= 0.055 and str(bar.get("date")) < "2026-07-06":
                band = 0.05
        if side == "buy":
            return close >= prev * (1 + band) - 0.005
        return close <= prev * (1 - band) + 0.005

    def halted(bar: dict) -> bool:
        volume = _finite(bar.get("volume"))
        return volume is not None and volume <= 0

    all_dates = [str(b.get("date") or "") for b in bars if b.get("date")]
    if all_dates and analysis_date < min(all_dates):
        result["eval_status"] = "unable"
        result["unable_reason"] = "history_out_of_window: 判断日早于可取历史窗口"
        return result
    forward = [b for b in bars if str(b.get("date") or "") > analysis_date]
    forward = [b for b in forward if _finite(b.get("close")) and not halted(b)]
    entry_side = "buy" if direction > 0 else "sell" if direction < 0 else ""
    entry_idx = 0
    while entry_idx < len(forward):
        bar = forward[entry_idx]
        if halted(bar) or blocked(bar, entry_side):
            entry_idx += 1
            continue
        break
    if len(forward) - entry_idx < horizon + 1:
        result["eval_status"] = "insufficient_data"
        result["unable_reason"] = f"需要 {horizon + 1} 根可成交收盘，实得 {max(0, len(forward) - entry_idx)}"
        result["entry_delay_bars"] = entry_idx
        return result

    entry_bar = forward[entry_idx]
    window = forward[entry_idx + 1 : entry_idx + 1 + horizon]
    entry = float(entry_bar["close"])
    exit_delay_bars = 0
    exit_bar = window[-1]
    exit_side = "sell" if direction > 0 else "buy" if direction < 0 else ""
    exit_blocked_unresolved = False
    if blocked(exit_bar, exit_side):
        exit_pos = entry_idx + horizon
        found_exit = False
        for pos in range(exit_pos + 1, min(len(forward), exit_pos + 11)):
            if not halted(forward[pos]) and not blocked(forward[pos], exit_side):
                exit_bar = forward[pos]
                window = forward[entry_idx + 1 : pos + 1]
                exit_delay_bars = pos - exit_pos
                found_exit = True
                break
        if not found_exit:
            exit_blocked_unresolved = True
    if exit_blocked_unresolved:
        result["eval_status"] = "unable"
        result["unable_reason"] = "exit_locked_unresolved: 出场日封板且随后 10 根无可成交价"
        result["entry_delay_bars"] = entry_idx
        result["exit_delay_bars"] = 0
        return result
    exit_price = float(exit_bar["close"])
    stock_return = exit_price / entry - 1
    entry_date = str(entry_bar.get("date"))
    exit_date = str(exit_bar.get("date"))

    bench_return = None
    benchmark_missing = ""
    if benchmark:
        by_date = {str(item.get("date")): item for item in benchmark if _finite(item.get("close"))}
        start, end = by_date.get(entry_date), by_date.get(exit_date)
        if start and end:
            bench_return = float(end["close"]) / float(start["close"]) - 1
        else:
            benchmark_missing = "基准缺少入场或出场交易日"
    else:
        benchmark_missing = "基准不可用"
    alpha = stock_return - bench_return if bench_return is not None else None

    highs = [float(b["high"]) for b in window if _finite(b.get("high"))]
    lows = [float(b["low"]) for b in window if _finite(b.get("low"))]
    max_high = max(highs) if highs else None
    min_low = min(lows) if lows else None
    adverse = None
    if direction > 0 and min_low is not None:
        adverse = min(0.0, min_low / entry - 1)
    elif direction < 0 and max_high is not None:
        adverse = max(0.0, max_high / entry - 1)

    raw_entry = _finite(entry_bar.get("raw_close")) or entry
    raw_highs = [float(b["raw_high"]) for b in window if _finite(b.get("raw_high"))]
    raw_lows = [float(b["raw_low"]) for b in window if _finite(b.get("raw_low"))]
    raw_max_high = max(raw_highs) if raw_highs else max_high
    raw_min_low = min(raw_lows) if raw_lows else min_low
    band = neutral_band_pct / 100
    if abs(stock_return) <= band:
        outcome = "neutral"
        direction_correct = None
    elif stock_return > 0:
        outcome = "up"
        direction_correct = True if direction > 0 else False if direction < 0 else None
    else:
        outcome = "down"
        direction_correct = True if direction < 0 else False if direction > 0 else None

    directional_alpha = alpha * direction if direction and alpha is not None else None
    alpha_correct = None
    if directional_alpha is not None:
        alpha_correct = (
            None if abs(directional_alpha) <= band else directional_alpha > 0
        )

    stop_loss = _finite(decision.get("stop_loss"))
    target_price = _finite(decision.get("target_price"))
    stop_target_invalid = bool(
        stop_loss and target_price and (
            (direction > 0 and stop_loss >= target_price)
            or (direction < 0 and stop_loss <= target_price)
        )
    )
    if stop_loss or target_price:
        already_crossed = bool(
            (direction > 0 and (
                (stop_loss and stop_loss >= raw_entry)
                or (target_price and target_price <= raw_entry)
            ))
            or (direction < 0 and (
                (stop_loss and stop_loss <= raw_entry)
                or (target_price and target_price >= raw_entry)
            ))
        )
        if already_crossed:
            stop_target_invalid = True
    if stop_target_invalid:
        stop_loss = target_price = None
    factor = entry / raw_entry if raw_entry else 1.0
    stop_ref = stop_loss * factor if stop_loss else None
    target_ref = target_price * factor if target_price else None
    if direction > 0:
        stop_hit = bool(stop_ref and min_low is not None and min_low <= stop_ref)
        target_hit = bool(target_ref and max_high is not None and max_high >= target_ref)
    elif direction < 0:
        stop_hit = bool(stop_ref and max_high is not None and max_high >= stop_ref)
        target_hit = bool(target_ref and min_low is not None and min_low <= target_ref)
    else:
        stop_hit = target_hit = False
    first_hit = ""
    simulated_return = None
    if direction:
        first_date, first_kind = "", ""
        for bar in window:
            low = _finite(bar.get("low"))
            high = _finite(bar.get("high"))
            if direction > 0:
                hit_stop = bool(stop_ref and low is not None and low <= stop_ref)
                hit_target = bool(target_ref and high is not None and high >= target_ref)
            else:
                hit_stop = bool(stop_ref and high is not None and high >= stop_ref)
                hit_target = bool(target_ref and low is not None and low <= target_ref)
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
        if first_kind == "stop" and stop_ref:
            simulated_return = stop_ref / entry - 1
        elif first_kind == "target" and target_ref:
            simulated_return = target_ref / entry - 1
        elif first_kind == "ambiguous" and stop_ref:
            simulated_return = stop_ref / entry - 1
        else:
            simulated_return = stock_return if direction > 0 else -stock_return
        if direction < 0 and first_kind in {"stop", "target", "ambiguous"}:
            simulated_return = -simulated_return

    result.update(
        {
            "eval_status": "completed",
            "entry_date": entry_date,
            "entry_price": round(raw_entry, 4),
            "entry_price_adjusted": round(entry, 4),
            "entry_price_basis": "raw" if _finite(entry_bar.get("raw_close")) else "adjusted",
            "exit_date": exit_date,
            "exit_price": round(
                _finite(exit_bar.get("raw_close")) or exit_price, 4
            ),
            "exit_price_adjusted": round(exit_price, 4),
            "stock_return_pct": _pct(stock_return),
            "benchmark_return_pct": _pct(bench_return),
            "alpha_pct": _pct(alpha),
            "directional_alpha_pct": _pct(directional_alpha),
            "alpha_unavailable_reason": benchmark_missing,
            "outcome": outcome,
            "direction_correct": direction_correct,
            "alpha_correct": alpha_correct,
            "max_high": max_high,
            "min_low": min_low,
            "max_adverse_excursion_pct": _pct(adverse),
            "stop_loss": stop_loss,
            "target_price": target_price,
            "stop_loss_adjusted": (
                round(stop_ref, 4) if stop_ref is not None else None
            ),
            "target_price_adjusted": (
                round(target_ref, 4) if target_ref is not None else None
            ),
            "stop_target_invalid": stop_target_invalid,
            "stop_target_invalid_reason": (
                "stop/target 在入场前已越过或顺序不合法" if stop_target_invalid else ""
            ),
            "hit_stop_loss": stop_hit,
            "hit_take_profit": target_hit,
            "first_hit": first_hit,
            "simulated_return_pct": _pct(simulated_return),
            "entry_delay_bars": entry_idx,
            "exit_delay_bars": exit_delay_bars,
            "effective_window_days": len(window),
            "suspended_days_in_window": sorted(
                day for day in (suspended_days or [])
                if entry_date <= str(day) <= exit_date
            ),
            "horizon_compressed_by_suspension": bool(
                any(entry_date <= str(day) <= exit_date for day in (suspended_days or []))
            ),
            "engine": "decision-eval-v1",
        }
    )
    return result


def summarize(results: Iterable[dict[str, Any]], min_sample: int = 20) -> dict[str, Any]:
    rows = [item for item in results if item.get("eval_status") == "completed"]
    directional = [item for item in rows if item.get("direction")]
    # A neutral outcome inside the band has no directional verdict; counting it
    # in the denominator would silently mark it wrong.
    evaluable = [item for item in directional if item.get("direction_correct") is not None]
    correct = [item for item in evaluable if item.get("direction_correct") is True]
    alpha_rows = [item for item in rows if item.get("alpha_pct") is not None]
    directional_alpha_rows = [
        item for item in rows if item.get("directional_alpha_pct") is not None
    ]
    by_action: dict[str, dict[str, Any]] = {}
    for action in ACTIONS:
        group = [item for item in rows if item.get("action") == action]
        if not group:
            continue
        group_dir = [item for item in group if item.get("direction")]
        group_evaluable = [
            item for item in group_dir if item.get("direction_correct") is not None
        ]
        group_correct = [
            item for item in group_evaluable if item.get("direction_correct") is True
        ]
        alphas = [item["alpha_pct"] for item in group if item.get("alpha_pct") is not None]
        dir_alphas = [
            item["directional_alpha_pct"]
            for item in group
            if item.get("directional_alpha_pct") is not None
        ]
        by_action[action] = {
            "count": len(group),
            "directional": len(group_dir),
            "directional_evaluable": len(group_evaluable),
            "direction_accuracy": (
                round(len(group_correct) / len(group_evaluable), 4)
                if group_evaluable
                else None
            ),
            "avg_alpha_pct": round(sum(alphas) / len(alphas), 4) if alphas else None,
            "avg_directional_alpha_pct": (
                round(sum(dir_alphas) / len(dir_alphas), 4) if dir_alphas else None
            ),
        }
    return {
        "total": len(results),
        "completed": len(rows),
        "directional": len(directional),
        "directional_evaluable": len(evaluable),
        "directional_neutral": len(directional) - len(evaluable),
        "direction_accuracy": round(len(correct) / len(evaluable), 4) if evaluable else None,
        "avg_alpha_pct": round(sum(item["alpha_pct"] for item in alpha_rows) / len(alpha_rows), 4)
        if alpha_rows
        else None,
        "avg_directional_alpha_pct": (
            round(
                sum(item["directional_alpha_pct"] for item in directional_alpha_rows)
                / len(directional_alpha_rows),
                4,
            )
            if directional_alpha_rows
            else None
        ),
        "sample_is_meaningful": len(rows) >= min_sample,
        "direction_sample_is_meaningful": len(evaluable) >= min_sample,
        "min_meaningful_sample": min_sample,
        "by_action": by_action,
        "note": "决策质量统计，不是组合回测；不计算年化/夏普，持有窗口可能重叠。",
    }
