from __future__ import annotations

import sys
import types

import pandas as pd

from yanzhi_gateway.adapters.mootdx_adapter import MootdxAdapter


def test_mootdx_maps_daily_bars(monkeypatch):
    frame = pd.DataFrame(
        [
            {"datetime": "2026-01-05", "open": 10, "high": 11, "low": 9, "close": 10.5, "vol": 1000, "amount": 10500},
            {"datetime": "2026-01-06", "open": 10.5, "high": 11, "low": 10, "close": 11, "vol": 1200, "amount": 13200},
        ]
    )

    class Client:
        def bars(self, **kwargs):
            assert kwargs["frequency"] == 9
            return frame

    class Quotes:
        @staticmethod
        def factory(**kwargs):
            return Client()

    module = types.ModuleType("mootdx")
    quotes = types.ModuleType("mootdx.quotes")
    quotes.Quotes = Quotes
    module.quotes = quotes
    monkeypatch.setitem(sys.modules, "mootdx", module)
    monkeypatch.setitem(sys.modules, "mootdx.quotes", quotes)

    result = MootdxAdapter().get_history("600519.SH", 5)
    assert result.data["raw_source"] == "mootdx"
    assert [row["close"] for row in result.data["days"]] == [10.5, 11.0]
    assert "ref_close" not in result.data["days"][1]
