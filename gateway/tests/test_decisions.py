from __future__ import annotations

from yanzhi_gateway.decisions import DecisionStore, evaluate_decision, summarize


def _bars(closes, start_day=1):
    return [
        {
            "date": f"2026-01-{start_day + i:02d}",
            "open": close,
            "high": close,
            "low": close,
            "close": close,
        }
        for i, close in enumerate(closes)
    ]


def _decision(action="buy", horizon=2, **extra):
    return {
        "symbol": "600519.SH",
        "analysis_date": "2026-01-01",
        "action": action,
        "horizon_days": horizon,
        **extra,
    }


def test_decision_store_dedupes_and_lists(tmp_path):
    store = DecisionStore(tmp_path / "d.db")
    first = store.record(**_decision(confidence=70))
    again = store.record(**_decision(confidence=90))
    assert first["id"] == again["id"]
    assert len(store.list()) == 1
    assert store.list("600519.SH")[0]["action"] == "buy"


def test_evaluate_buy_uses_next_close_and_alpha():
    benchmark = _bars([100, 100, 100, 100])
    result = evaluate_decision(_decision("buy", 2), _bars([10, 11, 12, 13]), benchmark)
    assert result["eval_status"] == "completed"
    assert result["entry_date"] == "2026-01-02"
    assert result["entry_price"] == 11
    assert result["stock_return_pct"] == round((13 / 11 - 1) * 100, 4)
    assert result["benchmark_return_pct"] == 0.0
    assert result["direction_correct"] is True
    assert result["alpha_correct"] is True


def test_evaluate_sell_is_correct_when_price_falls():
    result = evaluate_decision(_decision("sell", 2), _bars([10, 10, 9, 8]))
    assert result["direction"] == -1
    assert result["direction_correct"] is True
    assert result["outcome"] == "down"


def test_neutral_band_is_not_directional():
    result = evaluate_decision(_decision("buy", 2), _bars([10, 10, 10.1, 10.1]))
    assert result["outcome"] == "neutral"
    assert result["direction_correct"] is None


def test_hold_claims_no_direction():
    result = evaluate_decision(_decision("hold", 2), _bars([10, 11, 12, 13]))
    assert result["direction"] == 0
    assert result["direction_correct"] is None
    assert result["simulated_return_pct"] is None


def test_target_and_stop_in_the_same_bar_are_ambiguous():
    bars = [
        {"date": "2026-01-01", "close": 10, "high": 10, "low": 10},
        {"date": "2026-01-02", "close": 10, "high": 10, "low": 10},
        {"date": "2026-01-03", "close": 10, "high": 12, "low": 8},
    ]
    result = evaluate_decision(
        _decision("buy", 1, stop_loss=9, target_price=11), bars
    )
    assert result["first_hit"] == "ambiguous"
    assert result["hit_stop_loss"] is True
    assert result["hit_take_profit"] is True
    assert result["simulated_return_pct"] == -10.0


def test_insufficient_forward_bars_is_not_zero():
    result = evaluate_decision(_decision("buy", 5), _bars([10, 11, 12]))
    assert result["eval_status"] == "insufficient_data"
    assert "stock_return_pct" not in result


def test_summary_requires_twenty_samples():
    results = [
        evaluate_decision(_decision("buy", 1), _bars([10, 11, 12])) for _ in range(3)
    ]
    summary = summarize(results)
    assert summary["completed"] == 3
    assert summary["sample_is_meaningful"] is False
    assert summary["direction_accuracy"] == 1.0
    assert summary["note"].startswith("决策质量统计")


def test_record_and_evaluate_tools(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache
    from yanzhi_gateway.decisions import DecisionStore

    monkeypatch.setattr(srv, "_decision_store", DecisionStore(tmp_path / "d.db"))
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": _bars([10, 11, 12, 13, 14, 15]),
                    "price_basis": "qfq",
                },
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-06",
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(
        srv, "get_index_history", lambda days=500, as_of="": (_bars([100, 100, 100, 100, 100, 100], 1), "")
    )
    recorded = srv.record_decision("600519.SH", "2026-01-01", "buy", horizon_days=2, confidence=70)
    assert recorded["ok"] is True
    evaluated = srv.evaluate_decisions("600519.SH", as_of="2026-01-10")
    assert evaluated["data"]["summary"]["completed"] == 1
    assert evaluated["data"]["items"][0]["direction_correct"] is True
    assert evaluated["data"]["items"][0]["alpha_pct"] == evaluated["data"]["items"][0]["stock_return_pct"]
