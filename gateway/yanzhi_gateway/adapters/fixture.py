"""Offline adapter used by tests, demos and CI. Never pretends to be live."""

from __future__ import annotations

import json
from pathlib import Path

from ..utils import resolve_symbol
from .base import AdapterError, AdapterResult, DataAdapter

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"
FIXTURE_AS_OF = "2026-11-20T15:00:00+08:00"


class FixtureAdapter(DataAdapter):
    name = "fixture"

    def __init__(self, fixture_dir: str | Path | None = None) -> None:
        self.dir = Path(fixture_dir) if fixture_dir else FIXTURE_DIR

    def _load(self, symbol: str, kind: str) -> tuple[dict, str]:
        code = resolve_symbol(symbol).code
        path = self.dir / f"{code}.json"
        if not path.exists():
            raise AdapterError(f"no fixture for {code}: {path}")
        blob = json.loads(path.read_text(encoding="utf-8"))
        if kind not in blob:
            raise AdapterError(f"fixture {symbol} has no '{kind}' section")
        return blob[kind], blob.get("as_of", FIXTURE_AS_OF)

    def get_quote(self, symbol: str) -> AdapterResult:
        data, as_of = self._load(symbol, "quote")
        return AdapterResult(
            data=data,
            source="fixture",
            endpoint="fixture/quote",
            as_of=as_of,
            unit="CNY",
            fields={"price": {"unit": "CNY"}, "amount": {"unit": "CNY"}},
        )

    def get_profile(self, symbol: str) -> AdapterResult:
        data, as_of = self._load(symbol, "profile")
        return AdapterResult(
            data=data, source="fixture", endpoint="fixture/profile", as_of=as_of
        )

    def get_history(self, symbol: str, days: int = 120, adjust: str = "none") -> AdapterResult:
        data, as_of = self._load(symbol, "history")
        rows = data.get("days", [])[-days:]
        return AdapterResult(
            data={"symbol": resolve_symbol(symbol).code, "days": rows},
            source="fixture",
            endpoint="fixture/history",
            as_of=rows[-1]["date"] if rows else as_of,
            unit="CNY",
            fields={
                "price": {"unit": "CNY"},
                "volume": {"unit": "shares"},
                "price_basis": adjust,
            },
            # Demo rows must never be cited as identity-verified history.
            identity_verified=False,
        )

    def get_announcements(self, symbol: str, days: int = 90) -> AdapterResult:
        data, as_of = self._load(symbol, "announcements")
        items = data.get("items", [])
        return AdapterResult(
            data={"symbol": resolve_symbol(symbol).code, "items": items},
            source="fixture",
            endpoint="fixture/announcements",
            as_of=items[0]["date"] if items else as_of,
        )

    def get_financials(self, symbol: str, periods: int = 4) -> AdapterResult:
        data, as_of = self._load(symbol, "financials")
        keep = data.get("periods", [])[:periods]
        trimmed = {
            "symbol": data.get("symbol", resolve_symbol(symbol).code),
            "periods": keep,
            "period_type": data.get("period_type", "cumulative"),
            "indicators": {
                key: {
                    **{k: v for k, v in item.items() if k != "values"},
                    "values": {
                        p: item.get("values", {}).get(p) for p in keep
                    },
                }
                for key, item in data.get("indicators", {}).items()
            },
        }
        return AdapterResult(
            data=trimmed,
            source="fixture",
            endpoint="fixture/financials",
            as_of=keep[0] if keep else as_of,
            unit="CNY",
            fields={
                "period_type": "累计（年初至报告期末）",
                "reporting_scope": "合并报表",
                "identity_verified": True,
            },
        )
