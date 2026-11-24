"""Tencent quote endpoint: a free second source for cross-checking prices.

The endpoint is a plain-text feed: v_sh600519="1~name~code~price~...". It is
undocumented and may change; that is exactly why it is used as a *second*
opinion rather than the only source. Field map verified against live output on
2026-11-23.
"""

from __future__ import annotations

import re
import urllib.request
from datetime import datetime

from ..utils import clean_text, resolve_symbol, to_number
from .base import AdapterError, AdapterResult, DataAdapter

URL = "https://qt.gtimg.cn/q={market}{symbol}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; yanzhi-gateway/0.1)"}
MAX_BYTES = 2_000_000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # refuse redirects: the host is fixed and data must not move


_OPENER = urllib.request.build_opener(_NoRedirect)

# indices in the tilde-separated payload
I_NAME, I_CODE, I_PRICE, I_PREV, I_OPEN = 1, 2, 3, 4, 5
I_VOLUME, I_TIME, I_CHANGE, I_CHANGE_PCT = 6, 30, 31, 32
I_HIGH, I_LOW = 33, 34
I_AMOUNT, I_TURNOVER, I_PE = 37, 38, 39
I_CIRC_MV, I_TOTAL_MV, I_PB = 44, 45, 46
MIN_FIELDS = 47


def market_prefix(symbol: str) -> str:
    return resolve_symbol(symbol).prefix


class TencentAdapter(DataAdapter):
    name = "tencent"

    def _fetch(self, symbol: str) -> str:
        sec = resolve_symbol(symbol)
        url = URL.format(market=sec.prefix, symbol=sec.code)
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with _OPENER.open(req, timeout=10) as resp:
                raw = resp.read(MAX_BYTES + 1)
        except Exception as exc:
            raise AdapterError(f"tencent quote request failed: {exc}") from exc
        if len(raw) > MAX_BYTES:
            raise AdapterError("tencent response exceeded size limit")
        return raw.decode("gbk", errors="replace")

    def get_quote(self, symbol: str) -> AdapterResult:
        sec = resolve_symbol(symbol)
        text = self._fetch(symbol)
        match = re.search(r"v_(sh|sz|bj)(\d{6})=\"(.*)\"", text)
        if not match:
            raise AdapterError("tencent quote payload not recognised")
        if match.group(1) != sec.prefix or match.group(2) != sec.code:
            raise AdapterError(
                f"tencent returned {match.group(1)}{match.group(2)} for requested {sec.prefix}{sec.code}"
            )
        parts = match.group(3).split("~")
        if len(parts) < MIN_FIELDS:
            raise AdapterError(
                f"tencent quote payload has {len(parts)} fields, expected >= {MIN_FIELDS}"
            )
        if parts[I_CODE] != sec.code:
            raise AdapterError(
                f"tencent payload code {parts[I_CODE]} does not match requested {sec.code}"
            )

        price = to_number(parts[I_PRICE])
        if price in (None, 0) or price < 0:
            raise AdapterError(f"tencent returned no valid price for {sec.code} (suspended?)")
        high, low = to_number(parts[I_HIGH]), to_number(parts[I_LOW])
        if high is not None and low is not None and high < low:
            raise AdapterError("tencent payload has high < low")

        data = {
            "symbol": sec.code,
            "name": clean_text(parts[I_NAME]),
            "price": price,
            "price_kind": "intraday",
            "change": to_number(parts[I_CHANGE]),
            "change_pct": to_number(parts[I_CHANGE_PCT]),
            "open": to_number(parts[I_OPEN]),
            "high": to_number(parts[I_HIGH]),
            "low": to_number(parts[I_LOW]),
            "prev_close": to_number(parts[I_PREV]),
            "volume": _scale(parts[I_VOLUME], 100),  # 手 -> 股
            "amount": _scale(parts[I_AMOUNT], 10_000),  # 万元 -> 元
            "turnover_rate": to_number(parts[I_TURNOVER]),
            "pe_dynamic": None,
            "pe_unverified": to_number(parts[I_PE]),
            "pe_kind": "unknown",  # Tencent field 39 is not documented; do not cross-check it
            "pb": to_number(parts[I_PB]),
            "total_mv": _scale(parts[I_TOTAL_MV], 100_000_000),  # 亿元 -> 元
            "circ_mv": _scale(parts[I_CIRC_MV], 100_000_000),
        }
        return AdapterResult(
            data=data,
            source="tencent",
            endpoint="qt.gtimg.cn/q",
            as_of=_parse_time(parts[I_TIME]),
            unit="CNY",
            fields={
                "price": {"index": I_PRICE, "unit": "CNY"},
                "volume": {"index": I_VOLUME, "unit": "shares", "raw_unit": "手"},
                "amount": {"index": I_AMOUNT, "unit": "CNY", "raw_unit": "万元"},
                "total_mv": {"index": I_TOTAL_MV, "unit": "CNY", "raw_unit": "亿元"},
            },
        )

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        raise AdapterError("tencent adapter only supports quotes")

    def get_financials(self, symbol: str, periods: int = 4, as_of: str = "") -> AdapterResult:
        raise AdapterError("tencent adapter only supports quotes")


def _scale(value: str, factor: float):
    number = to_number(value)
    return None if number is None else number * factor


def _parse_time(value: str) -> str:
    """Never invent a timestamp: an unparseable time stays unknown."""
    text = str(value).strip()
    if len(text) == 14 and text.isdigit():
        try:
            parsed = datetime.strptime(text, "%Y%m%d%H%M%S")
        except ValueError:
            return ""
        return parsed.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    return ""
