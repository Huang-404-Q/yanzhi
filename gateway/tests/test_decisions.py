from __future__ import annotations

from yanzhi_gateway.decisions import DecisionStore, evaluate_decision, summarize


def _bars(closes, start_day=1):
    return [
        {
            "date": f"2026-01-{start_day + i:02d}",
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1_000_000,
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


def test_neutral_outcome_is_not_counted_as_a_wrong_direction():
    up = evaluate_decision(_decision("buy", 1), _bars([10, 10, 12]))
    flat = evaluate_decision(_decision("buy", 1), _bars([10, 10, 10.1]))
    assert up["direction_correct"] is True
    assert flat["direction_correct"] is None
    summary = summarize([up, flat])
    assert summary["directional"] == 2
    assert summary["directional_evaluable"] == 1
    assert summary["directional_neutral"] == 1
    assert summary["direction_accuracy"] == 1.0


def test_evaluate_skips_duplicate_records_across_run_ids(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache
    from yanzhi_gateway.decisions import DecisionStore

    store = DecisionStore(tmp_path / "d.db")
    monkeypatch.setattr(srv, "_decision_store", store)
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={"symbol": "600519", "days": _bars([10, 11, 12, 13])},
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-04",
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(
        srv, "get_index_history",
        lambda days=500, as_of="": (_bars([100, 100, 100, 100, 100], 1), ""),
    )
    store.record(**_decision("buy", 2, run_id="run-a"))
    store.record(**_decision("buy", 2, run_id="run-b"))
    evaluated = srv.evaluate_decisions("600519.SH", as_of="2026-01-10")
    assert evaluated["data"]["duplicate_records_skipped"] == 1
    assert evaluated["data"]["summary"]["completed"] == 1


def test_locked_limit_up_defers_the_entry_bar():
    bars = [
        {"date": "2026-01-01", "close": 10.0, "high": 10.1, "low": 9.9, "volume": 1e6},
        {"date": "2026-01-02", "close": 11.0, "high": 11.0, "low": 11.0, "volume": 1e6},
        {"date": "2026-01-03", "close": 11.5, "high": 11.6, "low": 11.4, "volume": 1e6},
        {"date": "2026-01-04", "close": 12.0, "high": 12.1, "low": 11.9, "volume": 1e6},
        {"date": "2026-01-05", "close": 12.5, "high": 12.6, "low": 12.4, "volume": 1e6},
    ]
    result = evaluate_decision(
        _decision("buy", 2), bars, limit_pct=0.10
    )
    assert result["entry_delay_bars"] == 1
    assert result["entry_date"] == "2026-01-03"
    assert result["entry_price"] == 11.5
    assert result["exit_date"] == "2026-01-05"


def test_decision_record_rejects_future_dates_and_bad_prices(tmp_path):
    import pytest as _pytest

    store = DecisionStore(tmp_path / "d.db")
    with _pytest.raises(ValueError, match="future"):
        store.record(**_decision("buy", 2, analysis_date="2999-01-01"))
    with _pytest.raises(ValueError, match="entry_price"):
        store.record(**_decision("buy", 2, entry_price=-1))


def test_buy_that_falls_is_wrong_not_up():
    result = evaluate_decision(_decision("buy", 2), _bars([10, 10, 9, 8]))
    assert result["outcome"] == "down"
    assert result["direction_correct"] is False
    summary = summarize([result])
    assert summary["direction_accuracy"] == 0.0


def test_old_decision_outside_history_is_unable():
    result = evaluate_decision(_decision("buy", 2), _bars([10, 11, 12, 13]))
    # Bars start 2026-01-01; a 2024 decision must not be re-anchored to 2026.
    old = _decision("buy", 2)
    old["analysis_date"] = "2024-01-02"
    result = evaluate_decision(old, _bars([10, 11, 12, 13]))
    assert result["eval_status"] == "unable"
    assert "history_out_of_window" in result["unable_reason"]


def test_adverse_excursion_is_zero_when_price_never_moves_against():
    bars = [
        {"date": "2026-01-01", "close": 10.0, "high": 10.1, "low": 9.9, "volume": 1e6},
        {"date": "2026-01-02", "close": 10.0, "high": 10.1, "low": 9.9, "volume": 1e6},
        {"date": "2026-01-03", "close": 10.5, "high": 10.6, "low": 10.4, "volume": 1e6},
    ]
    result = evaluate_decision(_decision("buy", 1), bars)
    assert result["max_adverse_excursion_pct"] == 0.0


def test_sell_simulated_return_is_positive_when_price_falls():
    result = evaluate_decision(_decision("sell", 1), _bars([10, 10, 9]))
    assert result["simulated_return_pct"] == 10.0


def test_as_of_is_normalized_before_comparison(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache
    from yanzhi_gateway.decisions import DecisionStore

    store = DecisionStore(tmp_path / "d.db")
    monkeypatch.setattr(srv, "_decision_store", store)
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={"symbol": "600519", "days": _bars([10, 11, 12, 13, 14])},
                source="eastmoney", endpoint="fake", as_of="2026-01-05",
                fields={"identity_verified": True},
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(
        srv, "get_index_history",
        lambda days=500, as_of="": (_bars([100, 100, 100, 100, 100], 1), ""),
    )
    store.record(**_decision("buy", 2))
    out = srv.evaluate_decisions("600519.SH", as_of="2026-1-5")
    assert out["data"]["as_of"] == "2026-01-05"


def test_rerecording_fills_missing_stop_and_target(tmp_path):
    store = DecisionStore(tmp_path / "d.db")
    first = store.record(**_decision("buy", 2))
    assert first["deduplicated"] is False
    again = store.record(**_decision("buy", 2, stop_loss=9, target_price=12, confidence=80))
    assert again["deduplicated"] is True
    assert again["stop_loss"] == 9
    assert again["target_price"] == 12
    assert again["confidence"] == 80


def test_rerecording_cannot_create_an_invalid_stop_above_target(tmp_path):
    import pytest as _pytest

    store = DecisionStore(tmp_path / "d.db")
    store.record(**_decision("buy", 2, target_price=11))
    with _pytest.raises(ValueError, match="stop_loss"):
        store.record(**_decision("buy", 2, stop_loss=12))


def test_record_requires_an_explicit_horizon(tmp_path):
    import pytest as _pytest

    store = DecisionStore(tmp_path / "d.db")
    row = _decision("buy", 0)
    with _pytest.raises(ValueError, match="horizon_days"):
        store.record(**row)


def test_decision_limit_uses_ex_rights_reference():
    bars = [
        {"date": "2026-01-01", "close": 10.0, "high": 10.1, "low": 9.9, "ref_close": 10.0, "volume": 1e6},
        {"date": "2026-01-02", "close": 10.45, "high": 10.45, "low": 10.45, "ref_close": 9.5, "volume": 1e6},
        {"date": "2026-01-03", "close": 10.6, "high": 10.7, "low": 10.5, "ref_close": 10.45, "volume": 1e6},
        {"date": "2026-01-04", "close": 10.7, "high": 10.8, "low": 10.6, "ref_close": 10.6, "volume": 1e6},
    ]
    result = evaluate_decision(_decision("buy", 1), bars, limit_pct=0.10)
    assert result["entry_delay_bars"] == 1
    assert result["entry_date"] == "2026-01-03"


def test_target_already_crossed_at_entry_is_invalidated():
    result = evaluate_decision(
        _decision("buy", 1, stop_loss=9, target_price=10.5),
        _bars([10, 11, 11]),
    )
    assert result["stop_target_invalid"] is True
    assert result["hit_take_profit"] is False
    assert result["simulated_return_pct"] == result["stock_return_pct"]
