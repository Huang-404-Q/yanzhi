"""Eastmoney data via AKShare.

Vendor is recorded as `eastmoney`; `endpoint` keeps the SDK function name so a
reader can tell vendor from wrapper. Financial indicators use the real
Eastmoney F10 endpoint, not the Sina-backed `stock_financial_abstract`.
"""

from __future__ import annotations

from datetime import datetime

from ..crosscheck import FIN_INDICATORS
from ..provenance import CST
from ..utils import clean_text, is_report_period, resolve_symbol, to_number
from .base import AdapterError, AdapterResult, DataAdapter

FIN_FIELD_MAP = {
    "revenue": ("TOTALOPERATEREVE", "营业总收入"),
    "net_profit_parent": ("PARENTNETPROFIT", "归母净利润"),
    "eps_basic": ("EPSJB", "基本每股收益"),
    "roe_weighted": ("ROEJQ", "加权净资产收益率"),
    "gross_margin": ("XSMLL", "销售毛利率"),
    "net_margin": ("XSJLL", "销售净利率"),
    "debt_ratio": ("ZCFZL", "资产负债率"),
    "bvps": ("BPS", "每股净资产"),
}


class AkshareAdapter(DataAdapter):
    name = "akshare"

    def _ak(self):
        try:
            import akshare as ak  # noqa: PLC0415 - optional dependency
        except Exception as exc:  # pragma: no cover - environment dependent
            raise AdapterError(
                "akshare is not installed; run: uv pip install akshare"
            ) from exc
        return ak

    def get_quote(self, symbol: str) -> AdapterResult:
        sec = resolve_symbol(symbol)
        ak = self._ak()
        try:
            df = ak.stock_zh_a_spot_em()
        except Exception as exc:
            raise AdapterError(f"eastmoney spot failed: {exc}") from exc

        if "代码" not in df.columns:
            raise AdapterError("eastmoney spot response has no 代码 column")
        row = df[df["代码"].astype(str) == sec.code]
        if row.empty:
            raise AdapterError(f"{sec.canonical} not found in the A-share spot table")
        r = row.iloc[0]
        price = to_number(r.get("最新价"))
        if price in (None, 0) or price < 0:
            raise AdapterError(f"{sec.canonical} 停牌或没有有效报价")
        high, low = to_number(r.get("最高")), to_number(r.get("最低"))
        if high is not None and low is not None and high < low:
            raise AdapterError("eastmoney payload has high < low")
        data = {
            "symbol": sec.code,
            "name": clean_text(r.get("名称")),
            "price": price,
            "price_kind": "intraday",
            "change_pct": to_number(r.get("涨跌幅")),
            "open": to_number(r.get("今开")),
            "high": to_number(r.get("最高")),
            "low": to_number(r.get("最低")),
            "prev_close": to_number(r.get("昨收")),
            "volume": _scale(r.get("成交量"), 100),  # 手 -> 股, same unit as other sources
            "amount": to_number(r.get("成交额")),
            "turnover_rate": to_number(r.get("换手率")),
            "pe_dynamic": to_number(r.get("市盈率-动态")),
            "pe_kind": "dynamic",
            "pb": to_number(r.get("市净率")),
            "total_mv": to_number(r.get("总市值")),
            "circ_mv": to_number(r.get("流通市值")),
        }
        return AdapterResult(
            data=data,
            source="eastmoney",
            endpoint="akshare:stock_zh_a_spot_em",
            as_of=datetime.now(CST).date().isoformat(),
            unit="CNY",
            fields={
                "price": {"column": "最新价", "unit": "CNY"},
                "amount": {"column": "成交额", "unit": "CNY"},
                "volume": {"column": "成交量", "unit": "shares", "raw_unit": "手"},
                "total_mv": {"column": "总市值", "unit": "CNY"},
                "pe_dynamic": {"column": "市盈率-动态", "unit": "x"},
                "pb": {"column": "市净率", "unit": "x"},
                "as_of_kind": "date_only",  # spot feed has no quote time; date is the request date
            },
        )

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        sec = resolve_symbol(symbol)
        ak = self._ak()
        try:
            df = ak.stock_individual_info_em(symbol=sec.code)
        except Exception as exc:
            raise AdapterError(f"eastmoney profile failed: {exc}") from exc
        if df is None or df.empty:
            raise AdapterError(f"empty company profile for {sec.canonical}")

        mapping = {}
        for _, row in df.iterrows():
            values = list(row.values)
            if len(values) >= 2:
                mapping[str(values[0])] = values[1]

        returned_code = clean_text(mapping.get("股票代码"))
        if not returned_code:
            raise AdapterError("eastmoney profile has no 股票代码; identity unverified")
        if returned_code != sec.code:
            raise AdapterError(
                f"eastmoney profile returned {returned_code} for requested {sec.code}"
            )

        data = {
            "symbol": sec.code,
            "name": clean_text(mapping.get("股票简称")),
            "industry": clean_text(mapping.get("行业")),
            "list_date": clean_text(mapping.get("上市时间")),
            "total_shares": to_number(mapping.get("总股本")),
            "float_shares": to_number(mapping.get("流通股")),
            "total_mv": to_number(mapping.get("总市值")),
            "float_mv": to_number(mapping.get("流通市值")),
        }
        return AdapterResult(
            data=data,
            source="eastmoney",
            endpoint="akshare:stock_individual_info_em",
            as_of=datetime.now(CST).date().isoformat(),
            unit="CNY",
            fields={"total_shares": {"unit": "shares"}, "total_mv": {"unit": "CNY"}},
        )

    def get_financials(
        self, symbol: str, periods: int = 4, as_of: str = ""
    ) -> AdapterResult:
        sec = resolve_symbol(symbol)
        ak = self._ak()
        try:
            df = ak.stock_financial_analysis_indicator_em(
                symbol=sec.canonical, indicator="按报告期"
            )
        except Exception as exc:
            raise AdapterError(f"eastmoney financials failed: {exc}") from exc
        if df is None or df.empty:
            raise AdapterError(f"empty Eastmoney financials for {sec.canonical}")
        required = {"REPORT_DATE", "SECUCODE"}
        absent = required - {str(column) for column in df.columns}
        if absent:
            raise AdapterError(
                f"eastmoney financials missing required columns: {sorted(absent)}"
            )
        if "SECUCODE" not in df.columns:
            raise AdapterError("eastmoney financials response has no SECUCODE; identity unverified")
        known = df[df["SECUCODE"].notna()]
        foreign = {str(v) for v in known["SECUCODE"].unique()} - {sec.canonical}
        if foreign:
            raise AdapterError(
                f"eastmoney financials returned {sorted(foreign)} for requested {sec.canonical}"
            )
        # Rows without an identity are not trusted: drop them before extracting.
        df = known[known["SECUCODE"].astype(str) == sec.canonical].copy()
        if df.empty:
            raise AdapterError("eastmoney financials had no rows for the requested security")

        valid: list[tuple[object, str]] = []
        ignored: list[str] = []
        for index, value in df["REPORT_DATE"].items():
            text = str(value)[:10].replace("-", "")
            if is_report_period(text):
                valid.append((index, text))
            elif len(text) == 8 and text.isdigit():
                ignored.append(text)
        if not valid:
            raise AdapterError("Eastmoney financials have no valid report dates")

        df = df.loc[[index for index, _ in valid]].copy()
        df["_period"] = [period for _, period in valid]

        notice_dates: dict[str, str] = {}
        undated_periods: list[str] = []
        if as_of:
            if "NOTICE_DATE" not in df.columns:
                raise AdapterError(
                    "Eastmoney financials have no NOTICE_DATE; cannot filter by as_of"
                )
            df["_notice"] = df["NOTICE_DATE"].astype(str).str[:10]
            bad = df[~df["_notice"].str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)]
            undated_periods = sorted({str(p) for p in bad["_period"].unique()})
            df = df[df["_notice"].str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)]
            df = df[df["_notice"] <= as_of]
            if df.empty:
                raise AdapterError(f"no financial period disclosed on or before {as_of}")

        # A restatement can put two different values under one period. Do not
        # hide that: expose the conflicting periods so the skill can pause.
        value_columns = [column for column, _ in FIN_FIELD_MAP.values()]
        version_conflicts: list[str] = []
        conflict_fields: set[str] = set()
        for period, group in df.groupby("_period"):
            if len(group) <= 1:
                continue
            signatures = {
                tuple(to_number(row.get(column)) for column in value_columns)
                for _, row in group.iterrows()
            }
            if len(signatures) > 1:
                version_conflicts.append(str(period))
                for column, label in FIN_FIELD_MAP.values():
                    if len({to_number(row.get(column)) for _, row in group.iterrows()}) > 1:
                        conflict_fields.add(label)

        if "NOTICE_DATE" in df.columns:
            df = df.sort_values(["_period", "NOTICE_DATE"], ascending=[False, False])
        else:
            df = df.sort_values("_period", ascending=False)
        df = df.drop_duplicates("_period", keep="first").head(periods)
        period_list = df["_period"].tolist()
        if "_notice" in df.columns:
            notice_dates = {
                str(period): str(notice)
                for period, notice in zip(df["_period"], df["_notice"])
            }

        indicators: dict[str, dict] = {}
        for key, (column, source_label) in FIN_FIELD_MAP.items():
            meta = FIN_INDICATORS[key]
            indicators[key] = {
                "label": meta["label"],
                "unit": meta["unit"],
                "definition": meta["definition"],
                "source_column": source_label,
                "values": {
                    period: to_number(row.get(column))
                    for period, (_, row) in zip(period_list, df.iterrows())
                },
            }

        if not any(
            value is not None
            for item in indicators.values()
            for value in item["values"].values()
        ):
            raise AdapterError("eastmoney financials contain no usable indicator values")
        latest = period_list[0]
        if all(item["values"].get(latest) is None for item in indicators.values()):
            raise AdapterError("eastmoney latest period has no usable indicator values")

        data = {
            "symbol": sec.code,
            "periods": period_list,
            "period_type": "cumulative",
            "version_conflicts": sorted(set(version_conflicts)),
            "version_conflict_fields": sorted(conflict_fields),
            "ignored_periods": sorted(set(ignored)),
            "undated_periods": undated_periods,
            "notice_dates": notice_dates,
            "point_in_time": bool(as_of),
            "as_of_filter": as_of,
            "disclosure_cutoff": as_of,
            "indicators": indicators,
        }
        return AdapterResult(
            data=data,
            source="eastmoney",
            endpoint="akshare:stock_financial_analysis_indicator_em",
            as_of=period_list[0],
            unit="CNY",
            fields={
                "period_type": "累计（年初至报告期末）",
                "reporting_scope": "合并报表",
                "version_conflicts": sorted(set(version_conflicts)),
                "ignored_periods": sorted(set(ignored)),
            },
        )


def _scale(value, factor: float):
    number = to_number(value)
    return None if number is None else number * factor


def _valid_period(text: str) -> bool:
    if len(text) != 8 or not text.isdigit():
        return False
    try:
        datetime.strptime(text, "%Y%m%d")
    except ValueError:
        return False
    return True
