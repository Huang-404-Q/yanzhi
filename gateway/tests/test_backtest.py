from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from yanzhi_gateway.backtest import run_backtest


def _rows(closes):
    start = date(2026, 1, 1)
    return [
        {"date": (start + timedelta(days=i)).isoformat(), "close": c}
        for i, c in enumerate(closes)
    ]


def _ohlc_rows(closes, opens=None, highs=None, lows=None):
    rows = _rows(closes)
    for i, row in enumerate(rows):
        row["open"] = opens[i] if opens else closes[i]
        row["high"] = highs[i] if highs else max(row["open"], closes[i])
        row["low"] = lows[i] if lows else min(row["open"], closes[i])
    return rows


def test_next_open_execution_uses_the_open_price():
    rows = _ohlc_rows([10, 11, 12], opens=[9.5, 10.5, 11.5])
    result = run_backtest(rows, strategy="buy_hold", fee_bps=0, execution="next_open")
    assert result["metrics"]["total_return_pct"] == pytest.approx(26.3158, abs=1e-4)
    assert result["trades_detail"][0]["entry"] == 9.5


def test_slippage_worsens_the_entry_price():
    result = run_backtest(
        _rows([10, 11, 12]), strategy="buy_hold", fee_bps=0, slippage_bps=100
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(18.8119, abs=1e-4)


def test_partial_position_earns_only_its_weight():
    result = run_backtest(
        _rows([10, 11, 11]), strategy="buy_hold", fee_bps=0, position_pct=50
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(5.0)
    assert result["trades_detail"][0]["weight_pct"] == 50.0


def test_partial_position_rebalances_daily():
    # 50% weight: +5% then +4.5455%, compounding to 9.7727%.
    result = run_backtest(
        _rows([10, 11, 12]), strategy="buy_hold", fee_bps=0, position_pct=50
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(9.7727, abs=1e-4)


def test_partial_fee_is_charged_on_traded_notional():
    result = run_backtest(
        _rows([10, 10, 10]), strategy="buy_hold", fee_bps=100, position_pct=50
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-0.5)


def test_ma_cross_next_open_uses_next_open():
    rows = _ohlc_rows([10, 9, 10, 11, 12], opens=[10, 9, 10, 10.5, 11.5])
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0, execution="next_open"
    )
    assert result["trades_detail"][0]["entry"] == 10.5
    assert result["metrics"]["total_return_pct"] == pytest.approx(14.2857, abs=1e-4)


def test_limit_check_can_be_disabled():
    rows = _ohlc_rows([10, 9, 10, 11, 12], highs=[10, 9, 10, 11, 12], lows=[10, 9, 10, 11, 12])
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0, limit_pct=None
    )
    assert result["blocked_trades_count"] == 0


def test_locked_limit_up_defers_the_buy():
    rows = _ohlc_rows([10, 9, 10, 11, 12], highs=[10, 9, 10, 11, 12], lows=[10, 9, 10, 11, 12])
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0, limit_pct=0.10
    )
    assert result["blocked_trades_count"] == 1
    assert result["blocked_trades"][0]["date"] == "2026-01-04"
    assert result["trades_detail"][0]["entry"] == 12


def test_locked_limit_down_defers_the_sell():
    rows = _ohlc_rows([10, 9, 10, 12, 9, 8, 8])
    rows[3]["high"], rows[3]["low"] = 12.5, 11.5
    rows[5]["high"] = rows[5]["low"] = 8.0
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0, limit_pct=0.10
    )
    assert result["blocked_trades_count"] == 1
    assert result["blocked_trades"][0]["side"] == "sell"
    assert result["trades_detail"][0]["exit"] == 8.0


def test_board_price_limits():
    from yanzhi_gateway.server import board_price_limit
    from yanzhi_gateway.utils import resolve_symbol

    assert board_price_limit(resolve_symbol("600519.SH")) == 0.10
    assert board_price_limit(resolve_symbol("300750.SZ")) == 0.20
    assert board_price_limit(resolve_symbol("688981.SH")) == 0.20
    assert board_price_limit(resolve_symbol("920001.BJ")) == 0.30


def test_next_vwap_execution_uses_daily_vwap():
    rows = _ohlc_rows([10, 11, 12])
    vwaps = [9.8, 10.8, 11.8]
    for row, vwap in zip(rows, vwaps):
        row["volume"] = 1_000_000.0
        row["amount"] = vwap * 1_000_000.0
    result = run_backtest(rows, strategy="buy_hold", fee_bps=0, execution="next_vwap")
    assert result["trades_detail"][0]["entry"] == 9.8
    assert result["metrics"]["total_return_pct"] == pytest.approx(22.4490, abs=1e-4)


def test_impact_cost_is_charged_like_slippage():
    result = run_backtest(
        _rows([10, 11, 12]), strategy="buy_hold", fee_bps=0, impact_bps=100
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(18.8119, abs=1e-4)


def test_participation_cap_partially_fills_then_carries():
    rows = _ohlc_rows([10, 11, 12])
    for row in rows:
        row["volume"] = 1000.0
        row["amount"] = row["close"] * 1000.0  # 10k CNY/day, far below a 1m order
    result = run_backtest(
        rows,
        strategy="buy_hold",
        fee_bps=0,
        max_participation_pct=10,
        initial_capital=1_000_000,
    )
    assert result["metrics"]["trades"] == 1
    assert result["partial_fills_count"] >= 1
    assert result["blocked_trades_count"] == 0


def test_position_drift_is_not_daily_rebalanced():
    daily = run_backtest(
        _rows([10, 12, 12]), strategy="buy_hold", fee_bps=0, position_pct=50
    )
    drift = run_backtest(
        _rows([10, 12, 12]),
        strategy="buy_hold",
        fee_bps=0,
        position_pct=50,
        rebalance="none",
    )
    assert daily["metrics"]["total_return_pct"] == pytest.approx(10.0)
    assert drift["metrics"]["total_return_pct"] == pytest.approx(10.0)
    # A second +20% day separates drift (invested sleeve grows) from rebalancing.
    daily2 = run_backtest(
        _rows([10, 12, 14.4]), strategy="buy_hold", fee_bps=0, position_pct=50
    )
    drift2 = run_backtest(
        _rows([10, 12, 14.4]),
        strategy="buy_hold",
        fee_bps=0,
        position_pct=50,
        rebalance="none",
    )
    assert daily2["metrics"]["total_return_pct"] == pytest.approx(21.0)
    assert drift2["metrics"]["total_return_pct"] == pytest.approx(22.0)


def test_invalid_rebalance_mode_is_rejected():
    with pytest.raises(ValueError):
        run_backtest(_rows([10, 11, 12]), rebalance="sometimes")


def test_strict_limit_policy_blocks_an_opened_limit_day():
    rows = _ohlc_rows([10, 9, 10, 11, 12])
    rows[3]["high"], rows[3]["low"] = 11.5, 10.8
    all_day = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0,
        limit_pct=0.10, limit_policy="all_day",
    )
    strict = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, fee_bps=0,
        limit_pct=0.10, limit_policy="strict",
    )
    assert all_day["blocked_trades_count"] == 0
    assert strict["blocked_trades_count"] == 1


