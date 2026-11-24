"""Tushare Pro adapter. Optional third source; needs YANZHI_TUSHARE_TOKEN.

Tushare is end-of-day data. The adapter records the trade date as `as_of`, and
the cross-checker refuses to compare it with an intraday source from another
day rather than pretending they agree.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from ..crosscheck import FIN_INDICATORS
from ..provenance import CST
from ..utils import clean_text, is_report_period, to_number, to_ts_code
from .base import AdapterError, AdapterResult, DataAdapter

INCOME_FIELDS = ["revenue", "n_income_attr_p"]


class TushareAdapter(DataAdapter):
    name = "tushare"

    def __init__(self, token: str | None = None) -> None:
        self.token = token or os.environ.get("YANZHI_TUSHARE_TOKEN") or ""
        self._api = None

    def _pro(self):
        if not self.token:
            raise AdapterError(
                "tushare token missing; set YANZHI_TUSHARE_TOKEN (free account works)"
            )
        if self._api is None:
            try:
                import tushare as ts  # noqa: PLC0415 - optional dependency
            except Exception as exc:
                raise AdapterError("tushare is not installed") from exc
            # Pass the token in memory: ts.set_token() writes it to ~/tk.csv,
            # and a bare ts.pro_api() would prefer a different stored token.
            try:
                self._api = ts.pro_api(token=self.token)
            except Exception as exc:
                raise AdapterError(f"tushare init failed: {exc}") from exc
        return self._api

    def get_quote(self, symbol: str) -> AdapterResult:
        pro = self._pro()
        ts_code = to_ts_code(symbol)
        end = datetime.now(CST)
        start = end - timedelta(days=30)
        try:
            daily = pro.daily(
                ts_code=ts_code,
                start_date=start.strftime("%Y%m%d"),
                end_date=end.strftime("%Y%m%d"),
            )
        except Exception as exc:
            raise AdapterError(f"tushare daily failed: {exc}") from exc
        if daily is None or daily.empty:
            raise AdapterError(f"tushare returned no daily bars for {ts_code}")
        daily = _only_security(daily, ts_code, "daily")

        row = daily.sort_values("trade_date").iloc[-1]
        trade_date = str(row["trade_date"])
        close = to_number(row.get("close"))
        if close in (None, 0) or close < 0:
            raise AdapterError(f"tushare has no valid close for {ts_code} on {trade_date}")
        high, low = to_number(row.get("high")), to_number(row.get("low"))
        if high is not None and low is not None and high < low:
            raise AdapterError("tushare daily payload has high < low")

        basic = None
        try:
            frame = pro.daily_basic(ts_code=ts_code, trade_date=trade_date)
            if frame is not None and not frame.empty:
                candidate = _only_security(frame, ts_code, "daily_basic").iloc[0]
                if str(candidate.get("trade_date")) == str(trade_date):
                    basic = candidate
                else:
                    basic = None  # never attach another day's valuation to this close
        except AdapterError:
            raise
        except Exception:
            basic = None  # pe/pb/mv are optional; don't fail the whole quote

        def pick_basic(name):
            return to_number(basic.get(name)) if basic is not None else None

        data = {
            "symbol": to_ts_code(symbol).split(".")[0],
            "name": None,
            "price": to_number(row.get("close")),
            "price_kind": "close",  # daily bars, not intraday
            "change_pct": to_number(row.get("pct_chg")),
            "open": to_number(row.get("open")),
            "high": to_number(row.get("high")),
            "low": to_number(row.get("low")),
            "prev_close": to_number(row.get("pre_close")),
            "volume": _scale(row.get("vol"), 100),  # 手 -> 股
            "amount": _scale(row.get("amount"), 1_000),  # 千元 -> 元
            "turnover_rate": pick_basic("turnover_rate"),
            "pe_ttm": pick_basic("pe_ttm"),
            "pe_kind": "ttm",
            "pb": pick_basic("pb"),
            "total_mv": _scale(pick_basic("total_mv"), 10_000),  # 万元 -> 元
            "circ_mv": _scale(pick_basic("circ_mv"), 10_000),
        }
        as_of = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:]}"
        return AdapterResult(
            data=data,
            source="tushare",
            endpoint="daily+daily_basic",
            as_of=as_of,
            unit="CNY",
            fields={"volume": {"unit": "shares", "raw_unit": "手"}},
        )

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        pro = self._pro()
        ts_code = to_ts_code(symbol)
        try:
            frame = pro.stock_basic(
                ts_code=ts_code,
                fields="ts_code,name,industry,list_date,total_share,float_share",
            )
        except Exception as exc:
            raise AdapterError(f"tushare stock_basic failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError(f"tushare has no profile for {ts_code}")
        row = _only_security(frame, ts_code, "stock_basic").iloc[0]
        data = {
            "symbol": to_ts_code(symbol).split(".")[0],
            "name": clean_text(row.get("name")),
            "industry": clean_text(row.get("industry")),
            "list_date": clean_text(row.get("list_date")),
            "total_shares": _scale(row.get("total_share"), 10_000),
            "float_shares": _scale(row.get("float_share"), 10_000),
            "total_mv": None,
            "float_mv": None,
        }
        return AdapterResult(
            data=data,
            source="tushare",
            endpoint="stock_basic",
            as_of=datetime.now(CST).date().isoformat(),
        )

    def _statement(self, pro, name: str, ts_code: str, fields: list[str]):
        try:
            frame = getattr(pro, name)(ts_code=ts_code, fields=",".join(fields))
        except Exception as exc:
            raise AdapterError(f"tushare {name} failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError(f"tushare {name} is empty")
        missing = [c for c in ("ts_code", "end_date", "report_type") if c not in frame.columns]
        if missing:
            raise AdapterError(f"tushare {name} lacks columns: {missing}")
        frame = _only_security(frame, ts_code, name)
        return frame.assign(_period=frame["end_date"].astype(str).str.replace("-", ""))

    def get_financials(
        self, symbol: str, periods: int = 4, as_of: str = ""
    ) -> AdapterResult:
        pro = self._pro()
        ts_code = to_ts_code(symbol)
        income = self._statement(
            pro,
            "income",
            ts_code,
            [
                "ts_code", "end_date", "report_type", "ann_date",
                "revenue", "oper_cost", "n_income", "n_income_attr_p",
            ],
        )
        balance = self._statement(
            pro,
            "balancesheet",
            ts_code,
            [
                "ts_code", "end_date", "report_type", "ann_date",
                "total_assets", "total_liab",
            ],
        )
        # report_type=1 is the consolidated statement; others are single-entity
        # or restatement variants and must not be mixed into the same series.
        income = income[income["report_type"].astype(str) == "1"].copy()
        balance = balance[balance["report_type"].astype(str) == "1"].copy()
        if income.empty:
            raise AdapterError("tushare has no consolidated income statement (report_type=1)")
        undated_periods: list[str] = []
        if as_of:
            if "ann_date" not in income.columns:
                raise AdapterError("tushare income has no ann_date; cannot filter by as_of")
            income["_ann"] = income["ann_date"].astype(str).str.replace("-", "").str[:8]
            bad = income[~income["_ann"].str.match(r"^\d{8}$", na=False)]
            undated_periods = sorted({str(p) for p in bad["_period"].unique()})
            income = income[income["_ann"].str.match(r"^\d{8}$", na=False)]
            income = income[income["_ann"] <= as_of.replace("-", "")]
            if income.empty:
                raise AdapterError(f"no tushare financial period announced on or before {as_of}")
            if "ann_date" not in balance.columns:
                raise AdapterError(
                    "tushare balancesheet has no ann_date; cannot filter by as_of"
                )
            balance["_ann"] = balance["ann_date"].astype(str).str.replace("-", "").str[:8]
            balance = balance[balance["_ann"].str.match(r"^\d{8}$", na=False)]
            balance = balance[balance["_ann"] <= as_of.replace("-", "")]

        all_periods = set(income["_period"].astype(str))
        income = income[income["_period"].map(is_report_period)]
        ignored = sorted(p for p in all_periods if not is_report_period(p))
        if income.empty:
            raise AdapterError("tushare consolidated income has no valid report dates")

        version_conflicts: list[str] = []
        conflict_fields: set[str] = set()
        for period, group in income.groupby("_period"):
            if len(group) > 1:
                signatures = {
                    tuple(to_number(row.get(c)) for c in ("revenue", "oper_cost", "n_income_attr_p"))
                    for _, row in group.iterrows()
                }
                if len(signatures) > 1:
                    version_conflicts.append(str(period))
                    conflict_fields.update({"营业总收入", "营业成本", "归母净利润"})
        for period, group in balance.groupby("_period"):
            if len(group) > 1:
                signatures = {
                    tuple(to_number(row.get(c)) for c in ("total_assets", "total_liab"))
                    for _, row in group.iterrows()
                }
                if len(signatures) > 1:
                    version_conflicts.append(str(period))
                    conflict_fields.update({"总资产", "总负债"})

        income = (
            income.sort_values("_period", ascending=False)
            .drop_duplicates("_period")
            .head(periods)
        )
        balance = (
            balance.sort_values("_period", ascending=False)
            .drop_duplicates("_period")
            .set_index("_period")
        )
        period_list = [str(p) for p in income["_period"].tolist()]

        indicators: dict[str, dict] = {
            "revenue": {
                "label": FIN_INDICATORS["revenue"]["label"],
                "unit": FIN_INDICATORS["revenue"]["unit"],
                "definition": FIN_INDICATORS["revenue"]["definition"],
                "source_column": "income.revenue(report_type=1)",
                "values": {
                    str(row["_period"]): to_number(row.get("revenue"))
                    for _, row in income.iterrows()
                },
            },
            "net_profit_parent": {
                "label": FIN_INDICATORS["net_profit_parent"]["label"],
                "unit": FIN_INDICATORS["net_profit_parent"]["unit"],
                "definition": FIN_INDICATORS["net_profit_parent"]["definition"],
                "source_column": "income.n_income_attr_p(report_type=1)",
                "values": {
                    str(row["_period"]): to_number(row.get("n_income_attr_p"))
                    for _, row in income.iterrows()
                },
            },
        }

        gross: dict[str, object] = {}
        net: dict[str, object] = {}
        debt: dict[str, object] = {}
        for _, row in income.iterrows():
            period = str(row["_period"])
            revenue = to_number(row.get("revenue"))
            cost = to_number(row.get("oper_cost"))
            profit = to_number(row.get("n_income"))
            gross[period] = (
                round((revenue - cost) / revenue * 100, 4)
                if revenue and cost is not None
                else None
            )
            net[period] = (
                round(profit / revenue * 100, 4) if revenue and profit is not None else None
            )
            assets = liabilities = None
            if period in balance.index:
                brow = balance.loc[period]
                assets = to_number(brow.get("total_assets"))
                liabilities = to_number(brow.get("total_liab"))
            debt[period] = (
                round(liabilities / assets * 100, 4)
                if assets and liabilities is not None
                else None
            )

        for key, values, column in (
            ("gross_margin", gross, "income.revenue-oper_cost"),
            ("net_margin", net, "income.n_income/revenue"),
            ("debt_ratio", debt, "balancesheet.total_liab/total_assets"),
        ):
            meta = FIN_INDICATORS[key]
            indicators[key] = {
                "label": meta["label"],
                "unit": meta["unit"],
                "definition": meta["definition"],
                "source_column": column,
                "values": values,
            }

        if not any(
            value is not None
            for item in indicators.values()
            for value in item["values"].values()
        ):
            raise AdapterError("tushare financials contain no usable indicator values")
        latest = period_list[0]
        if all(item["values"].get(latest) is None for item in indicators.values()):
            raise AdapterError("tushare latest period has no usable indicator values")

        data = {
            "symbol": ts_code.split(".")[0],
            "periods": period_list,
            "period_type": "cumulative",
            "version_conflicts": sorted(set(version_conflicts)),
            "version_conflict_fields": sorted(conflict_fields),
            "ignored_periods": ignored,
            "undated_periods": undated_periods,
            "notice_dates": (
                {
                    str(period): str(ann)[:4] + "-" + str(ann)[4:6] + "-" + str(ann)[6:8]
                    for period, ann in zip(income["_period"], income["_ann"])
                }
                if "_ann" in income.columns else {}
            ),
            "point_in_time": bool(as_of),
            "as_of_filter": as_of,
            "disclosure_cutoff": as_of,
            "indicators": indicators,
        }
        return AdapterResult(
            data=data,
            source="tushare",
            endpoint="income+balancesheet(report_type=1)",
            as_of=period_list[0],
            unit="CNY",
            fields={
                "period_type": "累计（年初至报告期末）",
                "reporting_scope": "合并报表",
                "statement": "合并报表(report_type=1)",
                "version_conflicts": sorted(set(version_conflicts)),
                "version_conflict_fields": sorted(conflict_fields),
                "ignored_periods": ignored,
            },
        )


def _scale(value, factor: float):
    number = to_number(value)
    return None if number is None else number * factor


def _only_security(frame, ts_code: str, label: str):
    if "ts_code" not in frame.columns:
        raise AdapterError(f"tushare {label} response has no ts_code; identity unverified")
    known = frame[frame["ts_code"].notna()]
    foreign = {str(v) for v in known["ts_code"].unique()} - {ts_code}
    if foreign:
        raise AdapterError(f"tushare {label} returned rows for {sorted(foreign)}")
    frame = known[known["ts_code"].astype(str) == ts_code]
    if frame.empty:
        raise AdapterError(f"tushare {label} had no rows for {ts_code}")
    return frame.copy()


def _valid_period(text: str) -> bool:
    if len(text) != 8 or not text.isdigit():
        return False
    try:
        from datetime import datetime as _dt

        _dt.strptime(text, "%Y%m%d")
    except ValueError:
        return False
    return True
