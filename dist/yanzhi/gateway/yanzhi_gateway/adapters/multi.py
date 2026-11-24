"""Failover plus cross-check across quote sources.

The first source that answers becomes the primary. Every other source that
answers is compared field by field, and the result travels in provenance.
A fallback is always marked degraded with the reason it fell back.
"""

from __future__ import annotations

from ..crosscheck import compare, compare_financials
from ..utils import sanitize_error
from .base import AdapterError, AdapterResult, DataAdapter

PRICE_FIELDS = ("price", "change_pct", "open", "high", "low", "prev_close")


def _comparable_quotes(primary: dict, secondary: dict) -> tuple[dict, dict]:
    """Drop fields whose definitions differ so they are not reported as agreement."""
    a, b = dict(primary), dict(secondary)
    if a.get("pe_kind") != "dynamic" or b.get("pe_kind") != "dynamic":
        a.pop("pe_dynamic", None)
        b.pop("pe_dynamic", None)
    if a.get("price_kind") != b.get("price_kind"):
        for field in PRICE_FIELDS:
            a.pop(field, None)
            b.pop(field, None)
    return a, b


class MultiSourceAdapter(DataAdapter):
    name = "multi"

    def __init__(self, primary: DataAdapter, secondaries: list[DataAdapter]) -> None:
        self.primary = primary
        self.secondaries = secondaries
        self.sources = [primary, *secondaries]

    def get_quote(self, symbol: str) -> AdapterResult:
        failures: list[str] = []
        served: AdapterResult | None = None
        serving: DataAdapter | None = None

        for source in self.sources:
            try:
                served = source.get_quote(symbol)
                serving = source
                break
            except AdapterError as exc:
                failures.append(f"{source.name}: {sanitize_error(exc)}")

        if served is None or serving is None:
            raise AdapterError("all quote sources failed: " + " | ".join(failures))

        cross_check: dict | None = None
        fallback: dict | None = None
        for source in self.sources:
            if source is serving:
                continue
            try:
                other = source.get_quote(symbol)
            except AdapterError as exc:
                fallback = fallback or {
                    "status": "unavailable",
                    "secondary_source": source.name,
                    "reason": sanitize_error(exc),
                }
                continue
            a, b = _comparable_quotes(served.data, other.data)
            candidate = compare(
                a,
                b,
                primary_as_of=served.as_of,
                secondary_as_of=other.as_of,
            )
            candidate["secondary_source"] = source.name
            candidate["secondary_endpoint"] = other.endpoint
            candidate["secondary_as_of"] = other.as_of
            acceptable = candidate["status"] in {"ok", "conflict"} or (
                candidate["status"] == "partial" and not candidate.get("time_note")
            )
            if acceptable:
                cross_check = candidate
                break
            fallback = fallback or candidate

        if cross_check is None:
            cross_check = fallback or {
                "status": "unavailable",
                "reason": "no second source configured",
            }

        served.cross_check = cross_check
        if failures:
            served.degraded = True
            served.degraded_reason = (
                f"primary source failed, served by {serving.name}: " + " | ".join(failures)
            )
        return served

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        failures: list[str] = []
        for source in self.sources:
            try:
                served = (
                    source.get_profile(symbol, as_of)
                    if as_of else source.get_profile(symbol)
                )
            except AdapterError as exc:
                failures.append(f"{source.name}: {sanitize_error(exc)}")
                continue
            if failures:
                served.degraded = True
                served.degraded_reason = (
                    f"profile served by {source.name}; earlier sources failed: "
                    + " | ".join(failures)
                )
            served.cross_check = {
                "status": "unavailable",
                "reason": "profile fields are not cross-checked yet",
            }
            return served
        raise AdapterError("all profile sources failed: " + " | ".join(failures))

    def get_financials(
        self, symbol: str, periods: int = 4, as_of: str = ""
    ) -> AdapterResult:
        failures: list[str] = []
        served: AdapterResult | None = None
        serving: DataAdapter | None = None
        unverified: tuple[DataAdapter, AdapterResult] | None = None

        for source in self.sources:
            try:
                result = (
                    source.get_financials(symbol, periods, as_of)
                    if as_of else source.get_financials(symbol, periods)
                )
            except AdapterError as exc:
                failures.append(f"{source.name}: {sanitize_error(exc)}")
                continue
            if not result.identity_verified:
                unverified = unverified or (source, result)
                continue
            served = result
            serving = source
            break

        if served is None or serving is None:
            if unverified is not None:
                source, result = unverified
                result.degraded = True
                result.degraded_reason = (
                    f"所有可验证身份的财报源均失败；使用 {source.name} 数据，"
                    "但其回包无法验证证券身份，请谨慎参考。"
                )
                result.cross_check = {
                    "status": "unavailable",
                    "reason": f"{source.name} 回包无法验证证券身份，未计入双源证据",
                }
                return result
            raise AdapterError("all financial sources failed: " + " | ".join(failures))

        cross_check: dict | None = None
        fallback: dict | None = None
        for source in self.sources:
            if source is serving:
                continue
            try:
                other = (
                    source.get_financials(symbol, periods, as_of)
                    if as_of else source.get_financials(symbol, periods)
                )
            except AdapterError as exc:
                fallback = fallback or {
                    "status": "unavailable",
                    "secondary_source": source.name,
                    "reason": sanitize_error(exc),
                }
                continue
            if not other.identity_verified:
                fallback = {
                    "status": "unavailable",
                    "secondary_source": source.name,
                    "reason": "回包无法验证证券身份，未计入双源证据",
                }
                continue
            primary_scope = (served.fields or {}).get("reporting_scope")
            secondary_scope = (other.fields or {}).get("reporting_scope")
            if primary_scope != "合并报表" or secondary_scope != "合并报表":
                fallback = {
                    "status": "unavailable",
                    "secondary_source": source.name,
                    "reason": "报表合并范围未确认，未计入双源证据",
                }
                continue
            candidate = compare_financials(served.data, other.data)
            candidate["secondary_source"] = source.name
            candidate["secondary_endpoint"] = other.endpoint
            candidate["secondary_as_of"] = other.as_of
            acceptable = candidate["status"] in {"ok", "conflict"} or (
                candidate["status"] == "partial" and not candidate.get("time_note")
            )
            if acceptable:
                cross_check = candidate
                break
            fallback = fallback or candidate

        if cross_check is None:
            cross_check = fallback or {
                "status": "unavailable",
                "reason": "no second source configured",
            }

        served.cross_check = cross_check
        if failures:
            served.degraded = True
            served.degraded_reason = (
                f"primary source failed, served by {serving.name}: " + " | ".join(failures)
            )
        return served
