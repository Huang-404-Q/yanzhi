from __future__ import annotations

import pytest

from yanzhi_gateway.adapters.base import AdapterError, AdapterResult, DataAdapter
from yanzhi_gateway.adapters.multi import MultiSourceAdapter
from yanzhi_gateway.adapters.tencent_adapter import TencentAdapter
from yanzhi_gateway.crosscheck import compare
from yanzhi_gateway.utils import to_ts_code


def _tencent_payload() -> str:
    parts = ["1", "贵州茅台", "600519", "1436.69", "1485.75", "1475.35", "45973", "0", "0"]
    parts += [""] * 21  # indices 9..29
    parts += [
        "20261123140117",  # 30 time
        "-49.06",  # 31 change
        "-3.30",  # 32 change pct
        "1478.00",  # 33 high
        "1428.00",  # 34 low
        "1436.69/45973/6641793850",  # 35
        "45973",  # 36 volume
        "664179",  # 37 amount (万元)
        "0.37",  # 38 turnover
        "21.86",  # 39 pe
        "",  # 40
        "1478.00",  # 41
        "1428.00",  # 42
        "3.37",  # 43
        "17959.80",  # 44 circ mv (亿)
        "17959.80",  # 45 total mv (亿)
        "6.62",  # 46 pb
        "1634.33",  # 47
        "1337.18",  # 48
    ]
    return 'v_sh600519="' + "~".join(parts) + '";'


def test_tencent_parses_and_converts_units(monkeypatch):
    adapter = TencentAdapter()
    monkeypatch.setattr(adapter, "_fetch", lambda symbol: _tencent_payload())
    result = adapter.get_quote("600519")
    assert result.data["name"] == "贵州茅台"
    assert result.data["price"] == 1436.69
    assert result.data["volume"] == 45973 * 100
    assert result.data["amount"] == 664179 * 10_000
    assert result.data["total_mv"] == pytest.approx(17959.80 * 1e8)
    assert result.as_of == "2026-11-23T14:01:17+08:00"


def _sina_payload() -> str:
    parts = [
        "贵州茅台",  # 0 name
        "1475.350",  # 1 open
        "1485.750",  # 2 prev close
        "1435.740",  # 3 price
        "1478.000",  # 4 high
        "1428.000",  # 5 low
        "1435.670",  # 6 bid
        "1435.740",  # 7 ask
        "4632126",  # 8 volume (shares)
        "6691763646.000",  # 9 amount (CNY)
    ]
    parts += ["0"] * 20  # 10..29
    parts += ["2026-11-23", "14:04:17", "00", ""]  # 30..33
    return 'var hq_str_sh600519="' + ",".join(parts) + '";'


def test_sina_parses_units(monkeypatch):
    from yanzhi_gateway.adapters.sina_adapter import SinaAdapter

    adapter = SinaAdapter()
    monkeypatch.setattr(adapter, "_fetch", lambda symbol: _sina_payload())
    result = adapter.get_quote("600519")
    assert result.data["price"] == 1435.74
    assert result.data["volume"] == 4632126
    assert result.data["amount"] == 6691763646.0
    assert result.data["change_pct"] == pytest.approx(-3.3666, abs=1e-3)
    assert result.as_of == "2026-11-23T14:04:17+08:00"


def test_compare_ok():
    a = {"price": 100.0, "volume": 1000, "pb": 2.0}
    result = compare(
        a,
        dict(a),
        primary_as_of="2026-11-23T14:00:00+08:00",
        secondary_as_of="2026-11-23T14:00:01+08:00",
    )
    assert result["status"] == "ok"
    assert result["conflicts"] == []
    assert set(result["checked"]) == {"price", "volume", "pb"}


def test_compare_conflict():
    a = {"price": 100.0}
    b = {"price": 103.0}
    result = compare(a, b, primary_as_of="2026-11-23", secondary_as_of="2026-11-23")
    assert result["status"] == "conflict"
    assert result["conflicts"][0]["field"] == "price"
    assert result["conflicts"][0]["diff_pct"] == pytest.approx(2.9126, abs=1e-3)


def test_compare_refuses_cross_day():
    result = compare(
        {"price": 100.0},
        {"price": 100.0},
        primary_as_of="2026-11-23T14:00:00+08:00",
        secondary_as_of="2026-11-21",
    )
    assert result["status"] == "as_of_mismatch"
    assert result["checked"] == []


class _Failing(DataAdapter):
    name = "failing"

    def get_quote(self, symbol: str):
        raise AdapterError("source down")


class _Fixed(DataAdapter):
    def __init__(
        self, name: str, price: float, as_of: str = "2026-11-23T14:00:00+08:00"
    ) -> None:
        self.name = name
        self.price = price
        self.as_of = as_of

    def get_quote(self, symbol: str):
        return AdapterResult(
            data={"price": self.price, "pb": 2.0},
            source=self.name,
            endpoint="test",
            as_of=self.as_of,
        )


