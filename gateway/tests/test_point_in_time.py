from __future__ import annotations

import tempfile

from yanzhi_gateway import server as srv
from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.cache import SqliteCache


def _fixture(monkeypatch, tmp_path):
    adapter = FixtureAdapter()
    monkeypatch.setattr(srv, "_adapter", adapter)
    monkeypatch.setattr(srv, "_announcement_adapter", adapter)
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))


def test_financials_as_of_excludes_a_report_not_yet_disclosed(monkeypatch, tmp_path):
    _fixture(monkeypatch, tmp_path)
    current = srv.get_financials("600519", 4)
    assert current["data"]["periods"][0] == "20250930"
    historical = srv.get_financials("600519", 4, as_of="2025-10-15")
    assert historical["data"]["point_in_time"] is True
    assert historical["data"]["periods"][0] == "20250630"
    assert "20250930" not in historical["data"]["periods"]


def test_announcements_as_of_hides_later_items(monkeypatch, tmp_path):
    _fixture(monkeypatch, tmp_path)
    result = srv.get_announcements("600519", 90, as_of="2026-11-15")
    dates = [item["date"] for item in result["data"]["items"]]
    assert dates and all(date <= "2026-11-15" for date in dates)
    assert result["data"]["point_in_time"] is True


def test_profile_refuses_a_historical_as_of(monkeypatch, tmp_path):
    _fixture(monkeypatch, tmp_path)
    result = srv.get_profile("600519", as_of="2025-01-01")
    assert "当前快照" in result["error"]
