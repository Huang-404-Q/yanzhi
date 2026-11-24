from __future__ import annotations

from yanzhi_gateway.rotation import run_rotation


def _series(days: int, drift: float, start: float = 100.0):
    out = {}
    price = start
    for i in range(days):
        price *= 1 + drift
        out[f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}"] = round(price, 4)
    return out


def test_rotation_picks_stronger_asset_and_executes_next_day():
    prices = {"A": _series(90, 0.01), "B": _series(90, 0.0)}
    result = run_rotation(
        prices, lookback=10, top_n=1, rebalance="monthly", fee_bps=0
    )
    assert result["rebalance_count"] >= 1
    for item in result["rebalances"]:
        assert item["signal_date"] < item["execute_date"]
        assert "A" in item["holdings"]


def test_rotation_goes_to_cash_when_all_momentum_is_negative():
    prices = {"A": _series(90, -0.01), "B": _series(90, -0.005)}
    result = run_rotation(
        prices, lookback=10, top_n=1, rebalance="monthly", fee_bps=0
    )
    assert result["rebalances"]
    assert all(not item["holdings"] for item in result["rebalances"])


def test_rotation_turnover_costs_reduce_return():
    prices = {"A": _series(90, 0.01), "B": _series(90, -0.005)}
    free = run_rotation(prices, lookback=10, top_n=1, rebalance="weekly", fee_bps=0)
    paid = run_rotation(prices, lookback=10, top_n=1, rebalance="weekly", fee_bps=50)
    assert paid["metrics"]["total_return_pct"] < free["metrics"]["total_return_pct"]
    assert paid["avg_turnover_pct"] >= 0


def test_rotation_tool_uses_one_history_fetch_per_symbol(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache

    class FakeHistory:
        name = "fake-history"
        calls = []

        def get_history(self, symbol, days=120, adjust="none"):
            self.calls.append(symbol)
            code = symbol.split(".")[0]
            drift = 0.008 if code == "600519" else 0.002
            rows = [
                {"date": date, "close": price}
                for date, price in _series(90, drift).items()
            ]
            return AdapterResult(
                data={"symbol": code, "days": rows, "price_basis": "qfq"},
                source="eastmoney",
                endpoint="fake",
                as_of=rows[-1]["date"],
                fields={"identity_verified": True},
            )

    fake = FakeHistory()
    monkeypatch.setattr(srv, "_history_adapter", fake)
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_rotation_backtest(
        ["600519.SH", "000001.SZ"], lookback=10, top_n=1, days=90
    )
    assert "error" not in result
    assert result["data"]["rebalance_count"] >= 1
    assert sorted(fake.calls) == ["000001.SZ", "600519.SH"]


def test_parameter_sweep_tool_returns_a_plateau(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            rows = [
                {"date": date, "close": price}
                for date, price in _series(90, 0.003).items()
            ]
            return AdapterResult(
                data={"symbol": "600519", "days": rows, "price_basis": "qfq"},
                source="eastmoney", endpoint="fake", as_of=rows[-1]["date"],
                fields={"identity_verified": True},
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_parameter_sweep(
        "600519.SH", fast_min=2, fast_max=4, slow_min=5, slow_max=8, step=1, days=90
    )
    assert "error" not in result
    assert result["data"]["cells"] >= 1
    assert result["data"]["best"]["fast"] < result["data"]["best"]["slow"]


def test_rotation_first_build_counts_the_cash_leg():
    prices = {"A": _series(60, 0.01)}
    result = run_rotation(prices, lookback=10, top_n=1, rebalance="monthly", fee_bps=100)
    assert result["rebalances"]
    assert result["rebalances"][0]["turnover_pct"] == 100.0


def test_etf_codes_are_accepted():
    from yanzhi_gateway.utils import resolve_symbol

    assert resolve_symbol("510300.SH").market == "SH"
    assert resolve_symbol("159915.SZ").market == "SZ"


def test_plateau_neighbors_follow_the_grid_step(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            rows = [
                {"date": date, "close": price}
                for date, price in _series(90, 0.003).items()
            ]
            return AdapterResult(
                data={"symbol": "600519", "days": rows, "price_basis": "qfq"},
                source="eastmoney", endpoint="fake", as_of=rows[-1]["date"],
                fields={"identity_verified": True},
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_parameter_sweep(
        "600519.SH", fast_min=2, fast_max=6, slow_min=5, slow_max=9, step=2, days=90
    )
    assert "error" not in result
    assert len(result["data"]["best_neighbors"]) >= 2
