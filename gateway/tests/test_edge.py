from __future__ import annotations

import pytest

from yanzhi_gateway import server as srv
from yanzhi_gateway.adapters.base import AdapterError, AdapterResult, DataAdapter
from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.adapters.multi import MultiSourceAdapter
from yanzhi_gateway.cache import SqliteCache
from yanzhi_gateway.report import render_report
from yanzhi_gateway.utils import SymbolError, normalize_symbol


class _AlwaysFail(DataAdapter):
    name = "always-fail"

    def get_quote(self, symbol: str):
        raise AdapterError("boom")

    def get_profile(self, symbol: str):
        raise AdapterError("boom")

    def get_financials(self, symbol: str, periods: int = 4):
        raise AdapterError("boom")


def test_all_sources_fail_raises():
    adapter = MultiSourceAdapter(_AlwaysFail(), [_AlwaysFail()])
    with pytest.raises(AdapterError):
        adapter.get_quote("600519")


def test_server_returns_structured_error(monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "_adapter", _AlwaysFail())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.get_quote("600519")
    assert "error" in result
    assert "hint" in result
    assert "boom" in result["error"]


def test_server_rejects_bad_symbol(monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.get_quote("ABC")
    assert "error" in result
    assert "symbol" in result


def test_symbol_normalization_rejects_short_codes():
    with pytest.raises(SymbolError):
        normalize_symbol("6005")
    with pytest.raises(SymbolError):
        normalize_symbol("600519.SH.X")


def test_multisource_reuses_last_error_reason():
    adapter = MultiSourceAdapter(_AlwaysFail(), [_AlwaysFail()])
    with pytest.raises(AdapterError) as excinfo:
        adapter.get_financials("600519")
    assert "always-fail" in str(excinfo.value)


def test_report_survives_profile_and_financial_errors():
    snapshot = {
        "symbol": "600519",
        "quote": {
            "data": {"name": "测试", "price": 10.0, "change_pct": 0.0},
            "provenance": {"source": "x", "as_of": "2026-11-23"},
        },
        "profile": {"error": "profile source down"},
        "financials": {"error": "financial source down"},
        "manifest": {"digest": "abc"},
    }
    page = render_report(snapshot)
    assert "测试" in page
    assert "数据获取失败" not in page
    assert "本次未能获取财报" in page


def test_quote_payload_missing_price_is_rejected(monkeypatch):
    from yanzhi_gateway.adapters.tencent_adapter import TencentAdapter

    parts = ["1", "停牌股", "600519", "0", "0", "0", "0", "0", "0"] + [""] * 21
    parts += ["20261123150000", "0", "0", "0", "0", "x", "0", "0", "0", "0", ""]
    parts += ["0", "0", "0", "0", "0", "0", "0", "0"]
    payload = 'v_sh600519="' + "~".join(parts) + '";'

    adapter = TencentAdapter()
    monkeypatch.setattr(adapter, "_fetch", lambda symbol: payload)
    with pytest.raises(AdapterError):
        adapter.get_quote("600519")
