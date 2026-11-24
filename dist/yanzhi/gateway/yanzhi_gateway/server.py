"""MCP server for the YanZhi data gateway.

One server instead of five: adapters, cache, provenance and run manifests live
behind a small set of tools. Every response carries where its numbers came from
and what the run could verify.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import threading
from datetime import datetime
from functools import wraps
from typing import Any, Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.utilities.func_metadata import ArgModelBase
from mcp.types import CallToolResult, TextContent
from pydantic import ConfigDict

# Reject misspelled/unknown tool arguments instead of silently dropping them and
# using a default (e.g. `fee_bp` must not quietly become fee_bps=5).
ArgModelBase.model_config = ConfigDict(
    arbitrary_types_allowed=True, extra="forbid", strict=True
)

from .adapters.announcement_adapter import AnnouncementAdapter
from .adapters.base import AdapterError, AdapterResult
from .adapters.history_adapter import HistoryAdapter
from .backtest import parameter_sweep as compute_parameter_sweep
from .rotation import run_rotation as compute_rotation
from .backtest import run_backtest as compute_backtest
from .cache import SqliteCache
from .decisions import DecisionStore, evaluate_decision, summarize as summarize_decisions
from .indices import get_index_history
from .provenance import CST, Provenance, RunManifest, make_envelope, now_cst
from .registry import get_adapter
from .utils import SymbolError, resolve_symbol, sanitize_error

mcp = MCPServer("yanzhi-data")


def _mcp_tool(fn):
    """Register an MCP tool that reports structured errors as tool errors.

    Returning {"error": ...} normally would be a successful tool result on the
    wire (isError=false); clients would treat bad parameters as data. The
    original function stays the module-level name so internal callers and tests
    still get the dict.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:
            # Unexpected failures (e.g. a locked SQLite cache) must still be
            # recorded in the run manifest, not only surfaced by the SDK.
            symbol = str(kwargs.get("symbol") or (args[0] if args else ""))
            run_id = str(kwargs.get("run_id") or "")
            error = _error(
                fn.__name__,
                symbol,
                {k: v for k, v in kwargs.items() if k not in {"symbol", "run_id"}},
                exc,
                run_id=run_id,
            )
            return CallToolResult(
                content=[
                    TextContent(
                        type="text", text=json.dumps(error, ensure_ascii=False)
                    )
                ],
                structuredContent=error,
                isError=True,
            )
        if isinstance(result, dict) and result.get("error"):
            return CallToolResult(
                content=[
                    TextContent(
                        type="text", text=json.dumps(result, ensure_ascii=False)
                    )
                ],
                structuredContent=result,
                isError=True,
            )
        return result

    mcp.tool()(wrapper)
    return fn

_cache = SqliteCache()
_decision_store = DecisionStore()
_manifests: dict[str, RunManifest] = {}
_run_payloads: dict[str, list[dict[str, Any]]] = {}
_current_run_id = ""
_run_lock = threading.RLock()


def _start_run() -> RunManifest:
    """Each analysis gets its own manifest so overlapping runs cannot mix."""
    global _current_run_id
    manifest = RunManifest()
    with _run_lock:
        _manifests[manifest.run_id] = manifest
        _current_run_id = manifest.run_id
        if len(_manifests) > 20:
            for old in list(_manifests)[: len(_manifests) - 20]:
                _manifests.pop(old, None)
                _run_payloads.pop(old, None)
    return manifest


