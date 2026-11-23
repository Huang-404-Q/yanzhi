from __future__ import annotations

import pytest

from yanzhi_gateway.backtest import run_backtest


def _rows(closes):
    return [{"date": f"2026-01-{i + 1:02d}", "close": c} for i, c in enumerate(closes)]


def test_buy_hold_metrics():
    result = run_backtest(_rows([100, 110, 121]), strategy="buy_hold", fee_bps=0)
    assert result["metrics"]["total_return_pct"] == pytest.approx(21.0)
    assert result["metrics"]["exposure_pct"] == pytest.approx(100.0)
    assert result["benchmark_buy_hold_pct"] == pytest.approx(21.0)
    assert result["metrics"]["trades"] == 1
    # Two real +10% daily returns have zero dispersion: no Sharpe, not 22.45.
    assert result["metrics"]["sharpe"] is None
    # The buy_hold trade is open at the window end: a mark, not an exit sale.
    trade = result["trades_detail"][0]
    assert trade["open"] is True and trade["realized"] is False
    assert "exit_date" not in trade and "exit" not in trade
    assert trade["mark_price"] == 121
    assert result["open_position"]["mark_date"] == "2026-01-03"


def test_flat_geometric_series_has_no_sharpe():
    # Four identical +10% moves: float noise must not become a huge Sharpe.
    result = run_backtest(
        _rows([100, 110, 121, 133.1, 146.41]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] is None


def test_entry_fee_counts_as_drawdown():
    result = run_backtest(_rows([100, 100, 100, 100, 100]), strategy="buy_hold", fee_bps=200)
    assert result["metrics"]["max_drawdown_pct"] == pytest.approx(-2.0)


def test_sell_day_move_belongs_to_the_old_position():
    # Buy at close 12, sell at close 8: the 9→8 move before the sale is held.
    result = run_backtest(
        _rows([10, 11, 12, 9, 8]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-33.3333, abs=1e-4)


def test_ma_cross_execution_day_earns_nothing():
    # Signal turns on at the 20 close; execution is the NEXT close (30), so the
    # 20→30 move before the trade must not be credited.
    result = run_backtest(_rows([10, 10, 10, 20, 30]), strategy="ma_cross", fast=2, slow=3, fee_bps=0)
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["exposure_pct"] == pytest.approx(0.0)
    assert result["benchmark_buy_hold_pct"] == pytest.approx(200.0)


def test_ma_cross_round_trip_uses_execution_prices():
    # Buy at close 30, sell at close 5: 0.3333 * 0.5 - 1 = -83.3333%.
    result = run_backtest(
        _rows([10, 10, 10, 20, 30, 10, 5]), strategy="ma_cross", fast=2, slow=3, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-83.3333, abs=1e-4)


def test_fee_is_charged_on_traded_notional():
    # 100 bps per side on an all-in trade: 0.99 * 0.5 * 1.5 * 0.99 - 1.
    result = run_backtest(
        _rows([10, 10, 10, 20, 20, 10, 15]), strategy="ma_cross", fast=2, slow=3, fee_bps=100
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-26.4925, abs=1e-4)
    closed = [trade for trade in result["trades_detail"] if not trade.get("open")]
    assert closed[-1]["ret_pct"] == pytest.approx(-25.0)
    assert closed[-1]["net_ret_pct"] == pytest.approx(-26.4925, abs=1e-4)


def test_missing_close_is_rejected_not_compressed():
    rows = _rows([10, 10, 10, 20, 30])
    rows[3]["close"] = None
    with pytest.raises(ValueError, match="缺失"):
        run_backtest(rows, strategy="ma_cross", fast=2, slow=3, fee_bps=0)


def test_float_equal_averages_do_not_trigger_a_trade():
    # Economically flat: 1-day MA equals the 2-day MA; float noise must not buy.
    result = run_backtest(
        _rows([10.02, 10.01, 10.01, 10.00, 9.00]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0
    assert result["metrics"]["exposure_pct"] == pytest.approx(0.0)


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        run_backtest(_rows([1, 2, 3]), strategy="ma_cross", fast=3, slow=2)
    with pytest.raises(ValueError):
        run_backtest(_rows([1, 2, 3]), strategy="ma_cross", fast=2, slow=10)
    with pytest.raises(ValueError):
        run_backtest(_rows([1, 2]), strategy="buy_hold")


def test_gateway_refuses_short_window(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_history_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_backtest("600519", strategy="ma_cross", fast=20, slow=60, days=20)
    assert "error" in result
    assert "窗口过短" in result["error"]
    assert "不会自动扩大" in result["error"]


def test_fixture_env_routes_history(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter

    monkeypatch.setattr(srv, "_history_adapter", None)
    monkeypatch.setenv("YANZHI_ADAPTER", "fixture")
    assert isinstance(srv._history_source(), FixtureAdapter)


def test_history_identity_needs_a_close_comparison():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": "2026-01-05", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-06", "close": 11.0, "volume": 110.0, "amount": 1100.0},
    ]
    # Sina answers the same dates but with no closes; one volume match must not
    # be treated as identity evidence.
    sina = [
        {"date": "2026-01-05", "close": None, "volume": 100.0, "amount": None},
        {"date": "2026-01-06", "close": None, "volume": 110.0, "amount": None},
    ]
    cross = _compare_history(em, sina)
    assert cross["status"] == "partial"
    assert cross["price_checked"] == 0
    assert cross["one_sided_close"] == 2
    assert "收盘价" in cross["reason"]


def test_history_cache_key_follows_the_history_route(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.adapters.history_adapter import HistoryAdapter

    monkeypatch.setattr(srv, "_history_adapter", FixtureAdapter())
    fixture_key = srv._cache_key("history", "600519.SH", "d5")
    monkeypatch.setattr(srv, "_history_adapter", HistoryAdapter())
    live_key = srv._cache_key("history", "600519.SH", "d5")
    assert fixture_key != live_key
    assert "fixture" in fixture_key


def test_backtest_params_and_history_source_reach_the_manifest(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_history_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    run_id = srv.reset_run_manifest()["run_id"]
    result = srv.run_backtest("600519", strategy="buy_hold", days=10, fee_bps=0, run_id=run_id)
    entry = [
        item
        for item in srv.get_run_manifest(expected_run_id=run_id, symbol="600519")["entries"]
        if item["tool"] == "run_backtest"
    ][0]
    assert entry["args"]["fee_bps"] == 0
    assert entry["args"]["days"] == 10
    assert entry["args"]["history_source"] == "fixture"
    assert result["provenance"]["fields"]["identity_verified"] is False
