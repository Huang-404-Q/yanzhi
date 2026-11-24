"""Company announcements from CNINFO. The response carries the security code,
so identity is verified rather than assumed."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..provenance import CST
from ..utils import clean_text, resolve_symbol
from .base import AdapterError, AdapterResult, DataAdapter


class AnnouncementAdapter(DataAdapter):
    name = "announcements"

    def get_announcements(
        self, symbol: str, days: int = 90, as_of: str = ""
    ) -> AdapterResult:
        sec = resolve_symbol(symbol)
        try:
            import akshare as ak
        except Exception as exc:
            raise AdapterError("akshare is not installed") from exc

        end = datetime.now(CST)
        if as_of:
            end = datetime.strptime(as_of, "%Y-%m-%d").replace(tzinfo=CST)
        start = end - timedelta(days=max(days, 1))
        try:
            frame = ak.stock_zh_a_disclosure_report_cninfo(
                symbol=sec.code,
                market="沪深京",
                start_date=start.strftime("%Y%m%d"),
                end_date=end.strftime("%Y%m%d"),
            )
        except Exception as exc:
            raise AdapterError(f"cninfo announcements failed: {exc}") from exc
        if frame is None or frame.empty:
            return AdapterResult(
                data={
                    "symbol": sec.code,
                    "items": [],
                    "truncated": False,
                    "total_items": 0,
                    "empty": True,
                },
                source="cninfo",
                endpoint="akshare:stock_zh_a_disclosure_report_cninfo",
                as_of="",
                fields={"window_empty": True},
            )
        if "代码" not in frame.columns:
            raise AdapterError("cninfo announcements have no security code column")
        frame = frame[frame["代码"].notna()].copy()
        if frame.empty:
            raise AdapterError("cninfo announcements have no identified rows")
        returned = {str(v) for v in frame["代码"].unique()}
        if returned != {sec.code}:
            raise AdapterError(
                f"cninfo announcements returned {sorted(returned)} for {sec.code}"
            )

        start_day = start.date().isoformat()
        end_day = end.date().isoformat()
        items = []
        for _, row in frame.iterrows():
            date = str(row.get("公告时间"))[:10]
            title = clean_text(row.get("公告标题"), 200)
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except (TypeError, ValueError):
                continue
            if not (start_day <= date <= end_day) or not title:
                continue
            items.append(
                {
                    "date": date,
                    "title": title,
                    "url": clean_text(row.get("公告链接"), 500),
                }
            )
        items.sort(key=lambda item: item["date"], reverse=True)
        total_items = len(items)
        items = items[:100]
        return AdapterResult(
            data={
                "symbol": sec.code,
                "items": items,
                "truncated": total_items > 100,
                "total_items": total_items,
                "empty": not items,
                "point_in_time": bool(as_of),
                "as_of_filter": as_of,
            },
            source="cninfo",
            endpoint="akshare:stock_zh_a_disclosure_report_cninfo",
            as_of=items[0]["date"] if items else "",
            fields={"identity_basis": "code_column"},
        )

    def get_quote(self, symbol: str) -> AdapterResult:
        raise AdapterError("announcement adapter only supports announcements")

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        raise AdapterError("announcement adapter only supports announcements")

    def get_financials(self, symbol: str, periods: int = 4, as_of: str = "") -> AdapterResult:
        raise AdapterError("announcement adapter only supports announcements")