def test_invalid_position_and_execution_are_rejected():
    with pytest.raises(ValueError):
        run_backtest(_rows([10, 11, 12]), strategy="buy_hold", position_pct=0)
    with pytest.raises(ValueError):
        run_backtest(_rows([10, 11, 12]), strategy="buy_hold", execution="same_day")
    with pytest.raises(ValueError, match="开盘价"):
        run_backtest(_rows([10, 11, 12]), strategy="buy_hold", execution="next_open")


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


def test_fee_exactly_offsetting_a_tick_move_has_zero_total():
    # The entry fee is paid on the notional that can actually be bought, so a
    # 5 bps fee and a +5 bps move cancel in total return. They still fall on
    # different days, so the Sharpe sample is not artificially empty.
    result = run_backtest(
        _rows([19.99, 20, 20, 20, 20]), strategy="buy_hold", fee_bps=5
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0, abs=1e-9)
    assert result["metrics"]["sharpe"] is not None


def test_economically_identical_returns_have_no_sharpe():
    for series in (
        [241578.17, 149303.52, 92274.65, 57028.87, 35245.78],
        [57028.87, 35245.78, 21783.09, 13462.69, 8320.40],
        [40000.00, 40020.00, 40040.01],
    ):
        result = run_backtest(_rows(series), strategy="buy_hold", fee_bps=0)
        assert result["metrics"]["sharpe"] is None


