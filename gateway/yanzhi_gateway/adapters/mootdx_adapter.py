"""mootdx (通达信 TCP) OHLCV fallback.

Deliberately narrow: mootdx serves raw daily bars. It cannot provide qfq/hfq,
so adjusted requests still use Eastmoney and only the raw reference is taken
from mootdx when Eastmoney's raw endpoint is unavailable.
"""

from __future__ import annotations

from datetime import datetime

from ..provenance import CST
from ..utils import clean_text, resolve_symbol, to_number
from .base import AdapterError, AdapterResult, DataAdapter
from .history_adapter import _drop_partial_today


class MootdxAdapter(DataAdapter):
    name = "mootdx"

    def _client(self):
        try:
            from mootdx.quotes import Quotes
        except Exception as exc:
            raise AdapterError("mootdx is not installed") from exc
        try:
            return Quotes.factory(market="std")
        except Exception as exc:
            raise AdapterError(f"mootdx connection failed: {exc}") from exc

    def get_history(
        self, symbol: str, days: int = 120, adjust: str = "none"
    ) -> AdapterResult:
        if adjust not in {"none", ""}:
            raise AdapterError("mootdx only provides unadjusted daily bars")
        sec = resolve_symbol(symbol)
        client = self._client()
        try:
            frame = client.bars(
                symbol=sec.code, frequency=9, offset=0, count=max(int(days), 1)
            )
        except Exception as exc:
            raise AdapterError(f"mootdx bars failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError("mootdx returned no bars")
        rows = []
        for _, row in frame.iterrows():
            raw_date = row.get("datetime") or row.get("date")
            text = clean_text(raw_date)
            try:
                date = datetime.fromisoformat(str(text)[:10]).date().isoformat()
            except ValueError:
                continue
            close = to_number(row.get("close"))
            if close is None or close <= 0:
                continue
            volume = to_number(row.get("vol") or row.get("volume"))
            amount = to_number(row.get("amount"))
            if volume and amount and close:
                ratio = amount / (volume * close)
                # mootdx commonly reports 手; amount/close/vol reveals it.
                if 50 <= ratio <= 200:
                    volume *= 100
            rows.append(
                {
                    "date": date,
                    "open": to_number(row.get("open")),
                    "high": to_number(row.get("high")),
                    "low": to_number(row.get("low")),
                    "close": close,
                    "volume": volume,
                    "amount": amount,
                    "suspended": False,
                }
            )
        rows = _drop_partial_today(rows)
        rows.sort(key=lambda item: item["date"])
        rows = rows[-int(days):]
        if not rows:
            raise AdapterError("mootdx bars had no valid close")
        return AdapterResult(
            data={
                "symbol": sec.code,
                "days": rows,
                "price_basis": "raw",
                "raw_source": "mootdx",
            },
            source="mootdx",
            endpoint="mootdx:std.bars(frequency=9)",
            as_of=rows[-1]["date"],
            unit="CNY",
            fields={
                "price": {"unit": "CNY"},
                "volume": {"unit": "shares"},
                "price_basis": "raw",
                "identity_basis": "mootdx code",
            },
            identity_verified=False,
        )

    def get_quote(self, symbol: str):
        raise AdapterError("mootdx adapter only supports history")

    def get_profile(self, symbol: str, as_of: str = ""):
        raise AdapterError("mootdx adapter only supports history")

    def get_financials(self, symbol: str, periods: int = 4, as_of: str = ""):
        raise AdapterError("mootdx adapter only supports history")

    def get_announcements(self, symbol: str, days: int = 90, as_of: str = ""):
        raise AdapterError("mootdx adapter only supports history")
