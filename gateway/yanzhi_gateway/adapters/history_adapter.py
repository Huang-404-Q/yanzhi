"""Daily history: Eastmoney primary, Sina fallback, overlap cross-checked.

Volume is normalised to shares everywhere. Sina's history has no security code
column, so it is only accepted as a fallback with a degraded flag; when both
sources answer, overlapping closes/volumes are compared as identity evidence.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta

from ..provenance import CST
from ..utils import clean_text, resolve_symbol, sanitize_error, to_number
from .base import AdapterError, AdapterResult, DataAdapter

TOL_CLOSE = 0.005
TOL_FLOW = 0.01


class HistoryAdapter(DataAdapter):
    name = "history"

    def get_history(self, symbol: str, days: int = 120) -> AdapterResult:
        sec = resolve_symbol(symbol)
        errors: list[str] = []
        em_rows = None
        sina_rows = None

        try:
            em_rows = self._eastmoney(sec, days)
        except AdapterError as exc:
            errors.append(f"eastmoney: {sanitize_error(exc)}")
        try:
            sina_rows = self._sina(sec, days)
        except AdapterError as exc:
            errors.append(f"sina: {sanitize_error(exc)}")

        if not em_rows and not sina_rows:
            raise AdapterError("all history sources failed: " + " | ".join(errors))

        em_rows, sina_rows, unsettled_today = _align_unsettled_today(em_rows, sina_rows)
        # Slice only after alignment: dropping today first must not consume the
        # last slot and silently lose the oldest completed session.
        em_rows = (em_rows or [])[-days:]
        sina_rows = (sina_rows or [])[-days:]
        primary = em_rows or sina_rows
        source = "eastmoney" if em_rows else "sina"
        endpoint = "akshare:stock_zh_a_hist_em" if em_rows else "akshare:stock_zh_a_hist_sina"
        degraded = not em_rows
        reason = ""
        if degraded:
            reason = "东财历史不可用，使用新浪历史；新浪回包没有证券代码，身份未验证，仅作参考。"

        cross_check: dict = {"status": "unavailable", "reason": "single source"}
        if em_rows and sina_rows:
            cross_check = _compare_history(em_rows, sina_rows, window=days)
            if cross_check["status"] in {"ok", "partial", "conflict"}:
                cross_check["secondary_source"] = "sina"
                cross_check["secondary_endpoint"] = "akshare:stock_zh_a_hist_sina"
                cross_check["secondary_as_of"] = sina_rows[-1]["date"]

        missing_close = sum(1 for row in primary if not _valid_close(row.get("close")))
        # Eastmoney's 股票代码 column is filled from the request by AKShare, so it
        # cannot prove identity by itself. Only an agreeing second source can —
        # and only a checked CLOSE price proves it; a matching volume alone can
        # coincide across suspended/empty rows and must not count as identity.
        identity_verified = (
            cross_check.get("status") in {"ok", "partial"}
            and not cross_check.get("conflicts")
            and int(cross_check.get("price_checked") or 0) >= 1
            and int(cross_check.get("one_sided_close") or 0) == 0
            and not cross_check.get("primary_missing")
            and missing_close == 0
        )
        if unsettled_today:
            degraded = True
            reason = "；".join(
                part
                for part in (
                    reason,
                    f"{unsettled_today} 两源收盘尚未对齐，已暂不纳入回测",
                )
                if part
            )
        if not identity_verified:
            degraded = True
            reason = "；".join(
                part
                for part in (
                    reason,
                    "历史回包存在缺失/无效收盘价，不能作为已验证序列" if missing_close else "",
                    "历史回包身份未能独立验证（缺第二源或两源不一致），仅作参考",
                )
                if part
            )
        return AdapterResult(
            data={
                "symbol": sec.code,
                "days": primary,
                "missing_close_days": missing_close,
                "primary_missing_days": cross_check.get("primary_missing") or [],
                "unsettled_today_dropped": unsettled_today or None,
                "return_basis": "最近 N 个已收盘交易日；盘中未收盘的当日行已剔除，缺收盘日保留标记而不插值",
            },
            source=source,
            endpoint=endpoint,
            as_of=primary[-1]["date"],
            unit="CNY",
            fields={
                "price": {"unit": "CNY"},
                "volume": {"unit": "shares"},
                "amount": {"unit": "CNY"},
                "identity_basis": "numeric_overlap" if identity_verified else "unverified",
            },
            cross_check=cross_check,
            degraded=degraded,
            degraded_reason=reason,
            identity_verified=identity_verified,
        )

    def _eastmoney(self, sec, days: int) -> list[dict]:
        try:
            import akshare as ak
        except Exception as exc:
            raise AdapterError("akshare is not installed") from exc
        end = datetime.now(CST)
        # Generous calendar buffer: suspensions/holidays can make N trading days
        # span far more than 2N calendar days.
        # Long suspensions can gap years; fetch a wide calendar window and slice
        # to the last N traded sessions afterwards.
        start = end - timedelta(days=max(days * 10, 3650))
        try:
            frame = ak.stock_zh_a_hist_em(
                symbol=sec.code,
                period="daily",
                start_date=start.strftime("%Y%m%d"),
                end_date=end.strftime("%Y%m%d"),
                adjust="",
            )
        except Exception as exc:
            raise AdapterError(f"eastmoney history failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError("eastmoney history is empty")
        if "股票代码" not in frame.columns:
            raise AdapterError("eastmoney history has no 股票代码 column")
        codes = frame["股票代码"].astype(str)
        if set(codes.unique()) != {sec.code}:
            raise AdapterError(
                f"eastmoney history returned rows for {sorted(set(codes.unique()))}, "
                f"requested {sec.code}"
            )
        rows = []
        for _, row in frame.iterrows():
            rows.append(
                {
                    "date": str(row.get("日期"))[:10],
                    "open": to_number(row.get("开盘")),
                    "high": to_number(row.get("最高")),
                    "low": to_number(row.get("最低")),
                    "close": to_number(row.get("收盘")),
                    "volume": _scale(row.get("成交量"), 100),  # 手 -> 股
                    "amount": to_number(row.get("成交额")),
                    "turnover": to_number(row.get("换手率")),
                }
            )
        return _drop_partial_today(_clean_rows([r for r in rows if _is_traded(r)]))

    def _sina(self, sec, days: int) -> list[dict]:
        try:
            import akshare as ak
        except Exception as exc:
            raise AdapterError("akshare is not installed") from exc
        try:
            frame = ak.stock_zh_a_hist_sina(symbol=f"{sec.prefix}{sec.code}")
        except Exception as exc:
            raise AdapterError(f"sina history failed: {exc}") from exc
        if frame is None or frame.empty:
            raise AdapterError("sina history is empty")
        rows = []
        for _, row in frame.iterrows():
            rows.append(
                {
                    "date": str(row.get("date"))[:10],
                    "open": to_number(row.get("open")),
                    "high": to_number(row.get("high")),
                    "low": to_number(row.get("low")),
                    "close": to_number(row.get("close")),
                    "volume": to_number(row.get("volume")),
                    "amount": to_number(row.get("amount")),
                    "turnover": _turnover(row.get("turnover")),
                }
            )
        return _drop_partial_today(_clean_rows([r for r in rows if _is_traded(r)]))

    def get_quote(self, symbol: str) -> AdapterResult:
        raise AdapterError("history adapter only supports daily history")

    def get_profile(self, symbol: str) -> AdapterResult:
        raise AdapterError("history adapter only supports daily history")

    def get_financials(self, symbol: str, periods: int = 4) -> AdapterResult:
        raise AdapterError("history adapter only supports daily history")


def _turnover(value):
    number = to_number(value)
    if number is None:
        return None
    # Sina reports turnover as a fraction of float shares, including values > 1.
    return round(number * 100, 4)


def _align_unsettled_today(
    em: list[dict] | None, sina: list[dict] | None, now: datetime | None = None
) -> tuple[list[dict] | None, list[dict] | None, str]:
    """During 15:30–16:00, drop today from both if only one side has it.

    Otherwise a lagging source would be reported as "missing a trading day" or
    would let the other side's intraday print through.
    """
    if not em or not sina:
        return em, sina, ""
    current = now or datetime.now(CST)
    if current.weekday() >= 5 or not ((15, 30) <= (current.hour, current.minute) < (16, 0)):
        return em, sina, ""
    today = current.date().isoformat()
    has_em = any(str(row.get("date")) == today for row in em)
    has_sina = any(str(row.get("date")) == today for row in sina)
    if has_em != has_sina:
        em = [row for row in em if str(row.get("date")) != today]
        sina = [row for row in sina if str(row.get("date")) != today]
        return em, sina, today
    return em, sina, ""


def _is_traded(row: dict) -> bool:
    """Keep incomplete rows; drop only explicit zero-volume/zero-amount placeholders.

    A row with a missing close must survive so the backtest can reject the gap,
    not disappear as if it were a suspension.
    """
    volume = to_number(row.get("volume"))
    amount = to_number(row.get("amount"))
    if volume is None and amount is None:
        return True
    if (volume is not None and volume > 0) or (amount is not None and amount > 0):
        return True
    # No positive volume/amount: explicit zero on either side is a suspension
    # placeholder when a close exists; an incomplete row without a close must
    # survive so the backtest can reject the gap.
    if volume == 0 or amount == 0:
        return not _valid_close(row.get("close"))
    return True


def _valid_close(value) -> bool:
    number = to_number(value)
    return number is not None and math.isfinite(number) and number > 0


def _drop_partial_today(rows: list[dict], now: datetime | None = None) -> list[dict]:
    """Drop today's bar while the session is still open.

    Intraday history endpoints can return today's unfinished bar; treating its
    current price as a close would let the backtest "execute" at a close that
    has not happened yet.
    """
    current = now or datetime.now(CST)
    today = current.date().isoformat()
    # Future-dated rows are never valid, whatever the time of day.
    rows = [row for row in rows if str(row.get("date") or "") <= today]
    # Data captured near the close can still be an intraday sample; only trust
    # today's row after a 15:30 settlement buffer.
    if (current.hour, current.minute) < (15, 30):
        rows = [row for row in rows if str(row.get("date") or "") != today]
    return rows


def _clean_rows(rows: list[dict]) -> list[dict]:
    by_date: dict[str, dict] = {}
    for row in rows:
        date = str(row.get("date") or "")
        try:
            from datetime import datetime as _dt

            _dt.strptime(date, "%Y-%m-%d")
        except ValueError:
            continue
        by_date[date] = row
    return [by_date[d] for d in sorted(by_date)]


def _scale(value, factor: float):
    number = to_number(value)
    return None if number is None else number * factor


def _compare_history(em: list[dict], sina: list[dict], window: int | None = None) -> dict:
    by_date = {row["date"]: row for row in sina}
    checked, conflicts, missing = [], [], []
    price_checked = 0
    flow_checked = 0
    one_sided_close = 0
    for row in em:
        other = by_date.get(row["date"])
        if not other:
            missing.append(row["date"])
            continue
        if (row.get("close") is None) != (other.get("close") is None):
            one_sided_close += 1
        for field, tol in (("close", TOL_CLOSE), ("volume", TOL_FLOW), ("amount", TOL_FLOW)):
            a, b = row.get(field), other.get(field)
            if a is None or b is None:
                continue
            key = f"{field}@{row['date']}"
            checked.append(key)
            if field == "close":
                price_checked += 1
            else:
                flow_checked += 1
            den = max(abs(float(a)), abs(float(b)))
            diff = 0.0 if den == 0 else abs(float(a) - float(b)) / den
            if diff > tol:
                conflicts.append(
                    {
                        "field": key,
                        "primary": a,
                        "secondary": b,
                        "diff_pct": round(diff * 100, 4),
                        "tolerance_pct": round(tol * 100, 2),
                    }
                )
    # A date the second source has inside the primary's range but the primary
    # omits means the primary series has a hole; backtest windows must not
    # silently compress it into one interval.
    em_dates = {row["date"] for row in em}
    # Define the comparison window as the last `days` dates of the union, not
    # of either side alone: when one source is stale it backfills old dates that
    # are outside the window, while a genuine missing first day sits inside it.
    span = window or max(len(em), len(sina))
    union = sorted(em_dates | set(by_date))
    window_dates = set(union[-span:])
    primary_missing = sorted(d for d in window_dates if d not in em_dates)
    reason_parts = []
    if conflicts:
        status = "conflict"
    elif price_checked:
        status = "partial" if (missing or one_sided_close or primary_missing) else "ok"
        if missing:
            reason_parts.append(f"{len(missing)} 个主源日期在第二源缺失")
        if one_sided_close:
            reason_parts.append(f"{one_sided_close} 个重叠日只有一侧有收盘价")
        if primary_missing:
            reason_parts.append(f"主源缺少 {len(primary_missing)} 个第二源有数据的交易日")
        reason_parts.append(f"核对 {price_checked} 个同日收盘价")
    elif checked:
        # Volumes/amounts may match while every close is absent on one side;
        # that is not price identity evidence.
        status = "partial"
        reason_parts.append("两源重叠日期没有可比的收盘价，仅核对到成交量/成交额")
    else:
        status = "no_overlap"
        reason_parts.append("两源没有可比的同日收盘价")
    return {
        "status": status,
        "reason": "；".join(reason_parts),
        "checked": checked,
        "price_checked": price_checked,
        "flow_checked": flow_checked,
        "one_sided_close": one_sided_close,
        "primary_missing": primary_missing,
        "conflicts": conflicts,
        "missing": missing,
    }
