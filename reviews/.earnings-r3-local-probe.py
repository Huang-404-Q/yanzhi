import gc
import os
import socket
import sys
import time
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
os.environ["YANZHI_ADAPTER"] = "fixture"
os.environ.pop("YANZHI_TUSHARE_TOKEN", None)

def offline(*args, **kwargs):
    raise AssertionError("network disabled for this probe")

socket.socket.connect = offline
socket.socket.connect_ex = offline

scratch = TemporaryDirectory(prefix="earnings-r3-")
os.environ["YANZHI_CACHE"] = str(Path(scratch.name) / "import.db")

from yanzhi_gateway import server as srv
from yanzhi_gateway.cache import SqliteCache
from yanzhi_gateway.adapters.base import AdapterError
from yanzhi_gateway.adapters.akshare_adapter import AkshareAdapter
from yanzhi_gateway.adapters.fixture import FixtureAdapter
from yanzhi_gateway.adapters.multi import MultiSourceAdapter
from yanzhi_gateway.adapters.sina_adapter import SinaAdapter
from yanzhi_gateway.adapters.tushare_adapter import TushareAdapter

CODE = "600519.SH"
Q3 = "20250930"
Q1 = "20250331"
P = "provenance"

class FakeCache:
    def __init__(self):
        self.hot = {}
        self.stale = {}

    def get(self, key):
        return self.hot.get(key)

    def get_stale(self, key):
        return self.stale.get(key)

    def put(self, key, payload, ttl, source):
        self.hot[key] = deepcopy(payload)

    def expire(self, age=21601):
        self.stale = {key: (value, age) for key, value in self.hot.items()}
        self.hot.clear()

def reset(adapter):
    srv._adapter = adapter
    srv._cache = FakeCache()
    return srv.reset_run_manifest()["run_id"]

def east(dates, values=None):
    frame = {"SECUCODE": [CODE] * len(dates)}
    if dates[0] is not None:
        frame["REPORT_DATE"] = dates
    if values is not None:
        frame["TOTALOPERATEREVE"] = values
    adapter = AkshareAdapter()
    adapter._ak = lambda: SimpleNamespace(
        stock_financial_analysis_indicator_em=lambda **kwargs: pd.DataFrame(frame))
    adapter.get_quote = FixtureAdapter().get_quote
    adapter.get_profile = FixtureAdapter().get_profile
    return adapter

def tushare(date=Q3):
    adapter = TushareAdapter(token="offline-probe")
    adapter._api = SimpleNamespace(
        fina_indicator=lambda **kwargs: pd.DataFrame(
            {"ts_code": [CODE], "end_date": [date], "eps": [1.2]}),
        income=lambda **kwargs: pd.DataFrame(
            {"ts_code": [CODE], "end_date": [date], "revenue": [310]}),
    )
    return adapter

def fetch(symbol=CODE):
    return srv.get_financials(symbol, 8)

def active_manifest(run_id, symbol=CODE):
    return srv.get_run_manifest(expected_run_id=run_id, symbol=symbol)

def unavailable(*args, **kwargs):
    raise AdapterError("offline")

def sina_frame(malformed=False):
    columns = ({"renamed": [Q3]} if malformed else
               {"\u65e5\u671f": [Q3], "\u52a0\u6743\u6bcf\u80a1\u6536\u76ca(\u5143)": [1.1]})
    return SimpleNamespace(stock_financial_analysis_indicator=lambda **kwargs: pd.DataFrame(columns))

run = reset(east([Q1, Q3, "20251130"], [100, 300, 900]))
bad_date = fetch()
assert bad_date[P]["as_of"] == "20251130" and not bad_date[P]["degraded"]
assert bad_date["data"]["periods"] == ["20251130", Q3, Q1]
reset(FixtureAdapter())
demo = fetch()
assert demo[P]["as_of"] == "2026-11-20T15:00:00+08:00"
assert demo["data"]["periods"][0] == Q3 and "reporting_scope" not in demo[P]["fields"]
reset(tushare("2025-09-30"))
hyphenated = fetch()
assert hyphenated[P]["as_of"] == Q3
assert hyphenated["data"]["indicators"]["eps_basic"]["values"] == {"2025-09-30": 1.2}
print("Dates: invalid newest=20251130; fixture as_of/scope missing; Tushare hyphenated value key mismatch")

reset(MultiSourceAdapter(east([Q3]), [tushare()]))
fallback = fetch()
assert fallback[P]["source"] == "tushare" and fallback[P]["degraded"]
assert fetch()[P]["cache_state"] == "hit"
run = reset(MultiSourceAdapter(east([Q3, Q1], [None, 100]), [tushare()]))
latest_empty = fetch()
assert latest_empty[P]["as_of"] == Q3 and latest_empty[P]["source"] == "eastmoney"
assert all(row["values"][Q3] is None for row in latest_empty["data"]["indicators"].values())
assert latest_empty[P]["cross_check"]["status"] == "no_overlap" and not latest_empty[P]["degraded"]
assert fetch()[P]["cache_state"] == "hit" and active_manifest(run)["complete"]
print("Coverage: all-empty falls back; empty latest still eastmoney/no_overlap/miss->hit/complete")

adapter = tushare()
reset(adapter)
first = fetch("SH600519")
assert first["data"]["symbol"] == "600519"
assert first[P]["cache_state"] == "miss" and fetch()[P]["cache_state"] == "hit"
adapter._api.fina_indicator = unavailable
legacy = deepcopy(srv._cache.hot)
for item in legacy.values():
    item["data"]["symbol"] = CODE
