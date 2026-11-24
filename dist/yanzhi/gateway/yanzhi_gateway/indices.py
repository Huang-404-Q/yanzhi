"""CSI 300 daily history used as the benchmark for decision evaluation."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any

from .provenance import CST

_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_TTL = 3600


def get_index_history(days: int = 500, as_of: str = "") -> tuple[list[dict[str, Any]], str]:
    """Return (bars, note) for CSI 300; empty bars and a note on failure."""
    key = f"{days}:{as_of}"
    cached = _CACHE.get(key)
    if cached and time.time() - cached[0] < _TTL:
        return cached[1], ""
    try:
        import akshare as ak

        end = datetime.strptime(as_of, "%Y-%m-%d") if as_of else datetime.now(CST)
        start = end - timedelta(days=max(days * 2, 60))
        try:
            # Sina first: it does not share Eastmoney's rate limit.
            frame = ak.index_zh_daily_sina(symbol="sh000300")
        except Exception:
            try:
                frame = ak.index_zh_daily_em(symbol="sh000300")
            except Exception:
                frame = ak.index_zh_hist_em(
                    symbol="000300", period="daily",
                    start_date=start.strftime("%Y%m%d"), end_date=end.strftime("%Y%m%d"),
                )
        if frame is None or frame.empty:
            return [], "沪深300 历史为空"
        bars = []
        for _, row in frame.iterrows():
            date_value = str(row.get("日期") or row.get("date") or "")[:10]
            close = row.get("收盘", row.get("close"))
            try:
                close = float(close)
            except (TypeError, ValueError):
                continue
            if date_value and close > 0:
                bars.append(
                    {
                        "date": date_value,
                        "close": close,
                        "high": _float(row.get("最高", row.get("high"))),
                        "low": _float(row.get("最低", row.get("low"))),
                    }
                )
        bars.sort(key=lambda item: item["date"])
        bars = bars[-days:]
        _CACHE[key] = (time.time(), bars)
        return bars, "" if bars else "沪深300 历史为空"
    except Exception as exc:
        return [], f"沪深300 基准不可用: {exc}"


def _float(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None
