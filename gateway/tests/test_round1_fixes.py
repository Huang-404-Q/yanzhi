from __future__ import annotations

import pytest

from yanzhi_gateway import server as srv
from yanzhi_gateway.adapters.base import AdapterError
from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.adapters.tencent_adapter import TencentAdapter
from yanzhi_gateway.cache import SqliteCache
from yanzhi_gateway.provenance import Provenance, RunManifest, make_envelope
from yanzhi_gateway.report import build_snapshot, render_report
from yanzhi_gateway.utils import SymbolError, resolve_symbol

from .test_sources import _sina_payload, _tencent_payload


def _env(symbol: str, data: dict, cross: dict | None = None) -> dict:
    prov = Provenance(
        source="test",
        endpoint="test",
        symbol=symbol,
        as_of="2026-11-21",
        fetched_at="2026-11-23T10:00:00+08:00",
        cross_check=cross or {},
    )
    return make_envelope(data, prov)


def test_resolve_symbol_preserves_and_validates_exchange():
    assert resolve_symbol("600519").canonical == "600519.SH"
    assert resolve_symbol("sh600519").canonical == "600519.SH"
    assert resolve_symbol("600519.SS").canonical == "600519.SH"
    assert resolve_symbol("000001").canonical == "000001.SZ"
    assert resolve_symbol("920599").canonical == "920599.BJ"

    with pytest.raises(SymbolError):
        resolve_symbol("SH000001")  # index expressed as Shanghai stock
    with pytest.raises(SymbolError):
        resolve_symbol("000001.SH")
    with pytest.raises(SymbolError):
        resolve_symbol("900901")  # Shanghai B share
    with pytest.raises(SymbolError):
        resolve_symbol("200002")  # Shenzhen B share


def test_tencent_rejects_payload_for_another_security(monkeypatch):
    adapter = TencentAdapter()
    monkeypatch.setattr(
        adapter, "_fetch", lambda symbol: _tencent_payload()
    )
    with pytest.raises(AdapterError):
        adapter.get_quote("000001")


def test_sina_rejects_payload_for_another_security(monkeypatch):
    from yanzhi_gateway.adapters.sina_adapter import SinaAdapter

    adapter = SinaAdapter()
    monkeypatch.setattr(
        adapter, "_fetch", lambda symbol: _sina_payload()
    )
    with pytest.raises(AdapterError):
        adapter.get_quote("000001")


def test_data_digest_ignores_call_order_but_evidence_digest_sees_validation():
    quote = _env("600519", {"price": 100.0})
    profile = _env("600519", {"industry": "白酒"})

    a, b = RunManifest(), RunManifest()
    a.record("get_quote", {"symbol": "600519.SH"}, quote)
    a.record("get_profile", {"symbol": "600519.SH"}, profile)
    b.record("get_profile", {"symbol": "600519.SH"}, profile)
    b.record("get_quote", {"symbol": "600519.SH"}, quote)
    assert a.data_digest() == b.data_digest()
    assert a.evidence_digest() == b.evidence_digest()

    ok = _env("600519", {"price": 100.0}, {"status": "ok", "checked": ["price"]})
    conflict = _env(
        "600519",
        {"price": 100.0},
        {
            "status": "conflict",
            "checked": ["price"],
            "conflicts": [{"field": "price", "diff_pct": 3.0}],
        },
    )
    m1, m2 = RunManifest(), RunManifest()
    m1.record("get_quote", {"symbol": "600519.SH"}, ok)
    m2.record("get_quote", {"symbol": "600519.SH"}, conflict)
    assert m1.data_digest() == m2.data_digest()
    assert m1.evidence_digest() != m2.evidence_digest()


def test_manifest_records_failures():
    manifest = RunManifest()
    manifest.record("get_quote", {"symbol": "600519.SH"}, _env("600519", {"price": 1}))
    manifest.record_error("get_profile", {"symbol": "600519.SH"}, "SOURCE_ERROR")
    snapshot = manifest.to_dict()
    assert snapshot["failures"] == 1
    assert snapshot["complete"] is False
    assert snapshot["entries"][0]["status"] in {"ok", "error"}


