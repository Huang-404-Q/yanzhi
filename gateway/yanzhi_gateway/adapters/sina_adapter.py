"""Sina data: free quote source and a second financial-indicator source.

Quote payload: var hq_str_sh600519="name,open,prev_close,price,...,date,time";
Field map verified against live output on 2026-11-23. Response identity is
checked against the requested security before the data is accepted.
"""

from __future__ import annotations

import re
import urllib.request
from datetime import datetime

from ..crosscheck import FIN_INDICATORS
from ..utils import clean_text, is_report_period, resolve_symbol, to_number
from .base import AdapterError, AdapterResult, DataAdapter

URL = "https://hq.sinajs.cn/list={market}{symbol}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; yanzhi-gateway/0.1)",
    "Referer": "https://finance.sina.com.cn",
}
MAX_BYTES = 2_000_000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)

I_NAME, I_OPEN, I_PREV, I_PRICE, I_HIGH, I_LOW = 0, 1, 2, 3, 4, 5
I_VOLUME, I_AMOUNT, I_DATE, I_TIME, I_STATUS = 8, 9, 30, 31, 32
MIN_FIELDS = 32

# canonical id -> primary column + optional fallback with its OWN id and label.
# A diluted-EPS fallback must never be published as "基本每股收益".
FIN_COLUMNS = {
    "eps_basic": {
        "primary": "加权每股收益(元)",
        "fallback": (
            "eps_diluted",
            "摊薄每股收益(元)",
            "摊薄每股收益",
            "元/股",
            "摊薄每股收益（期末股本口径，与加权口径不同，不参与跨源比对）",
        ),
    },
    "roe_weighted": {
        "primary": "加权净资产收益率(%)",
        "fallback": (
            "roe_simple",
            "净资产收益率(%)",
            "净资产收益率（口径未确认）",
            "%",
            "普通净资产收益率（未确认加权口径，不参与跨源比对）",
        ),
    },
    "gross_margin": {"primary": "销售毛利率(%)"},
    "net_margin": {"primary": "销售净利率(%)"},
    "debt_ratio": {"primary": "资产负债率(%)"},
    "bvps_adjusted": {"primary": "每股净资产_调整后(元)"},
}