def test_multi_fails_over_and_labels_degraded():
    adapter = MultiSourceAdapter(_Failing(), [_Fixed("backup", 100.0)])
    result = adapter.get_quote("600519")
    assert result.source == "backup"
    assert result.degraded is True
    assert "failing" in result.degraded_reason
    assert result.cross_check["status"] == "unavailable"


def test_multi_cross_checks_sources():
    adapter = MultiSourceAdapter(_Fixed("primary", 100.0), [_Fixed("backup", 100.4)])
    result = adapter.get_quote("600519")
    assert result.source == "primary"
    assert result.degraded is False
    assert result.cross_check["status"] == "ok"
    assert result.cross_check["secondary_source"] == "backup"


def test_multi_reports_conflict():
    adapter = MultiSourceAdapter(_Fixed("primary", 100.0), [_Fixed("backup", 105.0)])
    result = adapter.get_quote("600519")
    assert result.cross_check["status"] == "conflict"
    assert result.cross_check["conflicts"][0]["field"] == "price"


def _fin(key, values, definition=None):
    from yanzhi_gateway.crosscheck import FIN_INDICATORS

    meta = FIN_INDICATORS[key]
    return {
        "label": meta["label"],
        "unit": meta["unit"],
        "definition": definition or meta["definition"],
        "values": values,
    }


def test_compare_financials_ok_and_partial():
    from yanzhi_gateway.crosscheck import compare_financials

    primary = {
        "periods": ["20250930"],
        "indicators": {
            "roe_weighted": _fin("roe_weighted", {"20250930": 26.4}),
            "debt_ratio": _fin("debt_ratio", {"20250930": 13.2}),
            "gross_margin": _fin("gross_margin", {"20250930": 91.5}),
        },
    }
    secondary = {
        "periods": ["20250930"],
        "indicators": {
            "roe_weighted": _fin("roe_weighted", {"20250930": 26.2}),
            "debt_ratio": _fin("debt_ratio", {"20250930": 13.1}),
        },
    }
    result = compare_financials(primary, secondary)
    assert result["status"] == "partial"  # gross margin only on one side
    assert "roe_weighted@20250930" in result["checked"]
    assert "debt_ratio@20250930" in result["checked"]
    assert result["conflicts"] == []
    assert "gross_margin" in result["missing"]


def test_compare_financials_conflict():
    from yanzhi_gateway.crosscheck import compare_financials

    primary = {"indicators": {"roe_weighted": _fin("roe_weighted", {"20250930": 26.4})}}
    secondary = {"indicators": {"roe_weighted": _fin("roe_weighted", {"20250930": 18.0})}}
    result = compare_financials(primary, secondary)
    assert result["status"] == "conflict"
    assert result["conflicts"][0]["field"] == "roe_weighted@20250930"


def test_compare_financials_skips_different_definitions():
    from yanzhi_gateway.crosscheck import compare_financials

    primary = {
        "indicators": {
            "eps_basic": _fin("eps_basic", {"20250930": 51.5}, "基本每股收益(加权)"),
        }
    }
    secondary = {
        "indicators": {
            "eps_basic": _fin("eps_basic", {"20250930": 53.3}, "基本每股收益(摊薄)"),
        }
    }
    result = compare_financials(primary, secondary)
    assert result["status"] == "no_overlap"
    assert result["checked"] == []
    assert result["skipped"][0]["reason"] == "definition_differs"


def test_multi_financials_uses_second_source():
    class FinPrimary(DataAdapter):
        name = "fin-primary"

        def get_financials(self, symbol, periods=4):
            return AdapterResult(
                data={"periods": ["20250930"], "indicators": {"roe_weighted": _fin("roe_weighted", {"20250930": 26.4})}},
                source=self.name,
                endpoint="x",
                as_of="2025-09-30",
                fields={"reporting_scope": "合并报表"},
            )

    class FinSecondary(DataAdapter):
        name = "fin-secondary"

        def get_financials(self, symbol, periods=4):
            return AdapterResult(
                data={"periods": ["20250930"], "indicators": {"roe_weighted": _fin("roe_weighted", {"20250930": 26.4})}},
                source=self.name,
                endpoint="y",
                as_of="2025-09-30",
                fields={"reporting_scope": "合并报表"},
            )

    adapter = MultiSourceAdapter(FinPrimary(), [FinSecondary()])
    result = adapter.get_financials("600519")
    assert result.cross_check["status"] == "ok"
    assert result.cross_check["secondary_source"] == "fin-secondary"


def test_to_ts_code():
    assert to_ts_code("600519") == "600519.SH"
    assert to_ts_code("000001") == "000001.SZ"
    assert to_ts_code("300750") == "300750.SZ"
    assert to_ts_code("830799") == "830799.BJ"