srv._cache.expire()
current_stale = fetch()
assert current_stale[P]["cache_state"] == "stale" and current_stale[P]["stale_age_s"] == 21601
srv._cache.hot = legacy
srv._cache.expire()
assert fetch()["error_code"] == "SOURCE_ERROR"
print("Tushare cache: new miss->hit->stale(21601s); old full-symbol payload -> SOURCE_ERROR")

reset(MultiSourceAdapter(east([None]), [tushare()]))
assert fetch()[P]["source"] == "tushare"
reset(MultiSourceAdapter(tushare(), [east([None])]))
secondary_failure = fetch()
assert secondary_failure[P]["source"] == "tushare"
assert secondary_failure[P]["cross_check"]["status"] == "unavailable"
run = reset(east([None]))
assert fetch()["error_code"] == "SOURCE_ERROR"
assert active_manifest(run)["failures"] == 1 and not active_manifest(run)["complete"]
eligible = east([Q3], [300])
reset(eligible)
assert fetch()[P]["cache_state"] == "miss"
srv._cache.expire()
eligible._ak = east([None])._ak
assert fetch()[P]["cache_state"] == "stale"
print("Missing REPORT_DATE: alternate source, retained primary, and recorded SOURCE_ERROR verified")

run = reset(MultiSourceAdapter(east([Q3], [300]), [SinaAdapter(), tushare()]))
srv._adapter.get_quote = FixtureAdapter().get_quote
srv.get_quote(CODE)
with patch.dict(sys.modules, {"akshare": sina_frame(malformed=True)}):
    try:
        fetch()
    except KeyError as exc:
        assert exc.args == ("\u65e5\u671f",)
    else:
        raise AssertionError("Sina KeyError did not propagate")
m = active_manifest(run)
assert m["consistent"] and m["complete"] and m["failures"] == 0
assert [entry["tool"] for entry in m["entries"]] == ["get_quote"]
assert active_manifest(run, "SH600519")["problems"] == ["symbol"]
run = reset(FixtureAdapter())
srv.get_quote("SH600519")
srv.get_profile("SH600519")
fetch("SH600519")
assert active_manifest(run, CODE)["complete"] and active_manifest(run, CODE)["consistent"]
assert active_manifest(run, "SH600519")["problems"] == ["symbol"]
print("Sina missing date: KeyError, manifest quote-only/consistent/complete; SH600519 falsely inconsistent")

with patch.dict(sys.modules, {"akshare": sina_frame()}):
    a = east([Q3], [300])
    alt = SinaAdapter()
    run = reset(MultiSourceAdapter(a, [alt]))
    primary = fetch()
    assert primary[P]["source"] == "eastmoney"
    srv._cache.expire()
    a.get_financials = unavailable
    reference = fetch()
    assert (reference[P]["source"], reference[P]["fields"]["identity_verified"],
            reference[P]["cache_state"]) == ("sina", False, "miss")
    assert reference[P]["degraded"]
    a.get_financials = east([Q3], [301]).get_financials
    hot = fetch()
    assert hot[P]["source"] == "sina" and hot[P]["cache_state"] == "hit"
    assert active_manifest(run)["complete"]
    a.get_financials = unavailable
    srv._cache.hot.clear()
    with patch.dict(sys.modules, {"akshare": sina_frame(malformed=True)}):
        try:
            fetch()
        except KeyError:
            pass
        else:
            raise AssertionError("Sina KeyError did not bypass retained verified stale")
        for cached in srv._cache.stale.values():
            assert cached[0]["source"] == "eastmoney" and cached[1] == 21601
        reset(MultiSourceAdapter(east([None]), [alt, tushare()]))
        try:
            fetch()
        except KeyError:
            pass
        else:
            raise AssertionError("Sina KeyError did not prevent trying Tushare")
print("Sina identity false; it masks 21601s verified stale and recovery; malformed Sina bypasses stale")

with patch.dict(sys.modules, {"akshare": sina_frame()}):
    healthy = east([Q3], [300])
    reset(MultiSourceAdapter(healthy, [SinaAdapter()]))
    srv._cache = SqliteCache(Path(scratch.name) / "real.db")
    assert fetch()[P]["source"] == "eastmoney"
    key = srv._cache_key("financials", CODE, "p8")
    with srv._cache._conn() as conn:
        conn.execute("UPDATE cache SET created_at = ? WHERE key = ?", (time.time() - 21601, key))
    conn.close()
    assert srv._cache.get(key) is None
    assert srv._cache.get_stale(key)[0]["source"] == "eastmoney"
    healthy.get_financials = unavailable
    assert fetch()[P]["source"] == "sina"
    assert srv._cache.get_stale(key)[0]["source"] == "sina"
    healthy.get_financials = east([Q3], [301]).get_financials
    assert fetch()[P]["cache_state"] == "hit"

    reset(east([Q3], [300]))
    srv._cache = SqliteCache(Path(scratch.name) / "legacy.db")
    assert fetch()[P]["source"] == "eastmoney"
    key = srv._cache_key("financials", CODE, "p8")
    legacy = srv._cache.get(key)
    for row in legacy["data"]["indicators"].values():
        row["values"][Q3] = None
    srv._cache.put(key, legacy, srv.TTL["financials"], "eastmoney")
    hit = fetch()
    assert hit[P]["cache_state"] == "hit" and not hit[P]["degraded"]
    assert all(row["values"][Q3] is None for row in hit["data"]["indicators"].values())
print("SQLite: unverified fallback overwrites verified data; legacy v2 all-empty payload remains a hit")
gc.collect()
scratch.cleanup()

