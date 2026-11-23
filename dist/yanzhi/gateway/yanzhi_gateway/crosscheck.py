"""Field-level agreement between sources.

A cross-check is evidence, not decoration. It reports what was compared, what
was skipped because definitions differ, and why a comparison could not happen.
Financial indicators are compared by canonical id + definition string, never by
substring matching.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

FIELDS: dict[str, float] = {
    "price": 0.005,
    "change_pct": 0.01,
    "prev_close": 0.005,
    "open": 0.005,
    "high": 0.005,
    "low": 0.005,
    "volume": 0.01,
    "amount": 0.01,
    "turnover_rate": 0.05,
    "pe_dynamic": 0.02,
    "pb": 0.02,
    "total_mv": 0.01,
    "circ_mv": 0.01,
}

FIN_INDICATORS: dict[str, dict[str, Any]] = {
    "eps_basic": {
        "label": "基本每股收益",
        "unit": "元/股",
        "definition": "基本每股收益=归母净利润/加权平均股本（累计）",
        "tol": 0.03,
    },
    "roe_weighted": {
        "label": "加权净资产收益率",
        "unit": "%",
        "definition": "加权平均净资产收益率（累计）",
        "tol": 0.06,
    },
    "gross_margin": {
        "label": "销售毛利率",
        "unit": "%",
        "definition": "销售毛利率=毛利/营业收入（累计）",
        "tol": 0.03,
    },
    "net_margin": {
        "label": "销售净利率",
        "unit": "%",
        "definition": "销售净利率=净利润/营业收入（累计）",
        "tol": 0.03,
    },
    "debt_ratio": {
        "label": "资产负债率",
        "unit": "%",
        "definition": "资产负债率=总负债/总资产（期末）",
        "tol": 0.01,
    },
    "revenue": {
        "label": "营业总收入",
        "unit": "元",
        "definition": "合并报表营业总收入（累计）",
        "tol": 0.01,
    },
    "net_profit_parent": {
        "label": "归母净利润",
        "unit": "元",
        "definition": "归属于母公司股东的净利润（累计）",
        "tol": 0.02,
    },
    "bvps_adjusted": {
        "label": "每股净资产(调整后)",
        "unit": "元/股",
        "definition": "每股净资产=期末归母权益/期末股本（调整后口径）",
        "tol": 0.02,
    },
    "bvps": {
        "label": "每股净资产",
        "unit": "元/股",
        "definition": "每股净资产=期末归母权益/期末股本",
        "tol": 0.02,
    },
}

# Only these are cross-checked; the rest are display-only, because their
# definitions differ across vendors or only one vendor provides them.
FIN_COMPARABLE = ("eps_basic", "roe_weighted", "gross_margin", "net_margin", "debt_ratio")
FIN_ORDER = (
    "revenue",
    "net_profit_parent",
    "eps_basic",
    "roe_weighted",
    "gross_margin",
    "net_margin",
    "debt_ratio",
    "bvps_adjusted",
    "bvps",
)


def _day(as_of: str | None) -> str:
    return (as_of or "")[:10]


def _parse_dt(value: str | None) -> datetime | None:
    """Parse only timestamps that carry a time-of-day; date-only values are not
    comparable to intraday snapshots and must not raise."""
    text = str(value or "")
    if "T" not in text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone(timedelta(hours=8)))
    return parsed


def compare(
    primary: dict[str, Any],
    secondary: dict[str, Any],
    *,
    primary_as_of: str | None = None,
    secondary_as_of: str | None = None,
    tolerances: dict[str, float] | None = None,
    max_gap_seconds: int = 300,
) -> dict[str, Any]:
    tolerances = tolerances or FIELDS
    if (
        primary_as_of
        and secondary_as_of
        and _day(primary_as_of) != _day(secondary_as_of)
    ):
        return {
            "status": "as_of_mismatch",
            "reason": (
                f"主源日期 {_day(primary_as_of)} 与次源日期 {_day(secondary_as_of)} 不同，未比较"
            ),
            "checked": [],
            "conflicts": [],
            "missing": [],
        }

    primary_dt, secondary_dt = _parse_dt(primary_as_of), _parse_dt(secondary_as_of)
    time_note = None
    gap: float | None = None
    if primary_dt and secondary_dt:
        gap = abs((primary_dt - secondary_dt).total_seconds())
        if gap > max_gap_seconds:
            return {
                "status": "time_mismatch",
                "reason": (
                    f"两源时点相差 {int(gap)} 秒（上限 {max_gap_seconds} 秒），盘中价格不可比"
                ),
                "gap_seconds": int(gap),
                "checked": [],
                "conflicts": [],
                "missing": [],
            }
    elif primary_as_of or secondary_as_of:
        time_note = "至少一方只提供日期、不提供时分，按同日比较"
    else:
        time_note = "两源都未提供可解析的数据时点"

    effective = dict(tolerances)
    if gap is not None and gap > 5:
        # Cumulative intraday fields move between two snapshots; a 30-second
        # gap can add real volume. Compare prices, not flow, under that gap.
        for field in ("volume", "amount", "turnover_rate"):
            effective.pop(field, None)

    checked: list[str] = []
    conflicts: list[dict[str, Any]] = []
    missing: list[str] = []

    for field, tol in effective.items():
        a = primary.get(field)
        b = secondary.get(field)
        if a is None and b is None:
            continue
        if a is None or b is None:
            missing.append(field)
            continue
        checked.append(field)
        base = max(abs(float(a)), abs(float(b)), 1e-9)
        diff = abs(float(a) - float(b)) / base
        if diff > tol:
            conflicts.append(
                {
                    "field": field,
                    "primary": a,
                    "secondary": b,
                    "diff_pct": round(diff * 100, 4),
                    "tolerance_pct": round(tol * 100, 2),
                }
            )

    if conflicts:
        status = "conflict"
    elif checked and missing:
        status = "partial"
    elif checked:
        status = "ok"
    else:
        status = "no_overlap"

    # A comparison whose timestamps are not both known is not full evidence.
    if time_note and status == "ok":
        status = "partial"

    result = {
        "status": status,
        "checked": checked,
        "conflicts": conflicts,
        "missing": missing,
    }
    if time_note:
        result["time_note"] = time_note
    return result


def compare_financials(
    primary: dict[str, Any], secondary: dict[str, Any]
) -> dict[str, Any]:
    """Compare only canonical indicators whose definitions match exactly."""
    p_ind = primary.get("indicators", {})
    s_ind = secondary.get("indicators", {})
    checked: list[str] = []
    conflicts: list[dict[str, Any]] = []
    missing: list[str] = []
    skipped: list[dict[str, Any]] = []

    for key in FIN_COMPARABLE:
        p = p_ind.get(key)
        s = s_ind.get(key)
        if p is None and s is None:
            continue
        if p is None or s is None:
            missing.append(key)
            continue
        if not p.get("definition") or not s.get("definition"):
            skipped.append(
                {
                    "indicator": key,
                    "reason": "definition_missing",
                    "primary_definition": p.get("definition"),
                    "secondary_definition": s.get("definition"),
                }
            )
            continue
        if p.get("definition") != s.get("definition"):
            skipped.append(
                {
                    "indicator": key,
                    "reason": "definition_differs",
                    "primary_definition": p.get("definition"),
                    "secondary_definition": s.get("definition"),
                }
            )
            continue

        p_vals = p.get("values", {})
        s_vals = s.get("values", {})
        periods = [
            period
            for period in p_vals
            if period in s_vals and p_vals[period] is not None and s_vals[period] is not None
        ]
        p_only = [x for x in p_vals if x not in s_vals and p_vals[x] is not None]
        s_only = [x for x in s_vals if x not in p_vals and s_vals[x] is not None]
        one_sided_none = any(
            (p_vals[p] is None) != (s_vals[p] is None)
            for p in set(p_vals) & set(s_vals)
        )
        if p_only or s_only or one_sided_none:
            missing.append(f"{key}(period_gap)")
        if not periods:
            missing.append(key)
            continue

        tol = FIN_INDICATORS[key]["tol"]
        label = FIN_INDICATORS[key]["label"]
        unit = FIN_INDICATORS[key]["unit"]
        for period in periods:
            field = f"{key}@{period}"
            checked.append(field)
            a, b = float(p_vals[period]), float(s_vals[period])
            diff = abs(a - b) / max(abs(a), abs(b), 1e-9)
            if diff > tol:
                conflicts.append(
                    {
                        "field": field,
                        "label": label,
                        "unit": unit,
                        "period": period,
                        "primary": a,
                        "secondary": b,
                        "diff_pct": round(diff * 100, 4),
                        "tolerance_pct": round(tol * 100, 2),
                    }
                )

    if conflicts:
        status = "conflict"
    elif checked and (missing or skipped):
        status = "partial"
    elif checked:
        status = "ok"
    else:
        status = "no_overlap"

    result = {
        "status": status,
        "checked": checked,
        "conflicts": conflicts,
        "missing": missing,
        "skipped": skipped,
    }
    return result
