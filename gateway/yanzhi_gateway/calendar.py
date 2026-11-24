"""A-share trading calendar with a local cache.

Missing sessions between two sources are invisible without a calendar: both can
omit the same holiday-adjacent day. The calendar is advisory — if it cannot be
loaded, history still works with an explicit `unavailable` status.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path


def calendar_path() -> Path:
    env = os.environ.get("YANZHI_CALENDAR")
    if env:
        return Path(env)
    return Path.home() / ".yanzhi" / "calendar.json"


class TradingCalendar:
    def __init__(self, path: str | Path | None = None, max_age_days: int = 7) -> None:
        self.path = Path(path or calendar_path())
        self.max_age_days = max_age_days
        self._dates: set[str] | None = None
        self.status = "unavailable"
        self.reason = ""

    def dates(self) -> set[str] | None:
        if self._dates is not None:
            return self._dates
        cached = self._read_cache()
        if cached is not None:
            self._dates, self.status = cached, "cached"
            return self._dates
        try:
            import akshare as ak

            fetch = getattr(ak, "calendar_trade_date_hist_sina", None) or getattr(
                ak, "tool_trade_date_hist_sina"
            )
            frame = fetch()
            values = {
                str(value)[:10]
                for value in frame["trade_date"].astype(str).tolist()
            }
            if not values:
                raise ValueError("empty calendar")
            self._dates, self.status = values, "fresh"
            self._write_cache(values)
        except Exception as exc:  # network/package/format problem
            bundled = self._read_bundled()
            if bundled is not None:
                self._dates, self.status = bundled, "bundled"
                self.reason = f"在线日历不可用，使用内置日历: {exc}"
            else:
                self.status = "unavailable"
                self.reason = f"交易日历不可用: {exc}"
        return self._dates

    def missing(self, start: str, end: str, present: set[str]) -> list[str]:
        dates = self.dates()
        if dates is None:
            return []
        return sorted(d for d in dates if start <= d <= end and d not in present)

    def _read_bundled(self) -> set[str] | None:
        path = Path(__file__).resolve().parent / "fixtures" / "trade_dates.json"
        try:
            blob = json.loads(path.read_text(encoding="utf-8"))
            dates = blob.get("dates")
            return {str(d) for d in dates} if dates else None
        except Exception:
            return None

    def missing(self, start: str, end: str, present: set[str]) -> list[str]:
        dates = self.dates()
        if dates is None:
            return []
        return sorted(d for d in dates if start <= d <= end and d not in present)

    def _read_cache(self) -> set[str] | None:
        try:
            blob = json.loads(self.path.read_text(encoding="utf-8"))
            fetched = datetime.fromisoformat(str(blob.get("fetched_at")))
            age = (datetime.now(fetched.tzinfo) - fetched).days
            if age > self.max_age_days:
                return None
            dates = blob.get("dates")
            return {str(d) for d in dates} if dates else None
        except Exception:
            return None

    def _write_cache(self, dates: set[str]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(
                    {
                        "fetched_at": datetime.now().astimezone().isoformat(),
                        "dates": sorted(dates),
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except Exception:
            pass