def test_thirty_identical_doubling_days_have_no_sharpe():
    result = run_backtest(
        _rows([0.01 * (2**i) for i in range(30)]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] is None


def test_flat_geometric_series_has_no_sharpe():
    # Four identical +10% moves: float noise must not become a huge Sharpe.
    result = run_backtest(
        _rows([100, 110, 121, 133.1, 146.41]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] is None


def test_entry_fee_counts_as_drawdown():
    # 2% is paid on 98.0392% of equity (the largest cash-solvent notional),
    # so the fee is 1.9608% of capital, not 2% of a notional that cannot be paid for.
    result = run_backtest(_rows([100, 100, 100, 100, 100]), strategy="buy_hold", fee_bps=200)
    assert result["metrics"]["max_drawdown_pct"] == pytest.approx(-1.9608, abs=1e-4)


def test_entry_fee_drawdown_survives_a_rally():
    # 0.980392 after the entry fee, then +10%: peak 1.078431 must not erase the dip.
    result = run_backtest(_rows([100, 110, 110, 110, 110]), strategy="buy_hold", fee_bps=200)
    assert result["metrics"]["total_return_pct"] == pytest.approx(7.8431, abs=1e-4)
    assert result["metrics"]["max_drawdown_pct"] == pytest.approx(-1.9608, abs=1e-4)


def test_close_to_close_returns_exclude_the_entry_day_intraday_move():
    # Total return keeps the 2% entry fee and the +1% move, but the daily
    # Sharpe interval starts at bar 0's close: [0.98%, 0, 0, 0].
    result = run_backtest(_rows([100, 101, 101, 101, 101]), strategy="buy_hold", fee_bps=200)
    assert result["metrics"]["total_return_pct"] == pytest.approx(-0.9804, abs=1e-4)
    assert result["metrics"]["sharpe"] == pytest.approx(9.1652, abs=1e-3)


def test_sell_day_move_belongs_to_the_old_position():
    # Below, then cross above (buy 12), then cross below (sell 8): -33.3333%.
    result = run_backtest(
        _rows([10, 9, 10, 12, 9, 8]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-33.3333, abs=1e-4)


def test_equal_lines_hold_the_position_until_strict_death_cross():
    result = run_backtest(
        _rows([10.0, 9.50, 10.0, 10.0, 9.20, 10.0]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 1


def test_window_starting_above_does_not_backfill_an_entry():
    # First computable fast MA is already above; strict crossover stays flat.
    result = run_backtest(
        _rows([10, 11, 12, 13, 14]), strategy="ma_cross", fast=2, slow=3, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0


def test_ma_rolling_window_survives_a_huge_outlier():
    result = run_backtest(
        _rows([1e18, 10, 12, 11, 11, 10]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    # No false signal from a corrupted 2-day average after the outlier.
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0, abs=1e-9)


def test_ma_signal_after_outlier_matches_clean_averages():
    result = run_backtest(
        _rows([1e18, 20, 10, 11, 12, 13]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    # Cross above at 11, buy 12, mark 13: +8.3333%, held 1 of 5 intervals.
    assert result["metrics"]["total_return_pct"] == pytest.approx(8.3333, abs=1e-4)
    assert result["metrics"]["exposure_pct"] == pytest.approx(20.0)


def test_tiny_cross_at_ten_passes_float_tolerance():
    result = run_backtest(
        _rows([10.0, 9.99999999999, 10.00000000001, 11.0, 12.0]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(9.0909, abs=1e-4)
    assert result["metrics"]["exposure_pct"] == pytest.approx(25.0)


def test_ultra_tiny_prices_still_cross():
    result = run_backtest(
        _rows([2e-16, 1e-16, 3e-16, 4e-16, 8e-16]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(100.0)
    assert result["metrics"]["trades"] == 1


def test_decimal_equal_averages_do_not_trigger():
    result = run_backtest(
        _rows([10.08, 10.06, 10.04, 10.05, 10.00, 10.50]),
        strategy="ma_cross",
        fast=1,
        slow=3,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0


def test_equal_then_above_without_prior_below_does_not_enter():
    result = run_backtest(
        _rows([10.00, 10.20, 10.20, 10.40, 10.50, 11.13]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=5,
    )
    assert result["metrics"]["trades"] == 0
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)


def test_decimal_equal_ma_with_fee_does_not_trade():
    result = run_backtest(
        _rows([10.20, 10.03, 10.07, 10.05, 10.00, 10.50]),
        strategy="ma_cross",
        fast=1,
        slow=3,
        fee_bps=5,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0


def test_two_ulp_cross_is_real():
    eps = 2.0 ** -50
    result = run_backtest(
        _rows([1.0, 0.99, 1.0 + eps, 0.95, 0.90]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-5.2632, abs=1e-4)
    assert result["metrics"]["trades"] == 1


def test_tiny_log_ratio_keeps_precision():
    x = float(2**1000)
    y = float(2**1000 + 2**952)
    result = run_backtest(_rows([x, y, y, y, y]), strategy="buy_hold", fee_bps=0)
    assert result["metrics"]["sharpe"] == pytest.approx(9.1652, abs=1e-3)


def test_constant_huge_prices_do_not_overflow_ma():
    result = run_backtest(
        _rows([1e308, 1e308, 1e308, 1e308, 1e308]),
        strategy="ma_cross",
        fast=1,
        slow=2,
        fee_bps=0,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0


def test_two_huge_but_different_returns_keep_a_finite_sharpe():
    result = run_backtest(
        _rows([5e-309, 0.85, 1.496e308]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] is not None
    assert math.isfinite(result["metrics"]["sharpe"])


def test_huge_daily_return_does_not_flip_sharpe_sign():
    result = run_backtest(
        _rows([1.0, 1.0, 1e308, 1.0, 1.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] == pytest.approx(9.1652, abs=1e-3)


def test_large_finite_returns_are_kept():
    result = run_backtest(
        _rows([1.0, 1.0, 1e305, 1.0, 1e305]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["sharpe"] == pytest.approx(15.8745, abs=1e-3)
    assert result["metrics"]["total_return_pct"] is not None
    assert result["metrics"]["total_return_pct"] > 0
    assert result["benchmark_buy_hold_pct"] is not None


def test_large_but_finite_cagr_is_not_null():
    result = run_backtest(
        _rows([1.0, 1.0, 1.0, 1.0, 70000.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["cagr_pct"] is not None


def test_only_the_overflowed_metric_is_listed():
    result = run_backtest(
        _rows([1.0, 20.0, 400.0, 8000.0, 75000.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["cagr_pct"] is None
    assert result["metrics"]["total_return_pct"] is not None
    assert result["overflow_metrics"] == ["cagr_pct"]


def test_suspension_placeholder_is_not_a_missing_session():
    from yanzhi_gateway.adapters.history_adapter import _is_traded

    assert not _is_traded({"volume": 0, "amount": 0, "close": 10.0})
    assert _is_traded({"volume": 0, "amount": 1000, "close": 10.0})
    assert _is_traded({"volume": None, "amount": None, "close": 10.0})
    # Missing volume + zero amount + missing close is a gap, not a suspension.
    assert _is_traded({"volume": None, "amount": 0, "close": None})
    # Explicit zero volume with a valid close is a suspension placeholder even
    # when the amount field is missing.
    assert not _is_traded({"volume": 0, "amount": None, "close": 10.0})


def test_overflowed_total_return_is_flagged():
    result = run_backtest(
        _rows([200.0, 10.0] * 250), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] is None
    assert "total_return_pct" in result["overflow_metrics"]


def test_ambiguous_bare_code_is_rejected():
    from yanzhi_gateway import server as srv

    for symbol in ("000001", "000 001", "000016"):
        result = srv.run_backtest(symbol, strategy="buy_hold", days=5)
        assert "error" in result
        assert "完整标识" in result["error"]
    result = srv.run_backtest("sh000001", strategy="buy_hold", days=5)
    assert "error" in result


def test_ratio_overflow_round_trip_returns_to_par():
    result = run_backtest(
        _rows([0.01, 0.01, 1e307, 0.01, 0.01]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0, abs=1e-9)
    assert result["metrics"]["max_drawdown_pct"] == pytest.approx(-100.0)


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
        _rows([10, 9, 10, 20, 30, 10, 5]), strategy="ma_cross", fast=2, slow=3, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-83.3333, abs=1e-4)


def test_fee_is_charged_on_traded_notional():
    # Fees are cash outflows on the notional actually traded (entry and exit),
    # not a flat 1% of starting equity.
    result = run_backtest(
        _rows([10, 9, 10, 20, 20, 10, 15]), strategy="ma_cross", fast=2, slow=3, fee_bps=100
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-26.4851, abs=1e-4)
    closed = [trade for trade in result["trades_detail"] if not trade.get("open")]
    assert closed[-1]["ret_pct"] == pytest.approx(-25.0)
    assert closed[-1]["net_ret_pct"] == pytest.approx(-26.4925, abs=1e-4)


def test_missing_close_is_rejected_not_compressed():
    rows = _rows([10, 10, 10, 20, 30])
    rows[3]["close"] = None
    with pytest.raises(ValueError, match="缺失"):
        run_backtest(rows, strategy="ma_cross", fast=2, slow=3, fee_bps=0)


def test_tiny_but_real_ma_cross_is_not_suppressed():
    # Day 0 is high enough to arm the crossover; the actual cross is only
    # ~1.2e-6 above the slow line and must not be swallowed by the tolerance.
    closes = [1500.0] * 93 + [1575.0]
    closes[0] = 1501.0
    closes[2] = 1500.01
    result = run_backtest(_rows(closes), strategy="ma_cross", fast=90, slow=91, fee_bps=0)
    assert result["metrics"]["total_return_pct"] == pytest.approx(5.0)
    assert result["metrics"]["trades"] == 1


def test_float_equal_averages_do_not_trigger_a_trade():
    # Economically flat: 1-day MA equals the 2-day MA; float noise must not buy.
    result = run_backtest(
        _rows([10.02, 10.01, 10.01, 10.00, 9.00]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)
    assert result["metrics"]["trades"] == 0
    assert result["metrics"]["exposure_pct"] == pytest.approx(0.0)


def test_cagr_overflow_is_reported_as_null():
    result = run_backtest(
        _rows([0.01, 0.01, 0.01, 0.01, 1000.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["cagr_pct"] is None
    assert result["metrics"]["total_return_pct"] > 0


def test_finite_cagr_whose_percent_overflows_is_null():
    # 75000^63 is finite but *100 overflows to inf; the tool must emit null.
    result = run_backtest(
        _rows([0.01, 0.01, 0.01, 0.01, 750.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["cagr_pct"] is None


def test_non_finite_fee_is_rejected():
    with pytest.raises(ValueError, match="finite"):
        run_backtest(_rows([10, 11, 12]), strategy="buy_hold", fee_bps=float("nan"))


def test_registered_mcp_tool_marks_errors_as_errors():
    from yanzhi_gateway import server as srv

    tool = srv.mcp._tool_manager.get_tool("run_backtest")
    result = tool.fn(symbol="600519.SH", strategy="buy_hold", days=4)
    assert result.is_error is True
    assert "days" in result.content[0].text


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


def test_gateway_rejects_days_over_the_cap(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_history_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_backtest("600519", strategy="buy_hold", days=501)
    assert "error" in result
    assert "上限" in result["error"]


def test_short_history_is_reported_not_hidden(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.fixture import FixtureAdapter
    from yanzhi_gateway.cache import SqliteCache

    monkeypatch.setattr(srv, "_history_adapter", FixtureAdapter())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_backtest("600519", strategy="buy_hold", days=20)
    assert result["data"]["window"]["observations"] == 12
    assert result["data"]["requested_days"] == 20
    assert result["data"]["history_shortfall_days"] == 8
    assert "只返回 12/20" in result["provenance"]["degraded_reason"]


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


def test_zero_vs_positive_close_is_a_conflict_not_a_match():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": f"2026-01-0{i}", "close": 1e-12, "volume": 1e-12, "amount": 1e-12}
        for i in range(1, 5)
    ]
    em.append({"date": "2026-01-05", "close": 2e-12, "volume": 2e-12, "amount": 2e-12})
    sina = [
        {"date": f"2026-01-0{i}", "close": 0.0, "volume": 0.0, "amount": 0.0}
        for i in range(1, 6)
    ]
    cross = _compare_history(em, sina)
    assert cross["status"] == "conflict"


def _fake_history_adapter(monkeypatch, em_raw, em_adj, sina):
    from yanzhi_gateway.adapters import history_adapter as mod

    class FakeCal:
        status = "cached"

        def missing(self, start, end, present):
            return []

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            return list(em_adj if adjust != "none" else em_raw)

        def _sina(self, sec, days):
            return list(sina)

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    return Adapter()


def _bar(date, close, volume=1000.0):
    return {
        "date": date,
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": volume,
        "amount": close * volume,
    }


def test_adjusted_history_uses_adjusted_prices_with_raw_identity(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0 + i) for i in range(1, 6)]
    adj = [_bar(f"2026-01-0{i}", 5.0 + i) for i in range(1, 6)]
    adapter = _fake_history_adapter(monkeypatch, raw, adj, raw)
    result = adapter.get_history("600519", 5, adjust="qfq")
    closes = [row["close"] for row in result.data["days"]]
    assert closes[0] == pytest.approx(11.0)
    assert closes[-1] == pytest.approx(11.0 * 10.0 / 6.0)
    assert result.data["price_basis"] == "qfq"
    assert result.fields["price_basis"] == "qfq"
    assert result.identity_verified is True


def test_adjust_falls_back_to_raw_with_a_warning(monkeypatch):
    from yanzhi_gateway.adapters import history_adapter as mod

    bars = [_bar(f"2026-01-0{i}", 10.0 + i) for i in range(1, 6)]

    class FakeCal:
        status = "cached"

        def missing(self, start, end, present):
            return []

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            return [] if adjust != "none" else list(bars)

        def _sina(self, sec, days):
            return list(bars)

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    result = Adapter().get_history("600519", 5, adjust="qfq")
    assert result.data["price_basis"] == "raw_fallback"
    assert result.data["adjust_applied"] == "none"
    assert "未复权" in result.degraded_reason


def test_calendar_bundled_fallback_works_offline(monkeypatch, tmp_path):
    import sys

    from yanzhi_gateway.calendar import TradingCalendar

    monkeypatch.setitem(sys.modules, "akshare", None)
    calendar = TradingCalendar(path=tmp_path / "missing.json")
    dates = calendar.dates()
    assert calendar.status == "bundled"
    assert dates is not None and len(dates) > 8000
    assert "2026-01-05" in dates


def test_calendar_unavailable_degrades_without_rejecting(monkeypatch):
    from yanzhi_gateway.adapters import history_adapter as mod

    bars = [_bar(f"2026-01-0{i}", 10.0) for i in range(1, 6)]

    class FakeCal:
        status = "unavailable"

        def missing(self, start, end, present):
            return []

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            return list(bars)

        def _sina(self, sec, days):
            return list(bars)

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    result = Adapter().get_history("600519", 5, adjust="none")
    assert result.data["calendar_status"] == "unavailable"
    assert result.data["calendar_unverified_gaps"] == []
    assert result.degraded is True


def test_calendar_flags_a_day_both_sources_miss(monkeypatch):
    from yanzhi_gateway.adapters import history_adapter as mod

    bars = [_bar(d, 10.0) for d in ("2026-01-05", "2026-01-06", "2026-01-08", "2026-01-09")]

    class FakeCal:
        status = "cached"

        def missing(self, start, end, present):
            return ["2026-01-07"]

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            return list(bars)

        def _sina(self, sec, days):
            return list(bars)

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    result = Adapter().get_history("600519", 5, adjust="none")
    assert result.data["calendar_unverified_gaps"] == ["2026-01-07"]
    assert result.degraded is True


def test_calendar_gap_with_suspension_placeholder_is_not_a_data_gap(monkeypatch):
    from yanzhi_gateway.adapters import history_adapter as mod

    bars = [_bar(d, 10.0) for d in ("2026-01-05", "2026-01-06", "2026-01-08", "2026-01-09")]
    suspended = _bar("2026-01-07", 10.0, volume=0.0)
    suspended["amount"] = 0.0
    suspended["suspended"] = True

    class FakeCal:
        status = "cached"

        def missing(self, start, end, present):
            return ["2026-01-07"]

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            return list(bars)

        def _sina(self, sec, days):
            return list(bars) + [dict(suspended)]

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    result = Adapter().get_history("600519", 5, adjust="none")
    assert result.data["suspended_days"] == ["2026-01-07"]
    assert result.data["calendar_unverified_gaps"] == []


def test_primary_missing_trading_day_is_detected():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": "2026-01-05", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-07", "close": 12.0, "volume": 120.0, "amount": 1200.0},
    ]
    sina = [
        {"date": "2026-01-05", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-06", "close": 11.0, "volume": 110.0, "amount": 1100.0},
        {"date": "2026-01-07", "close": 12.0, "volume": 120.0, "amount": 1200.0},
    ]
    cross = _compare_history(em, sina)
    assert cross["status"] == "partial"
    assert cross["primary_missing"] == ["2026-01-06"]
    assert "缺少" in cross["reason"]


def test_union_window_detects_a_missing_early_day_when_ranges_differ():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (18, 19, 20, 23)
    ]
    sina = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (16, 17, 18, 19, 20)
    ]
    cross = _compare_history(em, sina, window=5)
    # Union's last 5 days are 17..23; 16 falls outside, 17 is a real gap.
    assert cross["primary_missing"] == ["2026-11-17"]
    assert cross["status"] == "partial"


def test_requested_window_not_row_count_sets_the_gap_window():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (18, 19, 20, 23)
    ]
    sina = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (17, 18, 19, 20)
    ]
    cross = _compare_history(em, sina, window=5)
    assert cross["primary_missing"] == ["2026-11-17"]

    # Both sources have four rows but the union still covers five sessions.
    sina_stale = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (16, 17, 18, 19)
    ]
    em_short = [
        {"date": f"2026-11-{d}", "close": 11.0, "volume": 110.0, "amount": 1100.0}
        for d in (17, 18, 19, 20)
    ]
    cross = _compare_history(em_short, sina_stale, window=5)
    assert cross["primary_missing"] == ["2026-11-16"]


def test_stale_secondary_early_extra_is_not_a_primary_gap():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (16, 17, 18, 19, 20)
    ]
    sina = [
        {"date": f"2026-11-{d}", "close": 10.0, "volume": 100.0, "amount": 1000.0}
        for d in (13, 16, 17, 18, 19)
    ]
    cross = _compare_history(em, sina)
    assert cross["primary_missing"] == []
    assert cross["status"] in {"ok", "partial"}


def test_missing_first_day_counts_as_primary_missing():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": "2026-01-17", "close": 9.0, "volume": 90.0, "amount": 900.0},
        {"date": "2026-01-20", "close": 9.0, "volume": 90.0, "amount": 900.0},
    ]
    sina = [
        {"date": "2026-01-16", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-17", "close": 9.0, "volume": 90.0, "amount": 900.0},
        {"date": "2026-01-20", "close": 9.0, "volume": 90.0, "amount": 900.0},
    ]
    cross = _compare_history(em, sina)
    assert cross["primary_missing"] == ["2026-01-16"]
    assert cross["status"] == "partial"


def test_variance_overflow_does_not_abort_the_backtest():
    result = run_backtest(
        _rows([10.0, 10.0, 1e156, 10.0, 10.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0, abs=1e-9)
    assert result["metrics"]["sharpe"] is None or math.isfinite(result["metrics"]["sharpe"])


def test_benchmark_percent_overflow_is_null():
    result = run_backtest(
        _rows([1.0, 1.0, 1.0, 1.0, 1e307]), strategy="ma_cross", fast=1, slow=2, fee_bps=0
    )
    assert result["benchmark_buy_hold_pct"] is None
    assert result["metrics"]["total_return_pct"] is None or math.isfinite(
        result["metrics"]["total_return_pct"]
    )


def test_extreme_round_trip_does_not_zero_the_equity():
    result = run_backtest(
        _rows([10.0, 10.0, 1e18, 10.0, 10.0]), strategy="buy_hold", fee_bps=0
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0, abs=1e-9)
    assert result["benchmark_buy_hold_pct"] == pytest.approx(0.0, abs=1e-9)


def test_newer_secondary_close_counts_as_primary_missing():
    from yanzhi_gateway.adapters.history_adapter import _compare_history

    em = [
        {"date": "2026-01-05", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-06", "close": 10.0, "volume": 100.0, "amount": 1000.0},
    ]
    sina = [
        {"date": "2026-01-05", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-06", "close": 10.0, "volume": 100.0, "amount": 1000.0},
        {"date": "2026-01-07", "close": 11.0, "volume": 110.0, "amount": 1100.0},
    ]
    cross = _compare_history(em, sina)
    assert cross["primary_missing"] == ["2026-01-07"]
    assert cross["status"] == "partial"


def test_gateway_refuses_history_with_a_missing_trading_day(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": [
                        {"date": f"2026-01-0{i}", "close": 10.0 + i} for i in range(1, 6)
                    ],
                    "primary_missing_days": ["2026-01-03"],
                },
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    result = srv.run_backtest("600519", strategy="buy_hold", days=5)
    assert "error" in result
    assert "缺少" in result["error"]


def test_stale_cache_with_another_symbol_is_not_preferred(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    wrong = {
        "data": {"symbol": "000001", "days": [{"date": "2026-01-05", "close": 20.0}]},
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return wrong

        def get_stale(self, key):
            return wrong, 3600.0

        def put(self, *args, **kwargs):
            return None

    monkeypatch.setattr(srv, "_cache", FakeCache())

    def loader():
        return AdapterResult(
            data={"symbol": "600519", "days": [{"date": "2026-01-05", "close": 10.0}]},
            source="sina",
            endpoint="sina",
            as_of="2026-01-05",
            identity_verified=False,
        )

    result = srv._serve("get_history", "history", "600519.SH", loader, {})
    assert result["provenance"]["source"] == "sina"
    assert result["provenance"]["cache_state"] == "miss"
    assert result["data"]["symbol"] == "600519"


def test_live_conflict_is_kept_when_stale_data_is_used(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    trusted = {
        "data": {"symbol": "600519", "days": [{"date": "2026-01-05", "close": 10.0}]},
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return None

        def get_stale(self, key):
            return trusted, 3600.0

        def put(self, *args, **kwargs):
            return None

    monkeypatch.setattr(srv, "_cache", FakeCache())
    monkeypatch.setattr(srv, "_history_cache_crossed_close", lambda payload: False)

    def loader():
        return AdapterResult(
            data={"symbol": "600519", "days": [{"date": "2026-01-05", "close": 20.0}]},
            source="eastmoney",
            endpoint="fake",
            as_of="2026-01-05",
            cross_check={"status": "conflict", "conflicts": [{"field": "close@2026-01-05"}]},
            identity_verified=False,
        )

    result = srv._serve("get_history", "history", "600519.SH", loader, {})
    prov = result["provenance"]
    assert prov["cache_state"] == "stale"
    assert prov["cross_check"]["status"] == "ok"
    assert prov["live_cross_check"]["status"] == "conflict"
    assert prov["live_source"] == "eastmoney"


def test_one_sided_today_is_dropped_during_settlement():
    from datetime import datetime

    from yanzhi_gateway.adapters.history_adapter import _align_unsettled_today
    from yanzhi_gateway.provenance import CST

    em = [{"date": f"2026-11-{d}", "close": 10.0} for d in (16, 17, 18, 19, 20)]
    sina = em + [{"date": "2026-11-23", "close": 10.5}]
    settled = datetime(2026, 11, 23, 15, 31, tzinfo=CST)
    em2, sina2, dropped = _align_unsettled_today(em, sina, settled)
    assert dropped == "2026-11-23"
    assert all(row["date"] != "2026-11-23" for row in em2 + sina2)
    both = em + [{"date": "2026-11-23", "close": 10.5}]
    _, sina3, dropped3 = _align_unsettled_today(both, sina, settled)
    assert dropped3 == ""
    assert any(row["date"] == "2026-11-23" for row in sina3)
    # Outside the settlement window nothing is dropped here.
    _, sina4, _ = _align_unsettled_today(
        em, sina, datetime(2026, 11, 23, 14, 0, tzinfo=CST)
    )
    assert any(row["date"] == "2026-11-23" for row in sina4)


def test_future_and_intraday_rows_are_dropped():
    from datetime import datetime

    from yanzhi_gateway.adapters.history_adapter import _drop_partial_today
    from yanzhi_gateway.provenance import CST

    rows = [
        {"date": f"2026-11-{d}", "close": 10.0} for d in (16, 17, 18, 19, 20)
    ]
    rows += [
        {"date": "2026-11-23", "close": 11.0},
        {"date": "2026-11-24", "close": 12.0},
    ]
    intraday = datetime(2026, 11, 23, 14, 0, tzinfo=CST)
    near_close = datetime(2026, 11, 23, 15, 10, tzinfo=CST)
    after_close = datetime(2026, 11, 23, 15, 35, tzinfo=CST)
    assert [r["date"] for r in _drop_partial_today(rows, intraday)][-1] == "2026-11-20"
    # 15:10 is inside the settlement buffer: today's row is still not trusted.
    assert [r["date"] for r in _drop_partial_today(rows, near_close)][-1] == "2026-11-20"
    kept = [r["date"] for r in _drop_partial_today(rows, after_close)]
    assert kept == [
        "2026-11-16",
        "2026-11-17",
        "2026-11-18",
        "2026-11-19",
        "2026-11-20",
        "2026-11-23",
    ]


def test_intraday_bar_is_not_treated_as_a_close():
    from datetime import datetime

    from yanzhi_gateway.adapters.history_adapter import _drop_partial_today
    from yanzhi_gateway.provenance import CST

    rows = [{"date": "2026-11-19", "close": 10.0}, {"date": "2026-11-23", "close": 8.0}]
    intraday = datetime(2026, 11, 23, 10, 30, tzinfo=CST)
    after_close = datetime(2026, 11, 23, 15, 35, tzinfo=CST)
    assert _drop_partial_today(rows, intraday)[-1]["date"] == "2026-11-19"
    assert _drop_partial_today(rows, after_close)[-1]["date"] == "2026-11-23"
    # Drop before taking the last N: six rows with today's partial bar must
    # still yield five completed sessions.
    six = [{"date": f"2026-11-{d:02d}", "close": 10.0} for d in (16, 17, 18, 19, 20)]
    six.append({"date": "2026-11-23", "close": 8.0})
    # Simulate an intraday fetch on 11-23 with five completed sessions before
    # it; dropping before the last-5 slice must keep all five.
    kept = _drop_partial_today(six, intraday)[-5:]
    assert len(kept) == 5
    assert kept[-1]["date"] == "2026-11-20"


def test_history_cache_written_before_close_is_not_reused_after_it():
    from datetime import datetime

    from yanzhi_gateway import server as srv
    from yanzhi_gateway.provenance import CST

    payload = {"fetched_at": "2026-11-23T14:50:00+08:00"}
    assert not srv._history_cache_crossed_close(
        payload, datetime(2026, 11, 23, 15, 10, tzinfo=CST)
    )
    assert not srv._history_cache_crossed_close(
        payload, datetime(2026, 11, 23, 14, 55, tzinfo=CST)
    )
    assert not srv._history_cache_crossed_close(
        payload, datetime(2026, 11, 28, 15, 10, tzinfo=CST)  # Saturday
    )
    # Settlement window: a 15:06 cache must not serve at 15:10 after sources update.
    early = {"fetched_at": "2026-11-23T15:06:00+08:00"}
    assert not srv._history_cache_crossed_close(
        early, datetime(2026, 11, 23, 15, 10, tzinfo=CST)
    )
    # After 15:30, caches written before 15:30 are refreshed once; later ones stay.
    assert srv._history_cache_crossed_close(
        early, datetime(2026, 11, 23, 15, 31, tzinfo=CST)
    )
    # 15:30–16:00 is still a settlement window: no cache is served.
    assert srv._history_cache_crossed_close(
        {"fetched_at": "2026-11-23T15:31:00+08:00"},
        datetime(2026, 11, 23, 15, 40, tzinfo=CST),
    )
    # After 16:00, refresh pre-16:00 caches once; later ones stay.
    assert srv._history_cache_crossed_close(
        {"fetched_at": "2026-11-23T15:31:00+08:00"},
        datetime(2026, 11, 23, 16, 5, tzinfo=CST),
    )
    assert not srv._history_cache_crossed_close(
        {"fetched_at": "2026-11-23T16:01:00+08:00"},
        datetime(2026, 11, 23, 16, 5, tzinfo=CST),
    )
    # A snapshot that dropped an unsettled today is never served after 16:00.
    assert srv._history_cache_crossed_close(
        {
            "fetched_at": "2026-11-23T16:00:01+08:00",
            "data": {"unsettled_today_dropped": "2026-11-23"},
        },
        datetime(2026, 11, 23, 16, 5, tzinfo=CST),
    )
    # The same snapshot is unusable the next morning, before 15:30.
    assert srv._history_cache_crossed_close(
        {
            "fetched_at": "2026-11-23T16:00:01+08:00",
            "data": {"unsettled_today_dropped": "2026-11-23"},
        },
        datetime(2026, 11, 24, 9, 0, tzinfo=CST),
    )


def test_evidence_flags_do_not_change_the_data_hash():
    from yanzhi_gateway.provenance import Provenance, make_envelope

    prov = Provenance(
        source="derived",
        endpoint="formula:daily_backtest",
        symbol="600519",
        as_of="2026-11-20",
        fetched_at="2026-11-23T15:30:00+08:00",
    )
    a = make_envelope(
        {"metrics": {}, "demo": True, "history_identity_verified": True},
        prov,
        hash_exclude=("demo", "history_identity_verified"),
    )
    b = make_envelope(
        {"metrics": {}, "demo": False, "history_identity_verified": False},
        prov,
        hash_exclude=("demo", "history_identity_verified"),
    )
    assert a["provenance"]["content_hash"] == b["provenance"]["content_hash"]


def test_derived_backtest_keeps_live_conflict_evidence(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult
    from yanzhi_gateway.cache import SqliteCache

    trusted = {
        "data": {
            "symbol": "600519",
            "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
        },
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return None

        def get_stale(self, key):
            return trusted, 3600.0

        def put(self, *args, **kwargs):
            return None

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data=trusted["data"],
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
                cross_check={"status": "conflict", "conflicts": [{"field": "close"}]},
                identity_verified=False,
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", FakeCache())
    monkeypatch.setattr(srv, "_history_cache_crossed_close", lambda payload: False)
    result = srv.run_backtest("600519", strategy="buy_hold", days=5)
    prov = result["provenance"]
    assert prov["cache_state"] == "stale"
    assert prov["live_cross_check"]["status"] == "conflict"


def test_stale_cache_with_a_gap_is_not_preferred(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    stale_payload = {
        "data": {
            "symbol": "600519",
            "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
            "missing_close_days": 1,
        },
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return None

        def get_stale(self, key):
            return stale_payload, 3600.0

        def put(self, *args, **kwargs):
            return None

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
                    "missing_close_days": 0,
                },
                source="sina",
                endpoint="fake",
                as_of="2026-01-05",
                identity_verified=False,
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", FakeCache())
    history = srv.get_history("600519", 5)
    assert history["provenance"]["source"] == "sina"
    assert history["provenance"]["cache_state"] == "miss"


def test_short_live_window_is_not_masked_by_a_longer_stale_cache(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    stale_payload = {
        "data": {
            "symbol": "600519",
            "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
            "missing_close_days": 0,
        },
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return None

        def get_stale(self, key):
            return stale_payload, 3600.0

        def put(self, *args, **kwargs):
            return None

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            return AdapterResult(
                data={
                    "symbol": "600519",
                    "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(2, 6)],
                    "missing_close_days": 0,
                },
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
                identity_verified=False,
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", FakeCache())
    history = srv.get_history("600519", 5)
    assert history["provenance"]["cache_state"] == "miss"
    assert len(history["data"]["days"]) == 4


def test_invalid_live_close_blocks_the_stale_preference(monkeypatch):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterResult

    trusted = {
        "data": {
            "symbol": "600519",
            "days": [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)],
            "missing_close_days": 0,
        },
        "source": "eastmoney",
        "endpoint": "fake",
        "as_of": "2026-01-05",
        "fields": {"identity_verified": True},
        "cross_check": {"status": "ok"},
    }

    class FakeCache:
        def get(self, key):
            return None

        def get_stale(self, key):
            return trusted, 3600.0

        def put(self, *args, **kwargs):
            return None

    class FakeHistory:
        name = "fake-history"

        def get_history(self, symbol, days=120, adjust="none"):
            days_rows = [{"date": f"2026-01-0{i}", "close": 10.0} for i in range(1, 6)]
            days_rows[2]["close"] = 0.0
            return AdapterResult(
                data={"symbol": "600519", "days": days_rows, "missing_close_days": 1},
                source="eastmoney",
                endpoint="fake",
                as_of="2026-01-05",
                identity_verified=False,
            )

    monkeypatch.setattr(srv, "_history_adapter", FakeHistory())
    monkeypatch.setattr(srv, "_cache", FakeCache())
    history = srv.get_history("600519", 5)
    assert history["provenance"]["cache_state"] == "miss"
    assert history["data"]["missing_close_days"] == 1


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


def test_adjusted_series_missing_a_traded_day_is_rejected(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0) for i in range(1, 6)]
    adj = [raw[0], raw[1], raw[3], raw[4]]
    adapter = _fake_history_adapter(monkeypatch, raw, adj, raw)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert result.data["adjusted_missing_days"] == ["2026-01-03"]
    assert result.identity_verified is False


def test_adjusted_series_with_only_a_suspended_row_falls_back(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0 + i) for i in range(1, 6)]
    placeholder = _bar("2026-01-01", 10.0, volume=0.0)
    placeholder["suspended"] = True
    adapter = _fake_history_adapter(monkeypatch, raw, [placeholder], raw)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert result.data["price_basis"] == "raw_fallback"
    assert result.data["adjust_applied"] == "none"
    assert [row["close"] for row in result.data["days"]] == [11.0, 12.0, 13.0, 14.0, 15.0]


def test_adjusted_volume_conflict_revokes_identity(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0) for i in range(1, 6)]
    adj = [_bar(f"2026-01-0{i}", 10.0, volume=2000.0) for i in range(1, 6)]
    adapter = _fake_history_adapter(monkeypatch, raw, adj, raw)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert result.data["adjust_conflicts"]
    assert result.identity_verified is False


def test_participation_cap_is_a_share_count_not_an_adjusted_weight():
    # Raw price 10, adjusted price 20, 1e5 shares traded. 10% participation
    # allows 1e4 shares: 20% of adjusted equity, but exactly 10% of volume.
    rows = []
    for i in range(5):
        rows.append(
            {
                "date": f"2026-01-0{i + 1}",
                "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0,
                "raw_open": 10.0, "raw_high": 10.0, "raw_low": 10.0,
                "raw_close": 10.0, "ref_close": 10.0,
                "volume": 100000.0, "amount": 2000000.0, "amount_raw": 1000000.0,
            }
        )
    result = run_backtest(
        rows, strategy="buy_hold", execution="next_close", fee_bps=0,
        max_participation_pct=10, initial_capital=1_000_000,
    )
    assert result["partial_fills"][0]["filled_pct"] == pytest.approx(10.0)
    assert result["partial_fills"][0]["filled_units"] == pytest.approx(10000.0)
    assert result["metrics"]["total_return_pct"] == pytest.approx(0.0)


def test_fee_cap_reconciles_with_the_traded_notional():
    # Last day: 900k shares, 10% participation, buy at 10.70 (10.0 + 7% slip),
    # 2% fee. 90k shares cost 963k and the fee is 19,260 -> -8.226%.
    rows = []
    opens = [10.2, 10.2, 10.0, 10.2, 10.0]
    closes = [10.2, 10.2, 10.0, 10.2, 10.0]
    highs = [10.2, 10.2, 10.0, 10.2, 10.8]
    lows = [10.2, 10.2, 10.0, 10.2, 9.9]
    vols = [1e6, 1e6, 1e6, 1e6, 9e5]
    for i in range(5):
        rows.append(
            {
                "date": f"2026-01-0{i + 1}", "open": opens[i], "high": highs[i],
                "low": lows[i], "close": closes[i], "volume": vols[i],
                "amount": vols[i] * (opens[i] + closes[i]) / 2,
            }
        )
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, execution="next_open",
        fee_bps=200, slippage_bps=200, impact_bps=500,
        max_participation_pct=10, initial_capital=1_000_000,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-8.226, abs=1e-3)


def test_duplicate_or_unsorted_dates_are_rejected():
    rows = _rows([10, 11, 12])
    rows[2]["date"] = rows[1]["date"]
    with pytest.raises(ValueError, match="重复日期"):
        run_backtest(rows, strategy="buy_hold")
    rows = _rows([10, 11, 12])
    rows[1], rows[2] = rows[2], rows[1]
    with pytest.raises(ValueError, match="严格递增"):
        run_backtest(rows, strategy="buy_hold")


def test_ex_rights_reference_blocks_a_raw_limit_up():
    from yanzhi_gateway.adapters.history_adapter import _reference_close

    assert _reference_close({"close": 9.9, "change_pct": 10.0}, 10.0) == pytest.approx(9.0)
    rows = []
    raw = [9.9, 10.2, 10.2, 10.2, 10.2]
    refs = [9.0, 9.9, 10.2, 10.2, 10.2]
    for i in range(5):
        rows.append(
            {
                "date": f"2026-01-0{i + 1}", "open": raw[i], "high": raw[i],
                "low": raw[i], "close": raw[i], "ref_close": refs[i],
                "volume": 1e6, "amount": raw[i] * 1e6,
            }
        )
    result = run_backtest(
        rows, strategy="buy_hold", execution="next_close",
        fee_bps=0, limit_pct=0.10, limit_policy="all_day",
    )
    assert any(item["date"] == "2026-01-01" for item in result["blocked_trades"])
    assert result["trades_detail"][0]["entry_date"] == "2026-01-02"


def test_buy_hold_rejects_missing_first_execution_price():
    rows = _rows([10, 11, 11, 11, 11])
    for row in rows:
        row["open"] = 11.0
    rows[0]["open"] = None
    with pytest.raises(ValueError, match="开盘价"):
        run_backtest(rows, strategy="buy_hold", execution="next_open", fee_bps=0)
    rows = _rows([10, 11, 11, 11, 11])
    with pytest.raises(ValueError, match="vwap"):
        run_backtest(rows, strategy="buy_hold", execution="next_vwap", fee_bps=0)


def test_strict_blocks_an_open_at_the_limit_even_if_close_is_below():
    rows = _ohlc_rows(
        [10.2, 10.3, 10.3, 10.3, 10.3],
        opens=[11.0, 10.3, 10.3, 10.3, 10.3],
        highs=[11.0, 10.3, 10.3, 10.3, 10.3],
        lows=[10.1, 10.3, 10.3, 10.3, 10.3],
    )
    rows[0]["ref_close"] = 10.0
    strict = run_backtest(
        rows, strategy="buy_hold", execution="next_close", fee_bps=0,
        limit_pct=0.10, limit_policy="strict",
    )
    loose = run_backtest(
        rows, strategy="buy_hold", execution="next_close", fee_bps=0,
        limit_pct=0.10, limit_policy="all_day",
    )
    assert strict["blocked_trades_count"] == 1
    assert strict["trades_detail"][0]["entry_date"] == "2026-01-02"
    assert loose["blocked_trades_count"] == 0


def test_participation_uses_share_volume_and_reports_units():
    rows = []
    for i in range(5):
        rows.append(
            {
                "date": f"2026-01-0{i + 1}",
                "open": 10.0 if i == 0 else 11.0,
                "high": 11.0,
                "low": 10.0 if i == 0 else 11.0,
                "close": 11.0,
                "volume": 100000.0,
                "amount": 1080000.0,
            }
        )
    result = run_backtest(
        rows, strategy="buy_hold", execution="next_open", fee_bps=0,
        max_participation_pct=10, initial_capital=1_000_000,
    )
    first = result["partial_fills"][0]
    assert first["filled_units"] == pytest.approx(10000.0)
    assert first["volume_pct"] == pytest.approx(10.0)
    assert result["metrics"]["total_return_pct"] == pytest.approx(1.0, abs=1e-4)


def test_historical_st_limit_is_inferred_on_a_sealed_five_percent_day():
    closes = [10.0, 9.5, 9.6, 10.08, 10.0]
    refs = [10.0, 10.0, 9.5, 9.6, 10.08]
    rows = []
    for i in range(5):
        rows.append(
            {
                "date": f"2026-06-{8 + i:02d}", "open": closes[i],
                "high": closes[i], "low": closes[i], "close": closes[i],
                "ref_close": refs[i], "volume": 1e6, "amount": closes[i] * 1e6,
            }
        )
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, execution="next_close",
        fee_bps=0, limit_pct=0.10, limit_policy="all_day",
    )
    assert any(item["date"] == "2026-06-11" for item in result["blocked_trades"])
    assert result["trades_detail"][0]["entry_date"] == "2026-06-12"


def test_adjusted_daily_return_conflict_revokes_identity(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0) for i in range(1, 6)]
    for row in raw:
        row["change_pct"] = 0.0
    adj = [_bar(f"2026-01-0{i}", 9.5) for i in range(1, 5)] + [_bar("2026-01-05", 10.0)]
    adapter = _fake_history_adapter(monkeypatch, raw, adj, raw)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert any(item["field"].startswith("return@") for item in result.data["adjust_conflicts"])
    assert result.identity_verified is False


def test_adjusted_missing_day_is_not_hidden_by_sina_suspension(monkeypatch):
    raw = [_bar(f"2026-01-0{i}", 10.0) for i in range(1, 7)]
    raw[2]["change_pct"] = 0.0
    adj = [raw[0], raw[1], raw[3], raw[4], raw[5]]
    sina = list(raw[:2]) + [_bar("2026-01-03", 10.0, volume=0.0)] + list(raw[3:])
    adapter = _fake_history_adapter(monkeypatch, raw, adj, sina)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert result.data["adjusted_missing_days"] == ["2026-01-03"]


def test_adjusted_only_placeholders_without_eastmoney_raw_falls_back(monkeypatch):
    from yanzhi_gateway.adapters import history_adapter as mod

    sina = [_bar(f"2026-01-0{i}", 10.0 + i) for i in range(1, 6)]
    placeholder = _bar("2026-01-01", 10.0, volume=0.0)
    placeholder["suspended"] = True

    class FakeCal:
        status = "cached"

        def missing(self, start, end, present):
            return []

    class Adapter(mod.HistoryAdapter):
        def _eastmoney(self, sec, days, adjust="none"):
            if adjust == "none":
                raise mod.AdapterError("raw unavailable")
            return [placeholder]

        def _sina(self, sec, days):
            return list(sina)

    monkeypatch.setattr(mod, "_CALENDAR", FakeCal())
    result = Adapter().get_history("600519", 5, adjust="hfq")
    assert result.data["price_basis"] == "raw_fallback"
    assert result.data["adjust_applied"] == "none"


def test_first_day_limit_block_carries_full_half_position():
    rows = _ohlc_rows([11, 11, 12, 12, 12], highs=[11, 11, 12, 12, 12], lows=[11, 11, 12, 12, 12])
    rows[0]["ref_close"] = 10.0
    result = run_backtest(
        rows, strategy="buy_hold", position_pct=50, execution="next_close",
        fee_bps=0, limit_pct=0.10, rebalance="none", infer_historical_st=False,
    )
    assert result["blocked_trades_count"] == 1
    assert result["metrics"]["total_return_pct"] == pytest.approx(4.5455, abs=1e-3)


def test_explicit_limit_does_not_get_inferred_to_five_percent():
    closes = [10.2, 10.0, 10.1, 10.5, 10.4]
    refs = [10.2, 10.2, 10.0, 10.0, 10.5]
    rows = []
    for i in range(5):
        rows.append(
            {
                "date": f"2026-06-{25 + i:02d}", "open": closes[i], "high": closes[i],
                "low": closes[i], "close": closes[i], "ref_close": refs[i],
                "volume": 1e6, "amount": closes[i] * 1e6,
            }
        )
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, execution="next_close",
        fee_bps=0, limit_pct=0.10, limit_policy="all_day",
        infer_historical_st=False,
    )
    assert result["blocked_trades_count"] == 0


def test_sell_fee_is_charged_on_execution_proceeds():
    closes = [10, 9.8, 10, 10, 9.9, 10]
    rows = [
        {
            "date": f"2026-01-0{i + 1}", "open": closes[i], "high": closes[i],
            "low": closes[i], "close": closes[i], "volume": 1e7,
            "amount": closes[i] * 1e7,
        }
        for i in range(6)
    ]
    result = run_backtest(
        rows, strategy="ma_cross", fast=1, slow=2, position_pct=50,
        execution="next_close", fee_bps=200, slippage_bps=200, impact_bps=500,
        rebalance="none", max_participation_pct=100, initial_capital=1_000_000,
    )
    assert result["metrics"]["total_return_pct"] == pytest.approx(-8.4112, abs=1e-3)


def test_suspended_placeholder_on_both_sides_is_not_an_adjusted_gap(monkeypatch):
    raw = [_bar(f"2026-01-{i:02d}", 10.0) for i in range(1, 7)]
    adj = [dict(row) for row in raw]
    sina = [dict(row) for row in raw]
    for rows in (raw, adj, sina):
        rows[2]["volume"] = 0.0
        rows[2]["amount"] = 0.0
        rows[2]["suspended"] = True
    adapter = _fake_history_adapter(monkeypatch, raw, adj, sina)
    result = adapter.get_history("600519", 5, adjust="qfq")
    assert result.data["adjusted_missing_days"] == []
