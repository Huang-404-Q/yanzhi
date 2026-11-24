"""CNINFO (巨潮资讯) company profile: a second source for company facts."""

from __future__ import annotations

from datetime import datetime

from ..provenance import CST
from ..utils import clean_text, resolve_symbol
from .base import AdapterError, AdapterResult, DataAdapter


class CninfoAdapter(DataAdapter):
    name = "cninfo"

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        sec = resolve_symbol(symbol)
        try:
            import akshare as ak  # noqa: PLC0415 - optional dependency
        except Exception as exc:
            raise AdapterError("akshare is not installed") from exc
        try:
            frame = ak.stock_profile_cninfo(symbol=sec.code)
        except Exception as exc:
            raise AdapterError(f"cninfo stock_profile failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError(f"cninfo has no profile for {sec.canonical}")
        row = frame.to_dict("records")[0]
        returned_code = clean_text(row.get("A股代码"))
        if returned_code and returned_code != sec.code:
            raise AdapterError(
                f"cninfo returned {returned_code} for requested {sec.code}"
            )

        data = {
            "symbol": sec.code,
            "name": clean_text(row.get("A股简称") or row.get("公司名称")),
            "full_name": clean_text(row.get("公司名称")),
            "industry": clean_text(row.get("所属行业")),
            "list_date": _compact_date(row.get("上市日期")),
            "total_shares": None,
            "float_shares": None,
            "total_mv": None,
            "float_mv": None,
            "website": clean_text(row.get("官方网站")),
        }
        return AdapterResult(
            data=data,
            source="cninfo",
            endpoint="stock_profile_cninfo",
            as_of=datetime.now(CST).date().isoformat(),
        )

    def get_quote(self, symbol: str) -> AdapterResult:
        raise AdapterError("cninfo adapter only supports profiles")

    def get_financials(self, symbol: str, periods: int = 4, as_of: str = "") -> AdapterResult:
        raise AdapterError("cninfo adapter only supports profiles")


def _compact_date(value) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return text.replace("-", "").replace("/", "")