def test_compare_date_only_vs_aware_does_not_raise():
    from yanzhi_gateway.crosscheck import compare

    result = compare(
        {"price": 100.0},
        {"price": 100.0},
        primary_as_of="2026-11-23",
        secondary_as_of="2026-11-23T10:00:00+08:00",
    )
    assert result["status"] == "partial"  # time unknown on one side
    assert "time_note" in result


def test_index_codes_are_rejected():
    with pytest.raises(SymbolError):
        resolve_symbol("399001")  # Shenzhen index
    with pytest.raises(SymbolError):
        resolve_symbol("SZ399001")
    assert resolve_symbol("510300").market == "SH"  # ETF is supported for rotation


def test_evidence_digest_tracks_checked_coverage():
    a = _env("600519", {"price": 100.0}, {"status": "ok", "checked": ["price"]})
    b = _env(
        "600519",
        {"price": 100.0},
        {"status": "ok", "checked": ["price", "amount"]},
    )
    m1, m2 = RunManifest(), RunManifest()
    m1.record("get_quote", {"symbol": "600519.SH"}, a)
    m2.record("get_quote", {"symbol": "600519.SH"}, b)
    assert m1.data_digest() == m2.data_digest()
    assert m1.evidence_digest() != m2.evidence_digest()


def test_sanitize_error_redacts_common_credential_shapes():
    from yanzhi_gateway.utils import sanitize_error

    sample = 'Authorization: Bearer abc.def-123 {"token":"sk-live-xyz"} token=plain'
    cleaned = sanitize_error(sample)
    assert "abc.def-123" not in cleaned
    assert "sk-live-xyz" not in cleaned
    assert "plain" not in cleaned


def test_cross_note_reason_is_escaped():
    snapshot = {
        "symbol": "600519",
        "quote": {
            "data": {"name": "测试", "price": 10.0, "change_pct": 0.0},
            "provenance": {
                "source": "a",
                "as_of": "2026-11-23",
                "cross_check": {
                    "status": "time_mismatch",
                    "reason": "<b>unsafe</b>",
                },
            },
        },
        "profile": {"data": {"name": "测试"}, "provenance": {"source": "a", "as_of": "2026-11-23"}},
        "financials": {
            "data": {"periods": ["20250930"], "indicators": {"eps_basic": {"label": "EPS", "unit": "元/股", "definition": "d", "values": {"20250930": 1.0}}}},
            "provenance": {"source": "a", "as_of": "20250930"},
        },
        "manifest": {"digest": "abc", "data_digest": "abc", "evidence_digest": "def"},
    }
    page = render_report(snapshot)
    assert "<b>unsafe</b>" not in page
    assert "&lt;b&gt;" in page