def _json_safe(value: Any) -> Any:
    """Replace non-finite floats so manifests/archives stay strict JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _record_payload(run_id: str, tool: str, args: dict[str, Any], envelope: dict[str, Any]) -> None:
    rid = run_id or _current_run_id
    _run_payloads.setdefault(rid, []).append(
        {"tool": tool, "args": args, "envelope": envelope}
    )


def _manifest_for(run_id: str = "") -> RunManifest:
    if run_id:
        existing = _manifests.get(run_id)
        if existing is not None:
            return existing
        # An evicted/unknown run must not borrow the current one: create an empty
        # manifest under that id so the caller sees zero calls, not foreign ones.
        manifest = RunManifest()
        manifest.run_id = run_id
        manifest.rebuilt = True
        _manifests[run_id] = manifest
        return manifest
    return _manifests.get(_current_run_id) or _start_run()


_start_run()
_adapter = get_adapter()
# Resolved per call so YANZHI_ADAPTER=fixture actually reaches history/backtest
# instead of quietly querying live sources. Tests may still inject an adapter.
_history_adapter: Any = None
_announcement_adapter = AnnouncementAdapter()


def _history_source():
    if _history_adapter is not None:
        return _history_adapter
    if getattr(_adapter, "name", "") == "fixture":
        # auto mode falls back to fixture when akshare is missing; history must
        # follow that route instead of quietly querying live sources.
        return _adapter
    if (os.environ.get("YANZHI_ADAPTER") or "auto").lower() == "fixture":
        from .adapters.fixture import FixtureAdapter

        return FixtureAdapter()
    return HistoryAdapter()

TTL = {
    "quote": 60,
    "profile": 86_400,
    "financials": 21_600,
    "history": 3_600,
    "announcements": 3_600,
}
STALE_MAX = {
    "quote": 86_400,
    "profile": 604_800,
    "financials": 2_592_000,
    "history": 604_800,
    "announcements": 604_800,
}
SCHEMA_VERSION = "v13"  # bump when cache payload semantics change; older entries are untrusted


def adapter_fingerprint(adapter) -> str:
    """Cache identity: route, adapter classes, schema version, credential scope.

    Names alone are not enough: two same-named routes with different classes or
    credentials must not share cached data or old validation evidence.
    """
    sources = getattr(adapter, "sources", None) or [adapter]
    route = ">".join(source.name for source in sources)
    token = os.environ.get("YANZHI_TUSHARE_TOKEN") or ""
    token_scope = f"|tk:{hashlib.sha256(token.encode()).hexdigest()[:8]}" if token else ""
    return f"{adapter.name}@{SCHEMA_VERSION}[{route}{token_scope}]"


def _security_id(value: Any) -> str | None:
    try:
        return resolve_symbol(str(value or "")).canonical
    except SymbolError:
        return None


def _history_cache_crossed_close(
    payload: dict[str, Any], now: datetime | None = None
) -> bool:
    """True when a history cache was written before a close that has since passed.

    Before 15:30 history legitimately ends at the previous close; after the
    settlement buffer, a payload written earlier may predate the final print.
    """
    current = now or datetime.now(CST)
    dropped = (payload.get("data") or {}).get("unsettled_today_dropped")
    if dropped and str(dropped) < current.date().isoformat():
        # A previous day's unsettled snapshot is stale for good, even before
        # today's settlement window.
        return True
    if current.weekday() >= 5 or (current.hour, current.minute) < (15, 30):
        # Before settlement, history legitimately ends at the previous close.
        return False
    settle = current.replace(hour=15, minute=30, second=0, microsecond=0)
    if current < current.replace(hour=16, minute=0, second=0, microsecond=0):
        # Settlement window: never serve a cached window; sources may still be
        # publishing today's final close.
        return True
    if (payload.get("data") or {}).get("unsettled_today_dropped"):
        # This snapshot deliberately omitted an unsettled today; it must not be
        # served after settlement when both sources should have caught up.
        return True
    fetched = str(payload.get("fetched_at") or "")
    try:
        fetched_at = datetime.fromisoformat(fetched).astimezone(CST)
    except ValueError:
        return False
    # After 16:00, refresh anything written before then once.
    final = current.replace(hour=16, minute=0, second=0, microsecond=0)
    return fetched_at < final


def _payload_matches(payload: dict[str, Any], code: str) -> bool:
    data = payload.get("data")
    if not isinstance(data, dict):
        return False
    symbol = data.get("symbol")
    if symbol is not None and str(symbol) != code:
        return False
    return bool(payload.get("source")) and bool(payload.get("as_of") is not None)


def _cache_key(kind: str, canonical: str, variant: str) -> str:
    # History has its own adapter (and can be routed to fixture independently of
    # the quote route); keying it by _adapter would let one route's cached rows
    # be served as another route's evidence.
    source = _history_source() if kind == "history" else _adapter
    key = f"{kind}:{canonical}:{adapter_fingerprint(source)}"
    return key + (f":{variant}" if variant else "")


def _serve(
    tool: str,
    kind: str,
    symbol: str,
    loader: Callable[[], AdapterResult],
    args: dict[str, Any],
    variant: str = "",
    run_id: str = "",
) -> dict[str, Any]:
    sec = resolve_symbol(symbol)
    key = _cache_key(kind, sec.canonical, variant)
    adapter_degraded = getattr(_adapter, "degraded", False)
    adapter_reason = getattr(_adapter, "degraded_reason", "")
    cache_state = "miss"
    stale_age = 0.0

    cached = _cache.get(key)
    if cached is not None and (
        not _payload_matches(cached, sec.code)
        or (kind == "history" and _history_cache_crossed_close(cached))
    ):
        cached = None
    if cached is not None:
        payload = cached
        cache_state = "hit"
    else:
        try:
            result = loader()
        except AdapterError as exc:
            stale = _cache.get_stale(key)
            age = stale[1] if stale else 0.0
            if (
                stale is None
                or not _payload_matches(stale[0], sec.code)
                or age > STALE_MAX[kind]
                or (kind == "history" and _history_cache_crossed_close(stale[0]))
            ):
                raise
            payload, stale_age = stale
            cache_state = "stale"
            payload = {
                **payload,
                "degraded": True,
                "degraded_reason": (
                    f"实时源失败（{sanitize_error(exc)}）；返回 {int(age)} 秒前的缓存，"
                    "数字已过期，请勿当作实时行情。"
                ),
                "live_error": sanitize_error(exc),
            }
        else:
            identity_note = "" if result.identity_verified else "数据源回包无法验证证券身份，仅作参考。"
            reason = "；".join(
                part for part in (result.degraded_reason, identity_note) if part
            )
            # A non-identity-verified fresh response must not displace an older
            # response whose identity was verified: prefer the labelled stale one.
            stale = _cache.get_stale(key) if not result.identity_verified else None
            live_data = result.data or {}
            stale_data = (stale[0].get("data") or {}) if stale else {}
            live_gap = bool(live_data.get("primary_missing_days")) or int(
                live_data.get("missing_close_days") or 0
            ) > 0
            stale_as_of = str(stale[0].get("as_of") or "") if stale is not None else ""
            live_short = bool(stale) and len(live_data.get("days") or []) < len(
                stale_data.get("days") or []
            )
            stale_gap = bool(stale_data.get("primary_missing_days")) or int(
                stale_data.get("missing_close_days") or 0
            ) > 0
            # A recovered adjusted series must not be replaced by an older
            # raw-fallback snapshot just because this round's second source was
            # unavailable: price basis is a stronger signal than identity.
            stale_fallback = str(stale_data.get("price_basis") or "") == "raw_fallback" or (
                str(stale_data.get("adjust_applied") or "") == "none"
                and str(stale_data.get("adjust") or "") in {"qfq", "hfq"}
            )
            live_fallback = str(live_data.get("price_basis") or "") == "raw_fallback" or (
                str(live_data.get("adjust_applied") or "") == "none"
                and str(live_data.get("adjust") or "") in {"qfq", "hfq"}
            )
            prefer_stale = (
                stale is not None
                and _payload_matches(stale[0], sec.code)
                and stale[1] <= STALE_MAX[kind]
                and (stale[0].get("fields") or {}).get("identity_verified", False)
                # Do not hide a newer/gapped/short live series behind older
                # verified data: a stale cache is not "more correct".
                and not live_gap
                and not live_short
                and not stale_gap
                and not (kind == "history" and _history_cache_crossed_close(stale[0]))
                and str(result.as_of) <= stale_as_of
                and not (stale_fallback and not live_fallback)
            )
            if prefer_stale:
                payload, stale_age = stale
                cache_state = "stale"
                payload = {
                    **payload,
                    "degraded": True,
                    "degraded_reason": (
                        "实时源本轮未能验证身份，使用过期缓存；"
                        "当次实时比对结果保留在 live_cross_check，未用于数据。"
                    ),
                    # Keep this attempt's live evidence even though its data was
                    # not adopted: evidence_digest must not hide a live conflict.
                    "live_cross_check": result.cross_check or {},
                    "live_source": result.source,
                }
            else:
                payload = {
                    "data": result.data,
                    "source": result.source,
                    "endpoint": result.endpoint,
                    "as_of": result.as_of,
                    "unit": result.unit,
                    "fields": {
                        **result.fields,
                        "identity_verified": result.identity_verified,
                    },
                    "cross_check": result.cross_check or {},
                    "degraded": result.degraded or not result.identity_verified,
                    "degraded_reason": reason,
                    "fetched_at": now_cst(),
                }
                ttl = TTL[kind]
                if payload.get("degraded") or not (
                    payload.get("fields") or {}
                ).get("identity_verified", False):
                    ttl = min(ttl, 300)  # let a recovered primary source retake the cache
                _cache.put(key, payload, ttl, result.source)

    # Identity is a property of the payload, not of the write path: enforce it on
    # cache hits and stale fallbacks too, including entries written by older builds.
    identity_verified = (payload.get("fields") or {}).get("identity_verified", False)
    if not identity_verified:
        note = "数据源回包无法验证证券身份，仅作参考。"
        reason = str(payload.get("degraded_reason") or "")
        payload = {
            **payload,
            "degraded": True,
            "degraded_reason": reason if note in reason else "；".join(
                part for part in (reason, note) if part
            ),
        }

    prov = Provenance(
        source=payload["source"],
        endpoint=payload["endpoint"],
        symbol=sec.code,
        as_of=payload["as_of"],
        fetched_at=payload.get("fetched_at", now_cst()),
        unit=payload.get("unit", ""),
        fields=payload.get("fields", {}),
        cache_hit=cache_state != "miss",
        cache_state=cache_state,
        stale_age_s=round(stale_age, 1),
        returned_at=now_cst(),
        degraded=adapter_degraded or bool(payload.get("degraded")),
        degraded_reason=adapter_reason or payload.get("degraded_reason", ""),
        cross_check=payload.get("cross_check") or {},
        live_cross_check=payload.get("live_cross_check") or {},
        live_source=payload.get("live_source", ""),
        live_error=payload.get("live_error", ""),
        unsettled_today_dropped=str(
            (payload.get("data") or {}).get("unsettled_today_dropped") or ""
        ),
    )
    envelope = make_envelope(
        payload["data"], prov, hash_exclude=("unsettled_today_dropped",)
    )
    recorded_args = {"symbol": sec.canonical, **args}
    with _run_lock:
        _manifest_for(run_id).record(tool, recorded_args, envelope)
        _record_payload(run_id, tool, recorded_args, envelope)
    return envelope


def _error(
    tool: str, symbol: str, args: dict[str, Any], exc: Exception, run_id: str = ""
) -> dict[str, Any]:
    code = "SYMBOL_ERROR" if isinstance(exc, SymbolError) else "SOURCE_ERROR"
    message = sanitize_error(exc) or exc.__class__.__name__
    recorded_symbol = _security_id(symbol) or symbol
    recorded_args = _json_safe({"symbol": recorded_symbol, **args})
    # Failed calls are part of the run too: keep the original arguments and the
    # error so an archive can explain a run that produced no numbers.
    with _run_lock:
        _manifest_for(run_id).record_error(tool, recorded_args, code)
        _record_payload(
            run_id,
            tool,
            recorded_args,
            {
                "error": message,
                "error_code": code,
                "symbol": recorded_symbol,
            },
        )
    return {
        "error": message,
        "error_code": code,
        "symbol": symbol,
        "hint": "把失败原因告诉用户，不要用记忆补全缺失数字。",
    }


@_mcp_tool
def get_quote(symbol: str, run_id: str = "") -> dict[str, Any]:
    """A股最新行情（价格、涨跌幅、成交额、换手率、PE/PB、市值）。

    symbol 支持 600519 / SH600519 / 600519.SH。返回 data + provenance；
    provenance.cross_check 说明两源核对结果，content_hash 用于数据比对。
    """
    try:
        sec = resolve_symbol(symbol)
        return _serve(
            "get_quote",
            "quote",
            sec.canonical,
            lambda: _adapter.get_quote(sec.canonical),
            args={},
            run_id=run_id,
        )
    except (SymbolError, AdapterError) as exc:
        return _error("get_quote", symbol, {}, exc, run_id=run_id)


@_mcp_tool
def get_profile(
    symbol: str, as_of: str = "", run_id: str = ""
) -> dict[str, Any]:
    """A股公司基本信息（名称、行业、上市时间、总股本/流通股本、市值）。

    `as_of` 只支持今天。公司概况/股本是当前快照，历史日期无法还原当时的
    简称、股本和市值，因此明确拒绝，不拿今天的数据冒充历史。
    """
    try:
        sec = resolve_symbol(symbol)
        as_of = (
            datetime.strptime(as_of, "%Y-%m-%d").date().isoformat()
            if as_of
            else now_cst()[:10]
        )
        if as_of < now_cst()[:10]:
            raise ValueError(
                "公司概况/股本是当前快照，不能用于历史 as_of；"
                "请改用带披露日的财报或公告"
            )
        return _serve(
            "get_profile",
            "profile",
            sec.canonical,
            lambda: _adapter.get_profile(sec.canonical),
            args={"as_of": as_of},
            variant=f"asof:{as_of}",
            run_id=run_id,
        )
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error("get_profile", symbol, {"as_of": as_of}, exc, run_id=run_id)


@_mcp_tool
def get_financials(
    symbol: str, periods: int = 4, as_of: str = "", run_id: str = ""
) -> dict[str, Any]:
    """A股财报摘要（最近 N 个报告期，累计口径，金额元）。

    `as_of` 非空时只返回该日**已披露**的报告期；无披露日期的行被丢弃并列入
    `undated_periods`，不会拿未来才公告的财报做历史复盘。
    """
    try:
        sec = resolve_symbol(symbol)
        n = max(1, min(int(periods), 12))
        as_of = (
            datetime.strptime(as_of, "%Y-%m-%d").date().isoformat()
            if as_of
            else ""
        )
        return _serve(
            "get_financials",
            "financials",
            sec.canonical,
            lambda: (
                _adapter.get_financials(sec.canonical, n, as_of)
                if as_of else _adapter.get_financials(sec.canonical, n)
            ),
            args={"periods": n, "as_of": as_of},
            variant=f"p{n}:asof:{as_of}" if as_of else f"p{n}",
            run_id=run_id,
        )
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error(
            "get_financials", symbol, {"periods": periods, "as_of": as_of}, exc,
            run_id=run_id,
        )


@_mcp_tool
def get_history(
    symbol: str, days: int = 120, adjust: str = "none", run_id: str = ""
) -> dict[str, Any]:
    """A股日线历史（东财为主、新浪兜底，重叠区间交叉校验）。成交量单位为股。"""
    try:
        sec = resolve_symbol(symbol)
        n = max(5, min(int(days), 500))
        adjust = (adjust or "none").lower()
        if adjust not in {"none", "qfq", "hfq"}:
            raise ValueError("adjust 只支持 none / qfq / hfq")
        result = _serve(
            "get_history",
            "history",
            sec.canonical,
            lambda: _history_source().get_history(sec.canonical, n, adjust),
            args={"days": n, "adjust": adjust},
            variant=f"d{n}:{adjust}",
            run_id=run_id,
        )
        if "data" in result:
            result["data"]["requested_days"] = int(days)
            result["data"]["days_clamped"] = n != int(days)
        return result
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error("get_history", symbol, {"days": days}, exc, run_id=run_id)
    except Exception as exc:
        return _error("get_history", symbol, {"days": days}, exc, run_id=run_id)


@_mcp_tool
def get_announcements(
    symbol: str, days: int = 90, as_of: str = "", run_id: str = ""
) -> dict[str, Any]:
    """A股公司公告（巨潮资讯，回包带证券代码校验）。

    `as_of` 非空时窗口截止该日，且只返回该日及之前已发布的公告。
    """
    try:
        sec = resolve_symbol(symbol)
        n = max(1, min(int(days), 365))
        as_of = (
            datetime.strptime(as_of, "%Y-%m-%d").date().isoformat()
            if as_of
            else ""
        )
        return _serve(
            "get_announcements",
            "announcements",
            sec.canonical,
            lambda: (
                _announcement_adapter.get_announcements(sec.canonical, n, as_of)
                if as_of else _announcement_adapter.get_announcements(sec.canonical, n)
            ),
            args={"days": n, "as_of": as_of},
            variant=f"d{n}:asof:{as_of}" if as_of else f"d{n}",
            run_id=run_id,
        )
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error(
            "get_announcements", symbol, {"days": days, "as_of": as_of}, exc,
            run_id=run_id,
        )


def _derived_envelope(
    tool: str,
    symbol: str,
    data: dict[str, Any],
    *,
    endpoint: str,
    as_of: str,
    formulas: dict[str, str],
    run_id: str,
    args: dict[str, Any] | None = None,
    hash_exclude: tuple[str, ...] = (),
    identity_verified: bool = False,
    live_cross_check: dict[str, Any] | None = None,
    live_source: str = "",
    live_error: str = "",
    degraded: bool = False,
    degraded_reason: str = "",
    cache_state: str = "miss",
    stale_age_s: float = 0.0,
    cross_check: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prov = Provenance(
        source="derived",
        endpoint=endpoint,
        symbol=resolve_symbol(symbol).code,
        as_of=as_of,
        fetched_at=now_cst(),
        returned_at=now_cst(),
        fields={"formulas": formulas, "identity_verified": identity_verified},
        cache_state=cache_state,
        stale_age_s=stale_age_s,
        degraded=degraded,
        degraded_reason=degraded_reason,
        cross_check=cross_check
        or {
            "status": "unavailable",
            "reason": "派生指标：核对状态见底层工具",
        },
        live_cross_check=live_cross_check or {},
        live_source=live_source,
        live_error=live_error,
    )
    recorded_args = {"symbol": resolve_symbol(symbol).canonical, **(args or {})}
    envelope = make_envelope(data, prov, hash_exclude=hash_exclude)
    with _run_lock:
        _manifest_for(run_id).record(tool, recorded_args, envelope)
        _record_payload(run_id, tool, recorded_args, envelope)
    return envelope


@_mcp_tool
def get_valuation(symbol: str, run_id: str = "") -> dict[str, Any]:
    """静态估值推导：静态 PE、PB 与盈利收益率，公式与输入全部公开。"""
    try:
        sec = resolve_symbol(symbol)
    except SymbolError as exc:
        return _error("get_valuation", symbol, {}, exc, run_id=run_id)

    quote = get_quote(sec.canonical, run_id=run_id)
    financials = get_financials(sec.canonical, 8, run_id=run_id)
    profile = get_profile(sec.canonical, run_id=run_id)
    if "error" in quote or "error" in financials:
        return _error(
            "get_valuation",
            symbol,
            {},
            AdapterError(
                f"行情或财报不可用：quote={quote.get('error', 'ok')}；"
                f"financials={financials.get('error', 'ok')}"
            ),
            run_id=run_id,
        )

    problems: list[str] = []
    for name, part in (("quote", quote), ("financials", financials), ("profile", profile)):
        if "error" in part:
            continue
        prov = part.get("provenance", {})
        if not (prov.get("fields") or {}).get("identity_verified", True):
            problems.append(f"{name}: identity unverified")
        if str((part.get("data") or {}).get("symbol")) != sec.code:
            problems.append(f"{name}: symbol mismatch")
    if problems:
        return _error(
            "get_valuation",
            symbol,
            {},
            AdapterError("输入身份未通过校验：" + "; ".join(problems)),
            run_id=run_id,
        )

    qd = quote["data"]
    fd = financials["data"]
    pd = (profile.get("data") or {}) if "error" not in profile else {}
    profile_state = "error" if "error" in profile else "ok"

    shares = pd.get("total_shares")
    share_basis = "profile.total_shares"
    market_cap = qd.get("total_mv")
    if market_cap is not None and market_cap <= 0:
        market_cap = None
    # Market cap and price come from the same quote snapshot, so their ratio is
    # a same-moment share count; never multiply an old price by a new share count.
    if not shares and market_cap and qd.get("price"):
        shares = market_cap / qd["price"]
        share_basis = "总市值 / 最新价（同一行情快照）"

    periods = fd.get("periods", [])
    annual_period = next((p for p in periods if str(p).endswith("1231")), "")
    version_conflicts = {str(p) for p in (fd.get("version_conflicts") or [])}
    annual_conflict = bool(annual_period) and annual_period in version_conflicts
    net_profit = None
    if annual_period:
        net_profit = (
            (fd.get("indicators", {}).get("net_profit_parent") or {})
            .get("values", {})
            .get(annual_period)
        )

    raw_pe = (
        market_cap / net_profit
        if market_cap and net_profit and net_profit > 0 and not annual_conflict
        else None
    )
    pe_static = round(raw_pe, 4) if raw_pe is not None else None
    earnings_yield = (
        round(100 * net_profit / market_cap, 4) if raw_pe is not None else None
    )

    bvps_item = (fd.get("indicators", {}).get("bvps_adjusted") or {}) or (
        fd.get("indicators", {}).get("bvps") or {}
    )
    bvps_values = bvps_item.get("values", {})
    bvps_period = next((p for p in periods if bvps_values.get(p) is not None), "")
    bvps_conflict = bool(bvps_period) and bvps_period in version_conflicts
    bvps = bvps_values.get(bvps_period) if bvps_period else None
    book_equity = bvps * shares if bvps is not None and shares else None
    pb = (
        round(market_cap / book_equity, 4)
        if market_cap and book_equity and book_equity > 0 and not bvps_conflict
        else None
    )

    input_states = {}
    for name, part in (("quote", quote), ("profile", profile), ("financials", financials)):
        prov = part.get("provenance", {})
        cross = prov.get("cross_check") or {}
        input_states[name] = {
            "status": "error" if "error" in part else "ok",
            "source": prov.get("source"),
            "as_of": prov.get("as_of"),
            "cache_state": prov.get("cache_state"),
            "stale_age_s": prov.get("stale_age_s", 0),
            "cross_check": {
                "status": cross.get("status"),
                "secondary_source": cross.get("secondary_source"),
                "secondary_as_of": cross.get("secondary_as_of"),
                "checked": cross.get("checked") or [],
                "missing": cross.get("missing") or [],
                "conflicts": cross.get("conflicts") or [],
            },
            "error": part.get("error"),
        }

    degraded_parts = []
    for name, state in input_states.items():
        part = {"quote": quote, "profile": profile, "financials": financials}[name]
        prov = part.get("provenance", {})
        if prov.get("degraded") or prov.get("cache_state") == "stale":
            age = int(prov.get("stale_age_s") or 0)
            suffix = f"（过期 {age} 秒）" if prov.get("cache_state") == "stale" else ""
            degraded_parts.append(
                f"{name}: {prov.get('degraded_reason') or 'stale cache'}{suffix}"
            )
    degraded = bool(degraded_parts)
    stale_age = max((float(s.get("stale_age_s") or 0) for s in input_states.values()), default=0.0)

    data = {
        "symbol": sec.code,
        "market_cap": market_cap,
        "pe_static": pe_static,
        "pb": pb,
        "earnings_yield_pct": earnings_yield,
        "annual_period": annual_period or None,
        "annual_net_profit": net_profit,
        "book_equity": book_equity,
        "book_value_per_share": bvps,
        "bvps_period": bvps_period or None,
        "total_shares": shares,
        "share_basis": share_basis,
        "pb_basis": "最近一期每股净资产 × 当前总股本；若报告期后发生股本变动，PB 会有误差，需结合公告核实。",
        "formulas": {
            "pe_static": "总市值 / 最近年报归母净利润",
            "pb": "总市值 / (最近一期每股净资产 × 当前总股本)",
            "earnings_yield_pct": "100 × 年报归母净利润 / 总市值",
        },
        "inputs": input_states,
        "version_conflicts": sorted(version_conflicts),
        "annual_period_conflict": annual_conflict,
        "bvps_period_conflict": bvps_conflict,
        "market_time_basis": "行情时点（若仅有日期则为采集日期）",
        "missing": [
            name
            for name, value in (
                ("annual_net_profit", net_profit),
                ("market_cap", market_cap),
                ("book_value_per_share", bvps),
                ("total_shares", shares),
            )
            if value is None
        ]
        + (["annual_period_version_conflict"] if annual_conflict else [])
        + (["bvps_period_version_conflict"] if bvps_conflict else [])
        + (["profile"] if profile_state == "error" else []),
    }

    prov = Provenance(
        source="derived",
        endpoint="formula:pe_static,pb",
        symbol=sec.code,
        as_of=quote["provenance"]["as_of"],
        fetched_at=now_cst(),
        returned_at=now_cst(),
        fields={
            "formulas": data["formulas"],
            "inputs": input_states,
            "pb_basis": data["pb_basis"],
            "version_conflicts": sorted(version_conflicts),
            "market_time_basis": data["market_time_basis"],
        },
        cache_state="stale" if any(s["cache_state"] == "stale" for s in input_states.values()) else "miss",
        stale_age_s=round(stale_age, 1),
        degraded=degraded,
        degraded_reason="；".join(degraded_parts),
        cross_check={
            "status": "unavailable",
            "reason": "派生指标：核对状态见 inputs",
        },
    )
    envelope = make_envelope(data, prov)
    recorded_args = {"symbol": sec.canonical}
    with _run_lock:
        _manifest_for(run_id).record("get_valuation", recorded_args, envelope)
        _record_payload(run_id, "get_valuation", recorded_args, envelope)
    return envelope


@_mcp_tool
def get_risk(symbol: str, days: int = 250, run_id: str = "") -> dict[str, Any]:
    """价格风险推导：年化波动率、最大回撤、区间收益与平均换手率。"""
    try:
        sec = resolve_symbol(symbol)
        history = get_history(sec.canonical, days, run_id=run_id)
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error("get_risk", symbol, {"days": days}, exc, run_id=run_id)
    if "error" in history:
        return _error("get_risk", symbol, {}, AdapterError(history["error"]), run_id=run_id)

    rows = history["data"].get("days", [])
    valid_closes = [
        row.get("close")
        for row in rows
        if row.get("close") is not None and row.get("close") > 0
    ]
    if len(valid_closes) < 3:
        return _error("get_risk", symbol, {}, AdapterError("历史收盘价不足以计算风险指标"), run_id=run_id)
    # Only count a return when both adjacent rows carry a usable close: a missing
    # day must not turn a multi-day move into a single-day return.
    returns = []
    for i in range(1, len(rows)):
        prev, cur = rows[i - 1].get("close"), rows[i].get("close")
        if prev and cur:
            returns.append(cur / prev - 1)
    mean = sum(returns) / len(returns)
    variance = sum((r - mean) ** 2 for r in returns) / len(returns)
    volatility = (variance ** 0.5) * (252 ** 0.5) * 100

    peak = None
    max_drawdown = 0.0
    for value in valid_closes:
        peak = value if peak is None else max(peak, value)
        max_drawdown = min(max_drawdown, value / peak - 1)

    def period_return(n: int):
        if len(rows) <= n:
            return None
        end, start = rows[-1].get("close"), rows[-1 - n].get("close")
        if not end or not start:
            return None
        return round((end / start - 1) * 100, 4)

    turnovers = [row.get("turnover") for row in rows if row.get("turnover") is not None]
    hprov = history["provenance"]
    identity_ok = (hprov.get("fields") or {}).get("identity_verified", False)
    data = {
        "symbol": sec.code,
        "history_identity_verified": identity_ok,
        "history_cross_check": hprov.get("cross_check") or {},
        "window": {
            "start": rows[0].get("date"),
            "end": rows[-1].get("date"),
            "observations": len(valid_closes),
            "missing_close_days": history["data"].get("missing_close_days", 0),
        },
        "return_basis": "按最近 N 个有收盘价的交易日计算；缺收盘日不插值",
        "annualized_volatility_pct": round(volatility, 4),
        "max_drawdown_pct": round(max_drawdown * 100, 4),
        "return_20d_pct": period_return(20),
        "return_60d_pct": period_return(60),
        "return_120d_pct": period_return(120),
        "avg_turnover_pct": round(sum(turnovers) / len(turnovers), 4) if turnovers else None,
        "formulas": {
            "annualized_volatility_pct": "日收益标准差 × √252 × 100",
            "max_drawdown_pct": "min(收盘价 / 截至当日的滚动最高收盘价 − 1) × 100",
            "return_Nd_pct": "(最新收盘 / N 个交易日前收盘 − 1) × 100",
        },
    }
    reasons = []
    if hprov.get("degraded"):
        reasons.append(str(hprov.get("degraded_reason") or "历史源降级"))
    if not identity_ok:
        reasons.append("历史回包无法验证证券身份，仅作参考")
    return _derived_envelope(
        "get_risk",
        sec.canonical,
        data,
        endpoint="formula:volatility,max_drawdown,returns",
        as_of=hprov["as_of"],
        formulas=data["formulas"],
        run_id=run_id,
        identity_verified=identity_ok,
        degraded=bool(reasons) or hprov.get("cache_state") == "stale",
        degraded_reason="；".join(reasons),
        cache_state=hprov.get("cache_state", "miss"),
        stale_age_s=float(hprov.get("stale_age_s") or 0),
        cross_check=hprov.get("cross_check") or None,
        live_cross_check=hprov.get("live_cross_check") or None,
        live_source=str(hprov.get("live_source") or ""),
        live_error=str(hprov.get("live_error") or ""),
    )


def board_price_limit(sec) -> float:
    """Daily price-limit band by board (ST is handled separately)."""
    if sec.market == "BJ":
        return 0.30
    if sec.code.startswith(("300", "301", "688", "689")):
        return 0.20
    return 0.10


def price_limit_for(sec, name: str = "", override: float | None = None):
    """Return (limit, basis). ST main-board is 5%; growth-board ST stays 20%."""
    if override is not None:
        return (override or None), "override"
    if "ST" in (name or "").upper():
        # Main-board ST/*ST moved to ±10% on 2026-07-06; growth-board ST stays 20%.
        if sec.market == "BJ":
            return 0.30, "st"
        if sec.code.startswith(("300", "301", "688", "689")):
            return 0.20, "st"
        return 0.10, "st"
    return board_price_limit(sec), "board"


def price_limit_bands(sec, name: str = ""):
    """(current, before_2026_07_06, change_date, basis)."""
    if "ST" in (name or "").upper():
        if sec.market == "BJ":
            return 0.30, None, "", "st"
        if sec.code.startswith(("300", "301", "688", "689")):
            return 0.20, None, "", "st"
        return 0.10, 0.05, "2026-07-06", "st"
    band = board_price_limit(sec)
    return band, None, "", "board"


@_mcp_tool
def run_backtest(
    symbol: str,
    strategy: str = "ma_cross",
    fast: int = 20,
    slow: int = 60,
    days: int = 500,
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    impact_bps: float = 0.0,
    position_pct: float = 100.0,
    execution: str = "next_close",
    adjust: str = "qfq",
    price_limit_pct: float | None = None,
    limit_policy: str = "all_day",
    max_participation_pct: float = 100.0,
    initial_capital: float = 1_000_000.0,
    rebalance: str = "daily",
    allow_calendar_gaps: bool = False,
    run_id: str = "",
) -> dict[str, Any]:
    """日线回测：buy_hold / ma_cross；支持复权、开盘成交、滑点、部分仓位与涨跌停检查。"""
    # Pin the run for the whole call: a reset in another request must not split
    # the history fetch and the derived result across two manifests.
    rid = run_id or _manifest_for("").run_id
    requested = {
        "strategy": strategy,
        "fast": fast,
        "slow": slow,
        "days": days,
        "fee_bps": fee_bps,
        "slippage_bps": slippage_bps,
        "impact_bps": impact_bps,
        "position_pct": position_pct,
        "execution": execution,
        "adjust": adjust,
        "price_limit_pct": price_limit_pct,
        "limit_policy": limit_policy,
        "max_participation_pct": max_participation_pct,
        "initial_capital": initial_capital,
        "rebalance": rebalance,
        "allow_calendar_gaps": allow_calendar_gaps,
        "infer_historical_st": price_limit_pct is None,
    }
    try:
        if any(
            isinstance(v, bool)
            for v in (
                fast,
                slow,
                days,
                fee_bps,
                slippage_bps,
                impact_bps,
                position_pct,
                max_participation_pct,
                initial_capital,
            )
        ):
            raise ValueError("数值参数不接受布尔值")
        raw_symbol = str(symbol).replace(" ", "").strip().upper()
        if raw_symbol.isdigit() and raw_symbol.startswith("000"):
            raise ValueError(
                "000 开头的裸码可能与上证指数代码冲突（如 000001/000016/000300）；"
                "回测只覆盖 A 股股票，请使用完整标识，如 000001.SZ"
            )
        sec = resolve_symbol(symbol)
        if strategy not in {"buy_hold", "ma_cross"}:
            raise ValueError("strategy 只支持 buy_hold / ma_cross")
        fast = int(fast)
        slow = int(slow)
        fee_bps = float(fee_bps)
        slippage_bps = float(slippage_bps)
        impact_bps = float(impact_bps)
        position_pct = float(position_pct)
        max_participation_pct = float(max_participation_pct)
        initial_capital = float(initial_capital)
        if not math.isfinite(fee_bps) or fee_bps < 0 or fee_bps > 200:
            raise ValueError("fee_bps 应在 0–200 之间且必须是有限数")
        if not math.isfinite(slippage_bps) or slippage_bps < 0 or slippage_bps > 200:
            raise ValueError("slippage_bps 应在 0–200 之间且必须是有限数")
        if not math.isfinite(impact_bps) or impact_bps < 0 or impact_bps > 500:
            raise ValueError("impact_bps 应在 0–500 之间且必须是有限数")
        if not math.isfinite(position_pct) or not 0 < position_pct <= 100:
            raise ValueError("position_pct 应在 (0, 100] 之间")
        if not math.isfinite(max_participation_pct) or not 0 < max_participation_pct <= 100:
            raise ValueError("max_participation_pct 应在 (0, 100] 之间")
        if not math.isfinite(initial_capital) or initial_capital <= 0:
            raise ValueError("initial_capital 必须是正数")
        execution = (execution or "next_close").lower()
        if execution not in {"next_close", "next_open", "next_vwap"}:
            raise ValueError("execution 只支持 next_close / next_open / next_vwap")
        rebalance = (rebalance or "daily").lower()
        if rebalance not in {"daily", "none"}:
            raise ValueError("rebalance 只支持 daily / none")
        adjust = (adjust or "none").lower()
        if adjust not in {"none", "qfq", "hfq"}:
            raise ValueError("adjust 只支持 none / qfq / hfq")
        if price_limit_pct is not None:
            price_limit_pct = float(price_limit_pct)
            if not math.isfinite(price_limit_pct) or not 0 <= price_limit_pct <= 0.3:
                raise ValueError("price_limit_pct 应在 0–0.3 之间（0 表示关闭）")
        limit_policy = (limit_policy or "all_day").lower()
        if limit_policy not in {"all_day", "strict"}:
            raise ValueError("limit_policy 只支持 all_day / strict")
        days = int(days)
        if days < 5:
            raise ValueError("days 至少为 5（回测窗口过短）")
        if days > 500:
            raise ValueError("days 上限为 500；更长窗口请分段或降低 days，不会静默截短")
        if strategy == "ma_cross":
            if slow + 2 > 500:
                raise ValueError("ma_cross 的 slow 过大，超出 500 日窗口")
            if days <= slow + 1:
                raise ValueError(
                    f"回测窗口过短：ma_cross 需要 days > slow + 1，"
                    f"当前 days={days}、slow={slow}；不会自动扩大你给的窗口"
                )
        n = days
        history = get_history(sec.canonical, n, adjust=adjust, run_id=rid)
    except (SymbolError, ValueError) as exc:
        return _error("run_backtest", symbol, requested, exc, run_id=rid)
    except Exception as exc:
        # Unexpected (e.g. a locked cache) must be attributed to the pinned run.
        return _error("run_backtest", symbol, requested, exc, run_id=rid)
    if "error" in history:
        return _error(
            "run_backtest", symbol, requested, AdapterError(history["error"]), run_id=rid
        )
    missing_days = history["data"].get("primary_missing_days") or []
    factor_jumps = history["data"].get("adjust_factor_jump_days") or []
    if factor_jumps:
        sample = "、".join(map(str, factor_jumps[:5]))
        return _error(
            "run_backtest",
            symbol,
            requested,
            ValueError(
                f"窗口内复权因子发生 {len(factor_jumps)} 次超过 10% 的跳变（{sample}），"
                "送转会使原始股数与复权收益无法同时保证；请按除权日分段回测"
            ),
            run_id=rid,
        )
    raw_basis_missing = history["data"].get("raw_basis_missing_days") or []
    if raw_basis_missing:
        sample = "、".join(map(str, raw_basis_missing[:5]))
        return _error(
            "run_backtest",
            symbol,
            requested,
            ValueError(
                f"复权主序列缺少 {len(raw_basis_missing)} 个交易日的原始价基准"
                f"（{sample}），无法计算参与率/VWAP/涨跌停"
            ),
            run_id=rid,
        )
    adjusted_missing = history["data"].get("adjusted_missing_days") or []
    if adjusted_missing:
        sample = "、".join(map(str, adjusted_missing[:5]))
        return _error(
            "run_backtest",
            symbol,
            requested,
            ValueError(
                f"复权主序列缺少 {len(adjusted_missing)} 个原始价有数据的交易日（{sample}），"
                "无法按交易日回测"
            ),
            run_id=rid,
        )
    if missing_days:
        sample = "、".join(map(str, missing_days[:5])) + ("…" if len(missing_days) > 5 else "")
        return _error(
            "run_backtest",
            symbol,
            requested,
            ValueError(
                f"主源历史缺少 {len(missing_days)} 个交易日（{sample}），"
                "无法按交易日回测；不会把缺口压成一日收益"
            ),
            run_id=rid,
        )

    unverified_gaps = history["data"].get("calendar_unverified_gaps") or []
    if unverified_gaps and not allow_calendar_gaps:
        sample = "、".join(map(str, unverified_gaps[:5]))
        return _error(
            "run_backtest",
            symbol,
            requested,
            ValueError(
                f"交易日历显示 {len(unverified_gaps)} 个交易日两源共缺数据"
                f"（{sample}），无法确认是停牌还是数据缺口；"
                "确认后可传 allow_calendar_gaps=true"
            ),
            run_id=rid,
        )

    auto_limit = price_limit_pct is None
    if price_limit_pct is None:
        name = ""
        st_status = "unknown"
        try:
            profile = get_profile(sec.canonical, run_id=rid)
            if "data" in profile:
                name = str((profile.get("data") or {}).get("name") or "")
                st_status = "st" if "ST" in name.upper() else "not_st"
        except Exception:
            pass
        limit_pct, limit_pct_before, limit_change_date, limit_basis = price_limit_bands(sec, name)
    else:
        limit_pct, limit_pct_before, limit_change_date, limit_basis = price_limit_bands(sec, "")
        limit_pct = price_limit_pct or None
        limit_pct_before = None
        st_status = "not_checked"

    try:
        result = compute_backtest(
            history["data"].get("days", []),
            strategy=strategy,
            fast=fast,
            slow=slow,
            fee_bps=fee_bps,
            slippage_bps=slippage_bps,
            impact_bps=impact_bps,
            position_pct=position_pct,
            execution=execution,
            limit_pct=limit_pct,
            limit_pct_before=limit_pct_before,
            limit_change_date=limit_change_date,
            infer_historical_st=auto_limit,
            limit_policy=limit_policy,
            max_participation_pct=max_participation_pct,
            initial_capital=initial_capital,
            rebalance=rebalance,
        )
    except ValueError as exc:
        return _error("run_backtest", symbol, requested, exc, run_id=rid)

    hprov = history["provenance"]
    is_demo = hprov.get("source") == "fixture"
    identity_ok = bool((hprov.get("fields") or {}).get("identity_verified", False)) and not is_demo
    observed = len(history["data"].get("days") or [])
    shortfall = max(0, n - observed)
    result["symbol"] = sec.code
    result["history_identity_verified"] = identity_ok
    result["demo"] = is_demo
    result["requested_days"] = n
    result["history_shortfall_days"] = shortfall
    result["source_truncated"] = bool(history["data"].get("source_truncated"))
    result["adjust"] = adjust
    result["adjust_applied"] = history["data"].get("adjust_applied", adjust)
    result["price_basis"] = history["data"].get("price_basis", adjust)
    result["calendar_missing_days"] = history["data"].get("calendar_missing_days") or []
    result["suspended_days"] = history["data"].get("suspended_days") or []
    result["calendar_unverified_gaps"] = unverified_gaps
    result["calendar_status"] = history["data"].get("calendar_status") or "unavailable"
    result["adjusted_missing_days"] = adjusted_missing
    result["adjust_conflicts"] = history["data"].get("adjust_conflicts") or []
    result["st_status"] = st_status
    result["price_limit_basis"] = limit_basis
    reasons = []
    if is_demo:
        reasons.append("演示数据（fixture），非真实行情；仅用于流程演示")
    if shortfall:
        reasons.append(
            f"历史只返回 {observed}/{n} 个交易日，按实际样本回测（不足部分未补造）"
        )
    if unverified_gaps:
        reasons.append(
            f"存在 {len(unverified_gaps)} 个未确认的日历缺口，已按 allow_calendar_gaps 继续；"
            "成交可能顺延"
        )
    if result.get("overflow_metrics"):
        reasons.append(
            "以下指标超出浮点可表示范围，已置空："
            + "、".join(result["overflow_metrics"])
        )
    if hprov.get("degraded"):
        reasons.append(str(hprov.get("degraded_reason") or "历史源降级"))
    if not identity_ok and not is_demo:
        reasons.append("历史身份未独立验证，回测仅作参考")
    if st_status == "unknown":
        reasons.append("未能确认 ST 状态，涨跌停按板块常规幅度计算")
    return _derived_envelope(
        "run_backtest",
        sec.canonical,
        result,
        endpoint="formula:daily_backtest",
        as_of=hprov["as_of"],
        formulas={
            "total_return_pct": "(策略净值末值 − 1) × 100",
            "cagr_pct": "(净值^(252 / 收益区间数) − 1) × 100，收益区间数 = 交易日数 − 1；极端收益导致溢出时为空",
            "max_drawdown_pct": "min(净值 / 从初始净值 1 起算的滚动峰值 − 1) × 100；入场手续费计入回撤",
            "sharpe": "n−1 段相邻收盘区间收益（首日收盘起算，不含建仓日盘中波动；建仓费计入总收益与回撤）的均值 / 标准差 × √252，无风险利率按 0；不足 2 段或标准差为 0 时为空",
            "execution": (
                "信号收盘计算、下一根日线开盘成交"
                if execution == "next_open"
                else "信号收盘计算、下一根日线成交量加权均价（VWAP）成交"
                if execution == "next_vwap"
                else "信号收盘计算、下一根日线收盘成交"
            )
            + "；buy_hold 首个可执行价建仓；ma_cross 严格上穿买入、严格下穿卖出",
            "sizing": f"目标仓位 {position_pct:g}%（{'买入后不再平衡、权重随价格漂移' if rebalance == 'none' else '按日再平衡'}），现金收益按 0",
            "fee": f"每次仓位变化按成交名义金额 × {fee_bps} bps 手续费（现金支出，满仓最多投入 1/(1+费率)）+ {slippage_bps} bps 滑点 + {impact_bps} bps 冲击成本；ret_pct 为毛收益",
            "liquidity": f"单日成交量参与率上限 {max_participation_pct:g}%，按成交股数/当日成交量（初始资金 {initial_capital:g} 元折算股数）；超限部分按日部分成交、剩余顺延",
            "adjust": (
                "价格口径 未复权（请求的复权源不可用，已回退）"
                if result.get("adjust_applied") == "none" and adjust != "none"
                else f"价格口径 {adjust if adjust != 'none' else '未复权'}"
            ),
        },
        run_id=rid,
        args={
            "strategy": strategy,
            "fast": fast,
            "slow": slow,
            "days": n,
            "observations": observed,
            "fee_bps": fee_bps,
            "slippage_bps": slippage_bps,
            "impact_bps": impact_bps,
            "position_pct": position_pct,
            "execution": execution,
            "adjust": adjust,
            "limit_pct": limit_pct,
            "limit_pct_before": limit_pct_before,
            "limit_change_date": limit_change_date,
            "limit_policy": limit_policy,
            "max_participation_pct": max_participation_pct,
            "initial_capital": initial_capital,
            "rebalance": rebalance,
            "infer_historical_st": auto_limit,
            "history_source": hprov.get("source"),
        },
        hash_exclude=("history_identity_verified", "demo"),
        identity_verified=identity_ok,
        degraded=bool(reasons) or hprov.get("cache_state") == "stale",
        degraded_reason="；".join(reasons),
        cache_state=hprov.get("cache_state", "miss"),
        stale_age_s=float(hprov.get("stale_age_s") or 0),
        cross_check=hprov.get("cross_check") or None,
        live_cross_check=hprov.get("live_cross_check") or None,
        live_source=str(hprov.get("live_source") or ""),
        live_error=str(hprov.get("live_error") or ""),
    )


@_mcp_tool
def generate_report(symbol: str, out_dir: str = "") -> dict[str, Any]:
    """生成自包含 HTML 研报，返回文件路径、状态与两个摘要。

    默认写入 ~/.yanzhi/reports。该工具让 Claude Code 与 Codex 都不必依赖 shell 路径变量。
    """
    try:
        sec = resolve_symbol(symbol)
    except SymbolError as exc:
        return _error("generate_report", symbol, {}, exc)

    from datetime import datetime

    from pathlib import Path

    from . import report as report_mod

    run_id = _start_run().run_id
    snapshot = report_mod.build_snapshot(sec.canonical, run_id=run_id)
    page = report_mod.render_report(snapshot)
    state = report_mod.report_state(snapshot)
    demo = "fixture" in report_mod.sources_of(snapshot)
    base = Path(out_dir).expanduser() if out_dir else Path.home() / ".yanzhi" / "reports"
    base.mkdir(parents=True, exist_ok=True)
    filename = f"{sec.code}-{'demo-' if demo else ''}{datetime.now():%Y%m%d-%H%M%S}.html"
    path = base / filename
    path.write_text(page, encoding="utf-8")
    manifest = snapshot.get("manifest", {})
    return {
        "status": state,
        "demo": demo,
        "path": str(path),
        "run_id": manifest.get("run_id", ""),
        "data_digest": manifest.get("data_digest", ""),
        "evidence_digest": manifest.get("evidence_digest", ""),
    }


@_mcp_tool
def get_run_manifest(expected_run_id: str = "", symbol: str = "") -> dict[str, Any]:
    """本次运行的调用清单与摘要。

    expected_run_id / symbol 用于校验清单是否仍属于本次运行与当前证券；不匹配时
    返回 consistent=false，调用方应把摘要标为不可用。
    """
    manifest = _manifests.get(expected_run_id) if expected_run_id else None
    if expected_run_id and manifest is None:
        return {
            "run_id": expected_run_id,
            "data_digest": "",
            "evidence_digest": "",
            "tool_calls": 0,
            "failures": 0,
            "empty": True,
            "complete": False,
            "entries": [],
            "consistent": False,
            "problems": ["run_id"],
        }
    if manifest is None:
        manifest = _manifests.get(_current_run_id) or _start_run()
    with _run_lock:
        data = manifest.to_dict()
    problems: list[str] = []
    if data.get("rebuilt"):
        problems.append("run_evicted_or_unknown")
    if expected_run_id and data.get("run_id") != expected_run_id:
        problems.append("run_id")
    if symbol:
        expected_id = _security_id(symbol)
        if expected_id is None:
            problems.append("symbol")
        for entry in data.get("entries", []):
            actual = (entry.get("args") or {}).get("symbol")
            if actual:
                actual_id = _security_id(actual)
                if actual_id != expected_id:
                    problems.append("symbol")
                    break
    data["consistent"] = not problems
    data["problems"] = sorted(set(problems))
    return data


@_mcp_tool
def export_run_archive(run_id: str = "", out_dir: str = "") -> dict[str, Any]:
    """导出一次运行的全部工具返回与证据为 JSON，供事后审计/复算。

    不包含宿主模型的回答与提示词（那部分不在网关范围内）。
    """
    from pathlib import Path

    rid = run_id or _current_run_id
    # Snapshot before touching the filesystem: an eviction between mkdir and the
    # write must not produce an archive whose manifest and calls disagree.
    with _run_lock:
        manifest = _manifests.get(rid)
        if manifest is None:
            return {"error": "unknown run_id", "run_id": rid}
        snapshot = manifest.to_dict()
        calls = _json_safe(list(_run_payloads.get(rid, [])))
    if snapshot.get("rebuilt"):
        return {"error": "run archive is incomplete (run was evicted)", "run_id": rid}
    if len(calls) != snapshot["tool_calls"]:
        return {"error": "run archive is incomplete (run was evicted)", "run_id": rid}
    base = Path(out_dir).expanduser() if out_dir else Path.home() / ".yanzhi" / "runs"
    base.mkdir(parents=True, exist_ok=True)
    path = base / f"{rid}.json"
    if path.exists():
        return {
            "error": "archive file already exists; choose another out_dir",
            "path": str(path),
            "run_id": rid,
        }
    payload = {
        "run_id": rid,
        "exported_at": now_cst(),
        "manifest": snapshot,
        "calls": calls,
        "note": "仅包含网关工具返回与证据；模型回答/提示词不在其中。",
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    return {
        "path": str(path),
        "run_id": rid,
        "tool_calls": len(calls),
        "data_digest": snapshot["data_digest"],
        "evidence_digest": snapshot["evidence_digest"],
    }


@_mcp_tool
def reset_run_manifest() -> dict[str, Any]:
    """开始一次新的运行：生成独立清单与 run_id；后续工具调用请把它传回 run_id。"""
    manifest = _start_run()
    return {"ok": True, "run_id": manifest.run_id}


@_mcp_tool
def run_parameter_sweep(
    symbol: str,
    fast_min: int = 5,
    fast_max: int = 20,
    slow_min: int = 10,
    slow_max: int = 60,
    step: int = 5,
    days: int = 500,
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    impact_bps: float = 0.0,
    position_pct: float = 100.0,
    execution: str = "next_close",
    adjust: str = "qfq",
    price_limit_pct: float | None = None,
    limit_policy: str = "all_day",
    max_participation_pct: float = 100.0,
    initial_capital: float = 1_000_000.0,
    rebalance: str = "daily",
    allow_calendar_gaps: bool = False,
    run_id: str = "",
) -> dict[str, Any]:
    """均线参数平原：对 fast/slow 网格跑同一窗口，观察邻域稳定性，不是选参证明。"""
    rid = run_id or _manifest_for("").run_id
    requested = {
        "fast_min": fast_min, "fast_max": fast_max,
        "slow_min": slow_min, "slow_max": slow_max, "step": step,
        "days": days, "fee_bps": fee_bps, "slippage_bps": slippage_bps,
        "impact_bps": impact_bps, "position_pct": position_pct,
        "execution": execution, "adjust": adjust,
        "price_limit_pct": price_limit_pct, "limit_policy": limit_policy,
        "max_participation_pct": max_participation_pct,
        "initial_capital": initial_capital, "rebalance": rebalance,
        "allow_calendar_gaps": allow_calendar_gaps,
    }
    try:
        raw_symbol = str(symbol).replace(" ", "").strip().upper()
        if raw_symbol.isdigit() and raw_symbol.startswith("000"):
            raise ValueError(
                "000 开头裸码可能与指数冲突；请使用完整标识，如 000001.SZ"
            )
        if any(
            isinstance(v, bool)
            for v in (
                fast_min, fast_max, slow_min, slow_max, step, days,
                fee_bps, slippage_bps, impact_bps, position_pct,
                max_participation_pct, initial_capital,
            )
        ):
            raise ValueError("数值参数不接受布尔值")
        if not (0 <= float(fee_bps) <= 200) or not (0 <= float(slippage_bps) <= 200):
            raise ValueError("fee_bps / slippage_bps 应在 0–200")
        if not (0 <= float(impact_bps) <= 500):
            raise ValueError("impact_bps 应在 0–500")
        if not (0 < float(position_pct) <= 100) or not (
            0 < float(max_participation_pct) <= 100
        ):
            raise ValueError("position_pct / max_participation_pct 应在 (0,100]")
        if not (float(initial_capital) > 0):
            raise ValueError("initial_capital 必须为正数")
        sec = resolve_symbol(symbol)
        fast_min, fast_max, slow_min, slow_max = (
            int(fast_min), int(fast_max), int(slow_min), int(slow_max)
        )
        step = int(step)
        if step < 1 or fast_min < 1 or slow_min <= fast_min:
            raise ValueError("需要 1 <= fast_min < slow_min，step >= 1")
        if fast_max < fast_min or slow_max < slow_min:
            raise ValueError("max 不能小于 min")
        fast_count = (fast_max - fast_min) // step + 1
        slow_count = (slow_max - slow_min) // step + 1
        if fast_count <= 0 or slow_count <= 0 or fast_count * slow_count > 64:
            raise ValueError("参数网格须为 1–64 个有效 fast<slow 组合")
        fast_values = list(range(fast_min, fast_max + 1, step))
        slow_values = list(range(slow_min, slow_max + 1, step))
        cells = sum(1 for f in fast_values for s in slow_values if f < s)
        if cells == 0 or cells > 64:
            raise ValueError("参数网格须为 1–64 个有效 fast<slow 组合")
        days = int(days)
        if not 5 <= days <= 500:
            raise ValueError("days 应在 5–500")
        execution = (execution or "next_close").lower()
        if execution not in {"next_close", "next_open", "next_vwap"}:
            raise ValueError("execution 只支持 next_close / next_open / next_vwap")
        adjust = (adjust or "none").lower()
        if adjust not in {"none", "qfq", "hfq"}:
            raise ValueError("adjust 只支持 none / qfq / hfq")
        limit_policy = (limit_policy or "all_day").lower()
        if limit_policy not in {"all_day", "strict"}:
            raise ValueError("limit_policy 只支持 all_day / strict")
        history = get_history(sec.canonical, days, adjust=adjust, run_id=rid)
        if "error" in history:
            raise AdapterError(history["error"])
        if (
            history["data"].get("adjusted_missing_days")
            or history["data"].get("primary_missing_days")
            or history["data"].get("raw_basis_missing_days")
            or history["data"].get("adjust_factor_jump_days")
        ):
            raise ValueError("历史序列缺日/缺原始价基准/复权因子跳变，参数平原不做压缩回测")
        unverified_gaps = history["data"].get("calendar_unverified_gaps") or []
        if unverified_gaps and not allow_calendar_gaps:
            raise ValueError("交易日历存在未确认缺口；确认后可传 allow_calendar_gaps=true")
        if not isinstance(allow_calendar_gaps, bool):
            raise ValueError("allow_calendar_gaps 必须是布尔值")
        limit_pct, limit_before, limit_change, _ = price_limit_bands(sec, "")
        sweep = compute_parameter_sweep(
            history["data"].get("days", []),
            fast_values,
            slow_values,
            fee_bps=float(fee_bps),
            slippage_bps=float(slippage_bps),
            impact_bps=float(impact_bps),
            position_pct=float(position_pct),
            execution=execution,
            limit_pct=None if price_limit_pct == 0 else (
                float(price_limit_pct) if price_limit_pct is not None else limit_pct
            ),
            limit_pct_before=None if price_limit_pct is not None else limit_before,
            limit_change_date="" if price_limit_pct is not None else limit_change,
            limit_policy=(limit_policy or "all_day").lower(),
            infer_historical_st=price_limit_pct is None,
            max_participation_pct=float(max_participation_pct),
            initial_capital=float(initial_capital),
            rebalance=(rebalance or "daily").lower(),
        )
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error("run_parameter_sweep", symbol, requested, exc, run_id=rid)
    hprov = history["provenance"]
    return _derived_envelope(
        "run_parameter_sweep",
        sec.canonical,
        sweep,
        endpoint="formula:daily_backtest_parameter_sweep",
        as_of=hprov["as_of"],
        formulas={
            "grid": "同一窗口、同一引擎对每个 (fast, slow) 独立回测",
            "plateau": "邻域中位收益、正收益格子占比、接近最优（-5pp）占比；不是选参证明",
        },
        run_id=rid,
        args=requested,
        degraded=bool(hprov.get("degraded")),
        degraded_reason=str(hprov.get("degraded_reason") or ""),
    )


@_mcp_tool
def run_rotation_backtest(
    symbols: list[str],
    lookback: int = 20,
    top_n: int = 2,
    rebalance: str = "monthly",
    defensive: str = "",
    days: int = 500,
    fee_bps: float = 5.0,
    slippage_bps: float = 0.0,
    buffer: float = 0.0,
    max_weight: float = 1.0,
    adjust: str = "qfq",
    run_id: str = "",
) -> dict[str, Any]:
    """多标的等权动量轮动回测（固定标的池，不是单标的策略回测）。

    周/月最后一个共同交易日收盘出信号，下一共同交易日收盘换仓；等权、
    可选防守资产/现金；按换手扣成本；只使用前复权收盘。
    """
    rid = run_id or _manifest_for("").run_id
    requested = {
        "symbols": symbols, "lookback": lookback, "top_n": top_n,
        "rebalance": rebalance, "defensive": defensive, "days": days,
        "fee_bps": fee_bps, "slippage_bps": slippage_bps, "buffer": buffer,
        "max_weight": max_weight, "adjust": adjust,
    }
    try:
        if not isinstance(symbols, list) or not 1 <= len(symbols) <= 20:
            raise ValueError("symbols 须为 1–20 个代码的列表")
        canonical = []
        for value in symbols:
            code = resolve_symbol(value).canonical
            if code not in canonical:
                canonical.append(code)
        if len(canonical) < 1:
            raise ValueError("symbols 不能为空")
        defensive_code = resolve_symbol(defensive).canonical if defensive else ""
        universe = list(canonical)
        if defensive_code and defensive_code not in universe:
            universe.append(defensive_code)
        lookback, top_n, days = int(lookback), int(top_n), int(days)
        if not 1 <= lookback <= 250 or not 1 <= top_n <= len(canonical):
            raise ValueError("lookback 1–250，top_n 不超过风险标的数")
        if not 60 <= days <= 500:
            raise ValueError("days 应在 60–500")
        rebalance = (rebalance or "monthly").lower()
        if rebalance not in {"weekly", "monthly"}:
            raise ValueError("rebalance 只支持 weekly / monthly")
        adjust = (adjust or "none").lower()
        if adjust not in {"none", "qfq", "hfq"}:
            raise ValueError("adjust 只支持 none / qfq / hfq")
        for name, value in (("fee_bps", fee_bps), ("slippage_bps", slippage_bps)):
            if not math.isfinite(float(value)) or float(value) < 0:
                raise ValueError(f"{name} 必须是非负有限数")
        price_maps: dict[str, dict[str, float]] = {}
        warnings: list[str] = []
        price_bases: dict[str, str] = {}
        identity: dict[str, bool] = {}
        degraded_any = False
        cache_state = "miss"
        stale_age = 0.0
        cross_checks: dict[str, Any] = {}
        for code in universe:
            history = get_history(code, days, adjust=adjust, run_id=rid)
            if "error" in history:
                raise AdapterError(f"{code}: {history['error']}")
            if history["data"].get("adjusted_missing_days") or history["data"].get(
                "primary_missing_days"
            ):
                raise ValueError(f"{code}: 历史缺交易日，轮动不做压缩回测")
            basis = str(history["data"].get("price_basis") or adjust)
            price_bases[code] = basis
            identity[code] = bool(
                (history["provenance"].get("fields") or {}).get(
                    "identity_verified", False
                )
            )
            prov = history.get("provenance") or {}
            degraded_any = degraded_any or bool(prov.get("degraded"))
            if prov.get("cache_state") == "stale":
                cache_state = "stale"
                stale_age = max(stale_age, float(prov.get("stale_age_s") or 0.0))
            if prov.get("cross_check"):
                cross_checks[code] = prov.get("cross_check")
            if basis != "qfq":
                warnings.append(f"{code}: 价格口径 {basis}，不是前复权")
            if not identity[code]:
                warnings.append(f"{code}: 历史身份未独立验证")
            rows = history["data"].get("days", [])
            price_maps[code] = {
                str(row["date"]): float(row["close"])
                for row in rows
                if row.get("date") and float(row.get("close") or 0) > 0
            }
        result = compute_rotation(
            price_maps,
            lookback=lookback,
            top_n=min(top_n, len(canonical)),
            rebalance=rebalance,
            defensive=defensive_code,
            fee_bps=float(fee_bps),
            slippage_bps=float(slippage_bps),
            buffer=float(buffer),
            max_weight=float(max_weight),
        )
        result["warnings"] = warnings
        result["price_basis_by_symbol"] = price_bases
        result["identity_by_symbol"] = identity
        result["requested_days"] = days
        result["not_a_single_name_backtest"] = True
        result["degraded"] = degraded_any or bool(warnings)
    except (SymbolError, AdapterError, ValueError) as exc:
        return _error("run_rotation_backtest", symbols[0] if symbols else "", requested, exc, run_id=rid)
    return _derived_envelope(
        "run_rotation_backtest",
        canonical[0],
        result,
        endpoint="formula:rotation_backtest",
        as_of=result.get("end") or now_cst()[:10],
        formulas={
            "metrics": "组合净值（含换手成本）的收益/回撤/夏普；现金收益 0",
            "benchmark": "风险标的池等权买入持有，不再平衡",
            "turnover": "0.5×Σ|目标权重-当前权重|，成本=换手×(手续费+滑点)",
        },
        run_id=rid,
        args=requested,
        degraded=degraded_any or bool(warnings),
        degraded_reason="；".join(warnings),
        cache_state=cache_state,
        stale_age_s=stale_age,
        cross_check={"by_symbol": cross_checks} if cross_checks else None,
    )


@_mcp_tool
def record_decision(
    symbol: str,
    analysis_date: str,
    action: str,
    horizon_days: int = 0,
    confidence: float | None = None,
    entry_price: float | None = None,
    stop_loss: float | None = None,
    target_price: float | None = None,
    note: str = "",
    run_id: str = "",
) -> dict[str, Any]:
    """记录一条研究建议，供之后按真实后续行情做决策质量复盘（不是组合回测）。"""
    try:
        sec = resolve_symbol(symbol)
        datetime.strptime(str(analysis_date), "%Y-%m-%d")
        manifest = _manifests.get(run_id) if run_id else None
        row = _decision_store.record(
            symbol=sec.canonical,
            analysis_date=str(analysis_date),
            action=action,
            horizon_days=int(horizon_days),
            confidence=confidence,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_price=target_price,
            note=note,
            run_id=run_id,
            data_digest=manifest.data_digest() if manifest else "",
        )
    except (SymbolError, ValueError) as exc:
        return _error("record_decision", symbol, {"action": action}, exc, run_id=run_id)
    return {"ok": True, "decision": row}


@_mcp_tool
def evaluate_decisions(
    symbol: str = "",
    as_of: str = "",
    window_days: int = 0,
    limit: int = 200,
    run_id: str = "",
) -> dict[str, Any]:
    """按后续真实行情评估已记录建议：方向、相对沪深300 alpha、不利波动。

    不计算年化或夏普，也不构造组合；持有窗口可能重叠。
    """
    try:
        canonical = resolve_symbol(symbol).canonical if symbol else ""
        as_of = as_of or now_cst()[:10]
        as_of = datetime.strptime(as_of, "%Y-%m-%d").date().isoformat()
        window = int(window_days or 0)
        if window and not 1 <= window <= 250:
            raise ValueError("window_days must be 1–250 or 0 for each decision's horizon")
        limit = int(limit)
        if not 1 <= limit <= 2000:
            raise ValueError("limit must be 1–2000")
        raw_decisions = _decision_store.list(canonical, int(limit), before=as_of)
        # The same judgement may be re-recorded under another run_id; scoring it
        # twice would inflate the sample. Keep the earliest record per
        # (symbol, analysis_date, action, horizon).
        merge_fields = (
            "confidence", "entry_price", "stop_loss", "target_price", "note", "data_digest"
        )
        by_key: dict[tuple[str, str, str, int], dict[str, Any]] = {}
        duplicates = 0
        for item in sorted(raw_decisions, key=lambda row: (row["analysis_date"], row["id"])):
            key = (
                str(item["symbol"]),
                str(item["analysis_date"]),
                str(item["action"]),
                int(item["horizon_days"]),
            )
            if key not in by_key:
                by_key[key] = dict(item)
                continue
            duplicates += 1
            # Keep the earliest judgement but fill fields that a later
            # re-recording supplied (stop/target/confidence are often added).
            kept = by_key[key]
            for field in merge_fields:
                if kept.get(field) in (None, "") and item.get(field) not in (None, ""):
                    kept[field] = item[field]
        decisions = sorted(
            by_key.values(),
            key=lambda row: (row["analysis_date"], row["id"]),
            reverse=True,
        )
    except (SymbolError, ValueError) as exc:
        return _error("evaluate_decisions", symbol, {}, exc, run_id=run_id)

    benchmark, benchmark_note = get_index_history(500, as_of)
    items: list[dict[str, Any]] = []
    by_symbol: dict[str, list[dict[str, Any]]] = {}
    for decision in decisions:
        by_symbol.setdefault(decision["symbol"], []).append(decision)

    history_notes: dict[str, str] = {}
    price_bases: dict[str, str] = {}
    for code, group in by_symbol.items():
        history = get_history(code, 500, adjust="qfq", run_id=run_id)
        if "error" in history:
            history_notes[code] = str(history["error"])
            for decision in group:
                items.append(
                    {
                        "decision": decision,
                        "eval_status": "unable",
                        "unable_reason": history["error"],
                    }
                )
            continue
        basis = str(history["data"].get("price_basis") or "unknown")
        price_bases[code] = basis
        missing_adjusted = [
            d for d in (history["data"].get("adjusted_missing_days") or [])
            if str(d) <= as_of
        ]
        missing_primary = [
            d for d in (history["data"].get("primary_missing_days") or [])
            if str(d) <= as_of
        ]
        missing_close = int(history["data"].get("missing_close_days") or 0)
        unverified_gaps = [
            d for d in (history["data"].get("calendar_unverified_gaps") or [])
            if str(d) <= as_of
        ]
        if missing_adjusted or missing_primary or missing_close or unverified_gaps:
            reason = (
                "复权序列缺交易日" if missing_adjusted
                else "主序列缺交易日" if missing_primary
                else "存在无效收盘价" if missing_close
                else "交易日历存在未确认缺口"
            )
            history_notes[code] = reason
            for decision in group:
                items.append(
                    {
                        "decision": decision,
                        "eval_status": "unable",
                        "unable_reason": reason,
                    }
                )
            continue
        bars = [
            item
            for item in history["data"].get("days", [])
            if str(item.get("date") or "") <= as_of
        ]
        identity_ok = bool(
            (history.get("provenance", {}).get("fields") or {}).get(
                "identity_verified", False
            )
        )
        if not identity_ok:
            history_notes[code] = "历史身份未独立验证，结果仅作参考"
        for decision in group:
            sec = resolve_symbol(code)
            name = ""
            try:
                profile = get_profile(code, run_id=run_id)
                if "data" in profile:
                    name = str((profile.get("data") or {}).get("name") or "")
            except Exception:
                pass
            (
                limit_for_eval,
                limit_before,
                limit_change_date,
                _limit_basis,
            ) = price_limit_bands(sec, name)
            items.append(
                evaluate_decision(
                    decision,
                    bars,
                    benchmark,
                    window_days=window or None,
                    limit_pct=limit_for_eval,
                    limit_pct_before=limit_before,
                    limit_change_date=limit_change_date,
                    suspended_days=history["data"].get("suspended_days") or [],
                )
            )
    summary = summarize_decisions(items)
    items_total = len(items)
    items = items[:100]
    return {
        "data": {
            "as_of": as_of,
            "symbol": canonical,
            "price_basis": (
                "qfq"
                if price_bases and all(value == "qfq" for value in price_bases.values())
                else "mixed_or_fallback"
            ),
            "price_basis_by_symbol": price_bases,
            "price_basis_detail": (
                "qfq 收益口径；明细 entry_price/exit_price 为原始价，"
                "entry_price_adjusted/exit_price_adjusted 为重定标后的复权价"
                if price_bases and all(value == "qfq" for value in price_bases.values())
                else "收益口径存在回退/混合；明细同时给出原始价与复权价"
            ),
            "benchmark": "沪深300",
            "benchmark_note": benchmark_note,
            "history_notes": history_notes,
            "duplicate_records_skipped": duplicates,
            "records_limit": limit,
            "records_total": _decision_store.count(canonical, before=as_of),
            "records_truncated": _decision_store.count(canonical, before=as_of) > len(raw_decisions),
            "items_total": items_total,
            "items_truncated": items_total > 100,
            "summary": summary,
            "items": items,
        },
        "note": "决策质量评估，不是组合回测；不计算年化/夏普，样本不足 20 时不要下结论。",
    }


def _install_call_tool_recorder() -> None:
    """Record argument-validation failures, which happen before the tool body.

    Without this, a typo like `fee_bp` is rejected by the SDK but the run
    manifest still looks complete.
    """
    manager = mcp._tool_manager
    original = manager.call_tool

    async def recorded(name, arguments, context, convert_result=False):
        try:
            return await original(
                name, arguments, context, convert_result=convert_result
            )
        except Exception:
            run_id = str((arguments or {}).get("run_id") or "")
            recorded = _json_safe(arguments or {})
            symbol = str(recorded.get("symbol") or "")
            with _run_lock:
                _manifest_for(run_id).record_error(
                    name, recorded, "INVALID_ARGUMENTS"
                )
                _record_payload(
                    run_id,
                    name,
                    recorded,
                    {
                        "error": "invalid or unknown tool arguments",
                        "error_code": "INVALID_ARGUMENTS",
                        "symbol": symbol,
                    },
                )
            raise

    manager.call_tool = recorded


_install_call_tool_recorder()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
