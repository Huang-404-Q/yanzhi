from __future__ import annotations

from yanzhi_gateway import server as srv
from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.cache import SqliteCache
from yanzhi_gateway.report import build_snapshot, render_report


def _fixture_server(monkeypatch, tmp_path):
    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))


def test_report_renders_fixture(monkeypatch, tmp_path):
    _fixture_server(monkeypatch, tmp_path)
    snapshot = build_snapshot("600519")
    page = render_report(snapshot)

    assert "贵州茅台" in page
    assert "最近财报" in page
    assert "数据摘要" in page
    assert "证据摘要" in page
    assert "不构成投资建议" in page
    assert snapshot["manifest"]["tool_calls"] == 3


def test_report_escapes_company_name():
    snapshot = {
        "symbol": "600519",
        "quote": {
            "data": {"name": "<script>alert(1)</script>", "price": 10.0},
            "provenance": {"source": "x", "as_of": "2026-11-23"},
        },
        "profile": {"data": {"name": "<script>alert(1)</script>"}, "provenance": {}},
        "financials": {"data": {}, "provenance": {}},
        "manifest": {"digest": "abc"},
    }
    page = render_report(snapshot)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_report_shows_conflict_table():
    snapshot = {
        "symbol": "600519",
        "quote": {
            "data": {"name": "测试", "price": 10.0, "change_pct": 1.0},
            "provenance": {
                "source": "primary",
                "as_of": "2026-11-23",
                "cross_check": {
                    "status": "conflict",
                    "secondary_source": "backup",
                    "conflicts": [
                        {
                            "field": "price",
                            "primary": 10.0,
                            "secondary": 12.0,
                            "diff_pct": 16.67,
                        }
                    ],
                },
            },
        },
        "profile": {"data": {}, "provenance": {}},
        "financials": {"data": {}, "provenance": {}},
        "manifest": {"digest": "abc"},
    }
    page = render_report(snapshot)
    assert "存在分歧" in page
    assert "16.67" in page
    assert "backup" in page


def test_report_error_page_does_not_invent_data():
    snapshot = {
        "symbol": "600519",
        "quote": {"error": "source rate-limited", "symbol": "600519"},
        "profile": {"error": "source rate-limited"},
        "financials": {"error": "source rate-limited"},
        "manifest": {"digest": "abc"},
    }
    page = render_report(snapshot)
    assert "数据获取失败" in page
    assert "source rate-limited" in page
    assert "贵州茅台" not in page


def test_financials_cache_key_separates_period_counts(monkeypatch, tmp_path):
    _fixture_server(monkeypatch, tmp_path)
    srv.get_financials("600519", 2)
    four = srv.get_financials("600519", 4)
    assert len(four["data"]["periods"]) == 4


def test_report_financials_table(monkeypatch, tmp_path):
    _fixture_server(monkeypatch, tmp_path)
    snapshot = build_snapshot("600519")
    page = render_report(snapshot)
    assert "营业总收入" in page
    assert "2025-09-30" in page