def test_cached_unverified_payload_is_flagged_on_read(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult, DataAdapter
    from yanzhi_gateway.cache import SqliteCache

    class Ok(DataAdapter):
        name = "ok"

        def get_financials(self, symbol, periods=4):
            return AdapterResult(
                data={"periods": ["20250930"], "indicators": {}},
                source="ok",
                endpoint="x",
                as_of="2025-09-30",
            )

    monkeypatch.setattr(srv, "_adapter", Ok())
    cache = SqliteCache(tmp_path / "cache.db")
    monkeypatch.setattr(srv, "_cache", cache)
    key = srv._cache_key("financials", "600519.SH", "p1")
    cache.put(
        key,
        {
            "data": {"symbol": "600519", "periods": [], "indicators": {}},
            "source": "sina",
            "endpoint": "x",
            "as_of": "2025-09-30",
            "fields": {"identity_verified": False},
            "degraded": False,
            "degraded_reason": "",
        },
        ttl=300,
        source="sina",
    )
    result = srv.get_financials("600519", 1)
    assert result["provenance"]["degraded"] is True
    assert "身份" in result["provenance"]["degraded_reason"]


def test_gateway_flags_unverified_identity(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult, DataAdapter
    from yanzhi_gateway.cache import SqliteCache

    class Unverified(DataAdapter):
        name = "unverified"

        def get_financials(self, symbol, periods=4):
            return AdapterResult(
                data={"periods": ["20250930"], "indicators": {}},
                source="unverified",
                endpoint="x",
                as_of="2025-09-30",
                identity_verified=False,
            )

    monkeypatch.setattr(srv, "_adapter", Unverified())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.get_financials("600519", 1)
    assert result["provenance"]["degraded"] is True
    assert "身份" in result["provenance"]["degraded_reason"]


def test_unverified_financial_source_is_not_counted_as_evidence():
    from yanzhi_gateway.adapters.base import AdapterResult, DataAdapter
    from yanzhi_gateway.adapters.multi import MultiSourceAdapter
    from yanzhi_gateway.crosscheck import FIN_INDICATORS

    class Verified(DataAdapter):
        name = "verified"

        def get_financials(self, symbol, periods=4):
            return AdapterResult(
                data={
                    "periods": ["20250930"],
                    "indicators": {
                        "eps_basic": {
                            "definition": FIN_INDICATORS["eps_basic"]["definition"],
                            "values": {"20250930": 1.0},
                        }
                    },
                },
                source="verified",
                endpoint="x",
                as_of="2025-09-30",
            )

    class Unverified(Verified):
        name = "unverified"

        def get_financials(self, symbol, periods=4):
            result = super().get_financials(symbol, periods)
            result.identity_verified = False
            return result

    adapter = MultiSourceAdapter(Verified(), [Unverified()])
    result = adapter.get_financials("600519")
    assert result.cross_check["status"] == "unavailable"
    assert "身份" in result.cross_check["reason"]


def test_manifest_reports_run_consistency(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    run_id = srv.reset_run_manifest()["run_id"]
    srv.get_quote("600519")

    good = srv.get_run_manifest(expected_run_id=run_id, symbol="600519")
    assert good["consistent"] is True

    bad_run = srv.get_run_manifest(expected_run_id="wrong", symbol="600519")
    assert bad_run["consistent"] is False
    assert "run_id" in bad_run["problems"]

    bad_symbol = srv.get_run_manifest(expected_run_id=run_id, symbol="000001")
    assert bad_symbol["consistent"] is False
    assert "symbol" in bad_symbol["problems"]


def test_evidence_digest_includes_identity_flag():
    a = _env("600519", {"price": 100.0})
    b = _env("600519", {"price": 100.0})
    a["provenance"]["fields"]["identity_verified"] = True
    b["provenance"]["fields"]["identity_verified"] = False
    m1, m2 = RunManifest(), RunManifest()
    m1.record("get_financials", {"symbol": "600519.SH"}, a)
    m2.record("get_financials", {"symbol": "600519.SH"}, b)
    assert m1.data_digest() == m2.data_digest()
    assert m1.evidence_digest() != m2.evidence_digest()


def test_empty_financials_are_rejected(monkeypatch):
    import pandas as pd

    from yanzhi_gateway.adapters.akshare_adapter import AkshareAdapter

    class FakeAk:
        def stock_financial_analysis_indicator_em(self, **kwargs):
            return pd.DataFrame(
                {
                    "SECUCODE": ["600519.SH"],
                    "REPORT_DATE": ["2025-09-30"],
                    "EPSJB": [None],
                }
            )

    monkeypatch.setattr(AkshareAdapter, "_ak", lambda self: FakeAk())
    with pytest.raises(AdapterError):
        AkshareAdapter().get_financials("600519")


def test_restatement_conflicts_are_exposed(monkeypatch):
    import pandas as pd

    from yanzhi_gateway.adapters.akshare_adapter import AkshareAdapter

    class FakeAk:
        def stock_financial_analysis_indicator_em(self, **kwargs):
            return pd.DataFrame(
                {
                    "SECUCODE": ["600519.SH", "600519.SH"],
                    "REPORT_DATE": ["2025-09-30", "2025-09-30"],
                    "NOTICE_DATE": ["2025-10-25", "2025-11-25"],
                    "EPSJB": [1.0, 1.1],
                    "TOTALOPERATEREVE": [900e8, 870e8],
                }
            )

    monkeypatch.setattr(AkshareAdapter, "_ak", lambda self: FakeAk())
    result = AkshareAdapter().get_financials("600519", 4)
    assert "20250930" in result.data["version_conflicts"]
    assert result.fields["reporting_scope"] == "合并报表"


def test_only_quarter_ends_are_financial_periods():
    from yanzhi_gateway.utils import is_report_period

    assert is_report_period("20250930")
    assert is_report_period("20241231")
    assert not is_report_period("20251130")
    assert not is_report_period("20251330")


def test_run_scoped_manifest_isolates_concurrent_runs(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    run_a = srv.reset_run_manifest()["run_id"]
    run_b = srv.reset_run_manifest()["run_id"]
    srv.get_quote("600519", run_id=run_a)
    data_a = srv.get_run_manifest(expected_run_id=run_a, symbol="600519")
    data_b = srv.get_run_manifest(expected_run_id=run_b, symbol="600519")
    assert data_a["tool_calls"] == 1
    assert data_b["tool_calls"] == 0


def test_manifest_accepts_prefixed_symbol_forms(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    run_id = srv.reset_run_manifest()["run_id"]
    srv.get_quote("SH600519")
    result = srv.get_run_manifest(expected_run_id=run_id, symbol="600519.SH")
    assert result["consistent"] is True


def test_tushare_uses_only_consolidated_statements(monkeypatch):
    import pandas as pd

    from yanzhi_gateway.adapters.tushare_adapter import TushareAdapter

    class FakePro:
        def income(self, ts_code, fields):
            return pd.DataFrame(
                {
                    "ts_code": ["600519.SH", "600519.SH"],
                    "end_date": ["2025-09-30", "2025-09-30"],
                    "report_type": ["1", "2"],
                    "revenue": [100e8, 999e8],
                    "oper_cost": [10e8, 1e8],
                    "n_income": [50e8, 1e8],
                    "n_income_attr_p": [49e8, 1e8],
                }
            )

        def balancesheet(self, ts_code, fields):
            return pd.DataFrame(
                {
                    "ts_code": ["600519.SH"],
                    "end_date": ["2025-09-30"],
                    "report_type": ["1"],
                    "total_assets": [1000e8],
                    "total_liab": [200e8],
                }
            )

    adapter = TushareAdapter(token="test")
    monkeypatch.setattr(adapter, "_pro", lambda: FakePro())
    result = adapter.get_financials("600519", 4)
    values = result.data["indicators"]
    assert result.fields["reporting_scope"] == "合并报表"
    assert values["revenue"]["values"]["20250930"] == 100e8
    assert values["net_profit_parent"]["values"]["20250930"] == 49e8
    assert values["gross_margin"]["values"]["20250930"] == 90.0
    assert values["net_margin"]["values"]["20250930"] == 50.0
    assert values["debt_ratio"]["values"]["20250930"] == 20.0


def _fixture_tools(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    adapter = FixtureAdapter()
    monkeypatch.setattr(srv, "_adapter", adapter)
    monkeypatch.setattr(srv, "_history_adapter", adapter)
    monkeypatch.setattr(srv, "_announcement_adapter", adapter)
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))


def test_history_and_announcements_tools(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    history = srv.get_history("600519", 10)
    assert len(history["data"]["days"]) == 10
    assert history["data"]["days"][-1]["date"] == "2026-11-20"
    announcements = srv.get_announcements("600519", 90)
    assert announcements["data"]["items"]


def test_valuation_and_risk_are_derived_from_checked_inputs(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    valuation = srv.get_valuation("600519")
    assert valuation["data"]["pe_static"] == pytest.approx(21.57, abs=0.02)
    assert valuation["data"]["pb"] == pytest.approx(6.82, abs=0.02)
    assert valuation["data"]["annual_period"] == "20241231"
    assert valuation["provenance"]["source"] == "derived"

    risk = srv.get_risk("600519", 12)
    assert risk["data"]["annualized_volatility_pct"] is not None
    assert risk["data"]["max_drawdown_pct"] <= 0
    assert risk["data"]["window"]["observations"] == 12


def test_announcements_drop_unidentified_rows_and_flag_truncation(monkeypatch):
    import sys

    import pandas as pd

    from yanzhi_gateway.adapters.announcement_adapter import AnnouncementAdapter

    rows = 101
    frame = pd.DataFrame(
        {
            "代码": ["600519"] * rows + [None],
            "简称": ["贵州茅台"] * (rows + 1),
            "公告标题": [f"公告{i}" for i in range(rows)] + ["他司公告"],
            "公告时间": ["2026-11-20"] * (rows + 1),
            "公告链接": ["https://www.cninfo.com.cn/"] * (rows + 1),
        }
    )

    class FakeAk:
        def stock_zh_a_disclosure_report_cninfo(self, **kwargs):
            return frame

    monkeypatch.setitem(sys.modules, "akshare", FakeAk())
    result = AnnouncementAdapter().get_announcements("600519", 90)
    assert all(item["title"] != "他司公告" for item in result.data["items"])
    assert result.data["truncated"] is True
    assert result.data["total_items"] == rows


def test_st_price_limits_are_detected():
    from yanzhi_gateway.server import price_limit_for
    from yanzhi_gateway.utils import resolve_symbol

    assert price_limit_for(resolve_symbol("600519.SH"), "贵州茅台") == (0.10, "board")
    assert price_limit_for(resolve_symbol("600519.SH"), "ST茅台") == (0.10, "st")
    assert price_limit_for(resolve_symbol("300750.SZ"), "*ST宁德") == (0.20, "st")
    assert price_limit_for(resolve_symbol("920001.BJ"), "ST北交") == (0.30, "st")


def test_backtest_supports_vwap_impact_participation_and_drift(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    result = srv.run_backtest(
        "600519",
        strategy="buy_hold",
        days=10,
        execution="next_vwap",
        impact_bps=3,
        max_participation_pct=50,
        initial_capital=500_000,
        rebalance="none",
        position_pct=60,
    )
    assert "error" not in result
    p = result["data"]["params"]
    assert p["execution"] == "next_vwap"
    assert p["impact_bps"] == 3
    assert p["max_participation_pct"] == 50
    assert p["rebalance"] == "none"
    assert p["initial_capital"] == 500_000


def test_backtest_supports_adjust_open_execution_partial_and_slippage(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    result = srv.run_backtest(
        "600519",
        strategy="buy_hold",
        days=10,
        execution="next_open",
        position_pct=50,
        slippage_bps=5,
        adjust="qfq",
    )
    assert "error" not in result
    assert result["data"]["price_basis"] == "qfq"
    assert result["data"]["params"]["execution"] == "next_open"
    assert result["data"]["params"]["position_pct"] == 50
    assert result["data"]["params"]["slippage_bps"] == 5


def test_backtest_rejects_invalid_new_parameters(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    for kwargs, needle in (
        ({"execution": "same_day"}, "execution"),
        ({"slippage_bps": 201}, "slippage_bps"),
        ({"position_pct": 0}, "position_pct"),
        ({"adjust": "foo"}, "adjust"),
        ({"price_limit_pct": 0.5}, "price_limit_pct"),
    ):
        result = srv.run_backtest("600519", strategy="buy_hold", days=10, **kwargs)
        assert "error" in result
        assert needle in result["error"]


def test_backtest_can_proceed_with_unverified_gaps_when_allowed(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    _fixture_tools(monkeypatch, tmp_path)

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
                    "calendar_unverified_gaps": ["2026-01-07"],
                    "price_basis": "qfq",
                },
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    result = srv.run_backtest(
        "600519", strategy="buy_hold", days=5, allow_calendar_gaps=True
    )
    assert "error" not in result
    assert result["data"]["calendar_unverified_gaps"] == ["2026-01-07"]
    assert "顺延" in result["provenance"]["degraded_reason"]


def test_backtest_refuses_unverified_calendar_gaps(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    _fixture_tools(monkeypatch, tmp_path)

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
                    "calendar_unverified_gaps": ["2026-01-07"],
                    "price_basis": "qfq",
                },
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    result = srv.run_backtest("600519", strategy="buy_hold", days=5)
    assert "error" in result
    assert "两源共缺" in result["error"]


def test_price_limit_override_and_disable(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    custom = srv.run_backtest(
        "600519", strategy="buy_hold", days=10, price_limit_pct=0.05
    )
    assert custom["data"]["params"]["limit_pct"] == 0.05
    disabled = srv.run_backtest(
        "600519", strategy="buy_hold", days=10, price_limit_pct=0
    )
    assert disabled["data"]["params"]["limit_pct"] is None


def test_backtest_tool_uses_fixture_history(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    result = srv.run_backtest("600519", strategy="buy_hold", days=10)
    assert result["data"]["metrics"]["total_return_pct"] is not None
    assert result["data"]["window"]["observations"] == 10
    assert result["provenance"]["source"] == "derived"
    # Demo data must never claim verified identity or untagged results.
    assert result["data"]["demo"] is True
    assert result["data"]["history_identity_verified"] is False
    assert "演示" in result["provenance"]["degraded_reason"]
    assert result["provenance"]["fields"]["identity_verified"] is False
    history = srv.get_history("600519", 10)
    assert history["provenance"]["fields"]["identity_verified"] is False


def test_unexpected_tool_failure_is_recorded(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)

    class BrokenCache:
        def get(self, key):
            raise RuntimeError("database is locked")

    monkeypatch.setattr(srv, "_cache", BrokenCache())
    run_id = srv.reset_run_manifest()["run_id"]
    tool = srv.mcp._tool_manager.get_tool("get_quote")
    result = tool.fn(symbol="600519.SH", run_id=run_id)
    assert result.is_error is True
    manifest = srv.get_run_manifest(expected_run_id=run_id, symbol="600519")
    assert manifest["failures"] == 1
    assert manifest["complete"] is False


def test_delayed_stale_cache_write_cannot_overwrite_newer(tmp_path):
    from datetime import datetime, timedelta

    from yanzhi_gateway.cache import SqliteCache
    from yanzhi_gateway.provenance import CST

    cache = SqliteCache(tmp_path / "cache.db")
    now = datetime.now(CST)
    newer = {
        "data": {"symbol": "600519", "days": [{"date": "2026-11-23", "close": 11.0}]},
        "as_of": "2026-11-23",
        "fetched_at": now.isoformat(),
    }
    older = {
        "data": {"symbol": "600519", "days": [{"date": "2026-11-23", "close": 10.0}]},
        "as_of": "2026-11-23",
        "fetched_at": (now - timedelta(hours=1)).isoformat(),
    }
    cache.put("k", newer, 3600, "eastmoney")
    cache.put("k", older, 3600, "eastmoney")
    assert cache.get("k")["data"]["days"][0]["close"] == 11.0


def test_unknown_tool_arguments_are_rejected_not_defaulted():
    import pytest as _pytest
    from pydantic import ValidationError

    from yanzhi_gateway import server as srv

    tool = srv.mcp._tool_manager.get_tool("run_backtest")
    with _pytest.raises(ValidationError):
        tool.fn_metadata.validate_arguments(
            {"symbol": "600519.SH", "strategy": "buy_hold", "days": 5, "fee_bp": 200}
        )


def test_evicted_run_cannot_be_exported(tmp_path):
    from yanzhi_gateway import server as srv

    run_id = "evictedexport"
    srv._manifest_for(run_id)
    result = srv.export_run_archive(run_id, str(tmp_path))
    assert "error" in result
    assert not (tmp_path / f"{run_id}.json").exists()


def test_evicted_run_is_not_reported_complete():
    from yanzhi_gateway import server as srv

    run_id = "evictedtest1"
    srv._manifest_for(run_id)
    manifest = srv.get_run_manifest(expected_run_id=run_id, symbol="600519")
    assert manifest["complete"] is False
    assert manifest["rebuilt"] is True
    assert "run_evicted_or_unknown" in manifest["problems"]


def test_boolean_numeric_parameters_are_rejected():
    from yanzhi_gateway import server as srv

    result = srv.run_backtest("600519", strategy="buy_hold", days=5, fee_bps=False)
    assert "error" in result
    assert "布尔" in result["error"]


def test_mcp_validation_failure_is_recorded(tmp_path):
    import asyncio
    import json

    from yanzhi_gateway import server as srv

    run_id = srv.reset_run_manifest()["run_id"]
    tool = srv.mcp._tool_manager.get_tool("run_backtest")
    try:
        asyncio.run(
            srv.mcp._tool_manager.call_tool(
                "run_backtest",
                {"symbol": "600519.SH", "fee_bp": 200, "run_id": run_id},
                None,
            )
        )
    except Exception:
        pass
    manifest = srv.get_run_manifest(expected_run_id=run_id, symbol="600519")
    assert manifest["failures"] == 1
    assert manifest["complete"] is False
    exported = srv.export_run_archive(run_id, str(tmp_path))
    assert exported["tool_calls"] == 1
    payload = json.loads(open(exported["path"], encoding="utf-8").read())
    assert payload["calls"][0]["envelope"]["error_code"] == "INVALID_ARGUMENTS"


def test_mcp_strict_validation_rejects_boolean_fee():
    import pytest as _pytest
    from pydantic import ValidationError

    from yanzhi_gateway import server as srv

    tool = srv.mcp._tool_manager.get_tool("run_backtest")
    with _pytest.raises(ValidationError):
        tool.fn_metadata.validate_arguments(
            {"symbol": "600519.SH", "days": 5, "fee_bps": False}
        )


def test_non_finite_fee_error_is_strict_json_in_archive(monkeypatch, tmp_path):
    import json

    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    run_id = srv.reset_run_manifest()["run_id"]
    result = srv.run_backtest(
        "600519", strategy="buy_hold", days=10, fee_bps=float("inf"), run_id=run_id
    )
    assert "error" in result
    exported = srv.export_run_archive(run_id, str(tmp_path))
    text = open(exported["path"], encoding="utf-8").read()
    assert "Infinity" not in text
    payload = json.loads(text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    assert payload["calls"][0]["args"]["fee_bps"] == "inf"


def test_run_backtest_pins_its_run_across_a_reset(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    run_id = srv.reset_run_manifest()["run_id"]
    original = srv.compute_backtest

    def resetting(*args, **kwargs):
        srv.reset_run_manifest()
        return original(*args, **kwargs)

    monkeypatch.setattr(srv, "compute_backtest", resetting)
    srv.run_backtest("600519", strategy="buy_hold", days=10)
    tools = [entry.tool for entry in srv._manifests[run_id].entries]
    assert "get_history" in tools and "run_backtest" in tools
    assert "get_profile" in tools


def test_failed_backtest_is_archived_with_its_arguments(monkeypatch, tmp_path):
    import json

    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    run_id = srv.reset_run_manifest()["run_id"]
    result = srv.run_backtest("600519", strategy="buy_hold", days=4, run_id=run_id)
    assert "error" in result
    exported = srv.export_run_archive(run_id, str(tmp_path))
    payload = json.loads(open(exported["path"], encoding="utf-8").read())
    assert exported["tool_calls"] == 1
    call = payload["calls"][0]
    assert call["tool"] == "run_backtest"
    assert call["args"]["days"] == 4
    assert call["args"]["execution"] == "next_close"
    assert call["args"]["adjust"] == "qfq"
    assert call["args"]["allow_calendar_gaps"] is False
    assert call["envelope"]["error_code"] == "SOURCE_ERROR"


def test_export_run_archive_writes_calls(monkeypatch, tmp_path):
    import json

    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    run_id = srv.reset_run_manifest()["run_id"]
    srv.get_quote("600519", run_id=run_id)
    exported = srv.export_run_archive(run_id, str(tmp_path))
    path = exported["path"]
    payload = json.loads(open(path, encoding="utf-8").read())
    assert payload["run_id"] == run_id
    assert payload["calls"][0]["tool"] == "get_quote"
    assert payload["manifest"]["tool_calls"] == 1
    assert "模型回答" in payload["note"]


def test_cache_key_includes_schema_version():
    from yanzhi_gateway.server import SCHEMA_VERSION, adapter_fingerprint
    from yanzhi_gateway.adapters.fixture import FixtureAdapter

    fingerprint = adapter_fingerprint(FixtureAdapter())
    assert fingerprint.endswith("]")
    assert SCHEMA_VERSION in fingerprint
    assert SCHEMA_VERSION != "v1"


def test_fixture_report_is_labelled_as_demo(monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    page = render_report(build_snapshot("600519"))
    assert "演示数据" in page
    assert "【演示】" in page
    assert "演示参考价" in page
    assert "非真实行情" in page


def test_backtest_rejects_an_adjusted_series_missing_a_traded_day(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv

    _fixture_tools(monkeypatch, tmp_path)
    original = srv.get_history

    def gapped(symbol, days, **kwargs):
        envelope = original(symbol, days, **kwargs)
        envelope["data"]["adjusted_missing_days"] = ["2026-11-18"]
        return envelope

    monkeypatch.setattr(srv, "get_history", gapped)
    run_id = srv.reset_run_manifest()["run_id"]
    result = srv.run_backtest(
        "600519", strategy="buy_hold", days=10, execution="next_open", run_id=run_id
    )
    assert "复权主序列缺少" in result["error"]
    calls = [entry for entry in srv._manifests[run_id].entries if entry.tool == "run_backtest"]
    assert calls and calls[0].args["execution"] == "next_open"
