"""Adapter selection. 'auto' stays honest: every fallback is labelled."""

from __future__ import annotations

import os

from .adapters.base import DataAdapter
from .adapters.fixture import FixtureAdapter
from .adapters.multi import MultiSourceAdapter
from .adapters.tencent_adapter import TencentAdapter


def get_adapter(name: str | None = None) -> DataAdapter:
    choice = (name or os.environ.get("YANZHI_ADAPTER") or "auto").lower()

    if choice == "fixture":
        return FixtureAdapter()

    if choice == "tencent":
        return TencentAdapter()

    if choice == "sina":
        from .adapters.sina_adapter import SinaAdapter

        return SinaAdapter()

    if choice == "akshare":
        from .adapters.akshare_adapter import AkshareAdapter

        return AkshareAdapter()

    if choice == "tushare":
        from .adapters.tushare_adapter import TushareAdapter

        return TushareAdapter()

    if choice == "mootdx":
        from .adapters.mootdx_adapter import MootdxAdapter

        return MootdxAdapter()

    if choice != "auto":
        raise ValueError(
            f"unknown adapter: {choice!r} (use auto|akshare|tencent|tushare|mootdx|fixture)"
        )

    from .adapters.akshare_adapter import AkshareAdapter

    try:
        AkshareAdapter()._ak()
    except Exception as exc:
        fallback = FixtureAdapter()
        fallback.degraded = True
        fallback.degraded_reason = (
            f"akshare unavailable ({exc}). Serving fixture data for demo/tests; "
            "numbers are NOT live market data."
        )
        return fallback

    from .adapters.cninfo_adapter import CninfoAdapter
    from .adapters.sina_adapter import SinaAdapter

    secondaries: list[DataAdapter] = [
        TencentAdapter(),
        SinaAdapter(),
        CninfoAdapter(),
    ]
    if os.environ.get("YANZHI_TUSHARE_TOKEN"):
        from .adapters.tushare_adapter import TushareAdapter

        secondaries.append(TushareAdapter())

    return MultiSourceAdapter(AkshareAdapter(), secondaries)
