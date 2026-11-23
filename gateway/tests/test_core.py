from __future__ import annotations

import json

from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.cache import SqliteCache
from yanzhi_gateway.provenance import (
    Provenance,
    RunManifest,
    make_envelope,
    sha256_json,
)
from yanzhi_gateway.utils import normalize_symbol, to_number


def _prov(symbol="600519", as_of="2026-11-21", fetched_at="2026-11-23T10:00:00+08:00"):
    return Provenance(
        source="fixture",
        endpoint="fixture/quote",
        symbol=symbol,
        as_of=as_of,
        fetched_at=fetched_at,
    )


def test_hash_is_key_order_independent():
    assert sha256_json({"a": 1, "b": 2}) == sha256_json({"b": 2, "a": 1})


def test_envelope_hash_ignores_fetch_time():
    data = {"price": 1480.5}
    first = make_envelope(data, _prov(fetched_at="2026-11-23T10:00:00+08:00"))
    second = make_envelope(data, _prov(fetched_at="2026-11-23T18:00:00+08:00"))
    assert first["provenance"]["content_hash"] == second["provenance"]["content_hash"]


def test_manifest_digest_is_reproducible():
    data = {"price": 1480.5}
    digests = []
    for _ in range(2):
        manifest = RunManifest()
        manifest.record("get_quote", {"symbol": "600519"}, make_envelope(data, _prov()))
        digests.append(manifest.digest())
    assert digests[0] == digests[1]


def test_manifest_digest_ignores_cache_state():
    data = {"price": 1480.5}
    cold, warm = RunManifest(), RunManifest()
    prov_cold = _prov()
    prov_warm = _prov()
    prov_warm.cache_hit = True
    cold.record("get_quote", {"symbol": "600519"}, make_envelope(data, prov_cold))
    warm.record("get_quote", {"symbol": "600519"}, make_envelope(data, prov_warm))
    assert cold.digest() == warm.digest()


def test_cache_respects_ttl(tmp_path):
    cache = SqliteCache(tmp_path / "cache.db")
    payload = {"data": {}, "as_of": "2026-11-23"}
    cache.put("k", payload, ttl=10, source="fixture")
    assert cache.get("k") == payload
    assert cache.get("k", now=10**12) is None


def test_cache_stale_fallback(tmp_path):
    cache = SqliteCache(tmp_path / "cache.db")
    payload = {"data": {}, "as_of": "2026-11-23"}
    cache.put("k", payload, ttl=0, source="fixture")
    stale = cache.get_stale("k")
    assert stale is not None
    assert stale[0] == payload
    assert stale[1] >= 0


def test_server_serves_labelled_stale_data(monkeypatch, tmp_path):
    from yanzhi_gateway import server as srv
    from yanzhi_gateway.adapters.base import AdapterError
    from yanzhi_gateway.adapters.fixture import FixtureAdapter

    class Failing(FixtureAdapter):
        def get_quote(self, symbol: str):
            raise AdapterError("source rate-limited")

    monkeypatch.setattr(srv, "_cache", SqliteCache(tmp_path / "cache.db"))
    monkeypatch.setattr(srv, "_adapter", FixtureAdapter())

    warm = srv.get_quote("600519")
    assert warm["provenance"]["degraded"] is False

    key = srv._cache_key("quote", "600519.SH", "")
    monkeypatch.setattr(srv, "_adapter", Failing())
    # rewrite with ttl=0 so the entry is immediately expired but still on disk
    srv._cache.put(key, srv._cache.get(key), 0, "fixture")

    stale = srv.get_quote("600519")
    assert stale["provenance"]["degraded"] is True
    assert stale["provenance"]["cache_state"] == "stale"
    assert "缓存" in stale["provenance"]["degraded_reason"]
    assert stale["provenance"]["content_hash"] == warm["provenance"]["content_hash"]


def test_fixture_adapter_end_to_end():
    adapter = FixtureAdapter()
    quote = adapter.get_quote("600519")
    assert quote.data["symbol"] == "600519"
    assert quote.source == "fixture"

    financials = adapter.get_financials("600519", periods=2)
    assert financials.data["periods"] == ["20250930", "20250630"]
    assert all(
        set(item["values"]) == {"20250930", "20250630"}
        for item in financials.data["indicators"].values()
    )


def test_fixture_envelope_is_json_serializable():
    adapter = FixtureAdapter()
    envelope = make_envelope(adapter.get_profile("600519").data, _prov())
    assert json.loads(json.dumps(envelope, ensure_ascii=False))


def test_normalize_symbol():
    assert normalize_symbol("sh600519") == "600519"
    assert normalize_symbol("600519.SH") == "600519"
    assert normalize_symbol(" 600519 ") == "600519"


def test_to_number_handles_nan_and_none():
    assert to_number("3.5") == 3.5
    assert to_number(None) is None
    assert to_number(float("nan")) is None