class SinaAdapter(DataAdapter):
    name = "sina"

    def _fetch(self, symbol: str) -> str:
        sec = resolve_symbol(symbol)
        url = URL.format(market=sec.prefix, symbol=sec.code)
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with _OPENER.open(req, timeout=10) as resp:
                raw = resp.read(MAX_BYTES + 1)
        except Exception as exc:
            raise AdapterError(f"sina quote request failed: {exc}") from exc
        if len(raw) > MAX_BYTES:
            raise AdapterError("sina response exceeded size limit")
        return raw.decode("gbk", errors="replace")

    def get_quote(self, symbol: str) -> AdapterResult:
        sec = resolve_symbol(symbol)
        text = self._fetch(symbol)
        match = re.search(r"hq_str_(sh|sz|bj)(\d{6})=\"(.*)\"", text)
        if not match:
            raise AdapterError("sina quote payload not recognised")
        if match.group(1) != sec.prefix or match.group(2) != sec.code:
            raise AdapterError(
                f"sina returned {match.group(1)}{match.group(2)} for requested {sec.prefix}{sec.code}"
            )
        parts = match.group(3).rstrip(",").split(",")
        if len(parts) < MIN_FIELDS:
            raise AdapterError(
                f"sina quote payload has {len(parts)} fields, expected >= {MIN_FIELDS}"
            )

        price = to_number(parts[I_PRICE])
        if price in (None, 0) or price < 0:
            raise AdapterError(f"sina returned no valid price for {sec.code}")
        high, low = to_number(parts[I_HIGH]), to_number(parts[I_LOW])
        if high is not None and low is not None and high < low:
            raise AdapterError("sina payload has high < low")
        status = str(parts[I_STATUS]).strip() if len(parts) > I_STATUS else ""
        if status not in ("", "00"):
            raise AdapterError(f"sina reports non-trading status {status} for {sec.code}")

        data = {
            "symbol": sec.code,
            "name": clean_text(parts[I_NAME]),
            "price": price,
            "price_kind": "intraday",
            "change_pct": _change_pct(price, to_number(parts[I_PREV])),
            "open": to_number(parts[I_OPEN]),
            "high": to_number(parts[I_HIGH]),
            "low": to_number(parts[I_LOW]),
            "prev_close": to_number(parts[I_PREV]),
            "volume": to_number(parts[I_VOLUME]),  # already shares
            "amount": to_number(parts[I_AMOUNT]),  # already CNY
            "turnover_rate": None,
            "pe_dynamic": None,
            "pe_kind": None,
            "pb": None,
            "total_mv": None,
            "circ_mv": None,
        }
        try:
            datetime.strptime(
                f"{parts[I_DATE].strip()} {parts[I_TIME].strip()}", "%Y-%m-%d %H:%M:%S"
            )
        except (TypeError, ValueError) as exc:
            raise AdapterError("sina payload has no valid quote date/time") from exc
        as_of = f"{parts[I_DATE]}T{parts[I_TIME]}+08:00"
        return AdapterResult(
            data=data,
            source="sina",
            endpoint="hq.sinajs.cn/list",
            as_of=as_of,
            unit="CNY",
            fields={
                "price": {"index": I_PRICE, "unit": "CNY"},
                "volume": {"index": I_VOLUME, "unit": "shares"},
                "amount": {"index": I_AMOUNT, "unit": "CNY"},
            },
        )

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        raise AdapterError("sina adapter does not provide company profiles")

    def get_financials(self, symbol: str, periods: int = 4, as_of: str = "") -> AdapterResult:
        if as_of:
            raise AdapterError("Sina financials has no disclosure date; cannot filter by as_of")
        sec = resolve_symbol(symbol)
        try:
            import akshare as ak  # noqa: PLC0415 - optional dependency
        except Exception as exc:
            raise AdapterError("akshare is not installed") from exc

        start_year = str(datetime.now().year - 3)
        try:
            df = ak.stock_financial_analysis_indicator(
                symbol=sec.code, start_year=start_year
            )
        except Exception as exc:
            raise AdapterError(f"sina financial indicator failed: {exc}") from exc
        if df is None or df.empty:
            raise AdapterError(f"sina returned no financial indicators for {sec.canonical}")
        if "日期" not in df.columns:
            raise AdapterError("sina financial indicators response has no 日期 column")

        valid: list[tuple[object, str]] = []
        ignored: list[str] = []
        for index, value in df["日期"].items():
            try:
                text = (
                    value.strftime("%Y%m%d")
                    if hasattr(value, "strftime")
                    else str(value)[:10].replace("-", "")
                )
            except (AttributeError, ValueError):
                continue
            if is_report_period(text):
                valid.append((index, text))
            elif len(text) == 8 and text.isdigit():
                ignored.append(text)
        if not valid:
            raise AdapterError("sina financial indicators have no valid dates")

        df = df.loc[[index for index, _ in valid]].copy()
        df["_period"] = [period for _, period in valid]
        df = df.drop_duplicates("_period", keep="first")
        df = df.sort_values("_period", ascending=False).head(periods)
        period_list = df["_period"].tolist()
        rows = list(df.iterrows())

        indicators: dict[str, dict] = {}
        for key, config in FIN_COLUMNS.items():
            meta = FIN_INDICATORS[key]
            primary = config["primary"]
            if _has_data(rows, primary):
                indicators[key] = {
                    "label": meta["label"],
                    "unit": meta["unit"],
                    "definition": meta["definition"],
                    "source_column": primary,
                    "values": {
                        period: to_number(row.get(primary))
                        for period, (_, row) in zip(period_list, rows)
                    },
                }
                continue

            fallback = config.get("fallback")
            if fallback:
                fallback_id, column, label, unit, definition = fallback
                if _has_data(rows, column):
                    indicators[fallback_id] = {
                        "label": label,
                        "unit": unit,
                        "definition": definition,
                        "source_column": column,
                        "values": {
                            period: to_number(row.get(column))
                            for period, (_, row) in zip(period_list, rows)
                        },
                    }

        if not any(
            value is not None
            for item in indicators.values()
            for value in item["values"].values()
        ):
            raise AdapterError("sina financials contain no usable indicator values")
        latest = period_list[0]
        if all(item["values"].get(latest) is None for item in indicators.values()):
            raise AdapterError("sina latest period has no usable indicator values")

        data = {
            "symbol": sec.code,
            "periods": period_list,
            "period_type": "cumulative",
            "ignored_periods": sorted(set(ignored)),
            "indicators": indicators,
        }
        return AdapterResult(
            data=data,
            source="sina",
            endpoint="akshare:stock_financial_analysis_indicator",
            as_of=period_list[0] if period_list else "",
            unit="CNY",
            fields={
                "period_type": "累计（年初至报告期末）",
                "reporting_scope": "以源站为准",
                "identity_verified": False,
                "ignored_periods": sorted(set(ignored)),
            },
            identity_verified=False,  # the Sina table carries no security code
        )


def _has_data(rows, column: str) -> bool:
    return any(to_number(row.get(column)) is not None for _, row in rows)


def _change_pct(price, prev):
    if not price or not prev:
        return None
    return round((float(price) / float(prev) - 1.0) * 100, 4)
