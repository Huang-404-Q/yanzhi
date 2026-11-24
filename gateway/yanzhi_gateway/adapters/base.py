"""Adapter contract. Every source must declare where each number came from."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class AdapterError(RuntimeError):
    """Raised when a source is unavailable or returns an unusable shape."""


@dataclass
class AdapterResult:
    data: dict[str, Any]
    source: str
    endpoint: str
    as_of: str
    unit: str = ""
    fields: dict[str, Any] = field(default_factory=dict)
    cross_check: dict[str, Any] | None = None
    degraded: bool = False
    degraded_reason: str = ""
    identity_verified: bool = True


class DataAdapter:
    name = "base"
    degraded = False
    degraded_reason = ""

    def get_quote(self, symbol: str) -> AdapterResult:
        raise NotImplementedError

    def get_profile(self, symbol: str, as_of: str = "") -> AdapterResult:
        raise NotImplementedError

    def get_financials(
        self, symbol: str, periods: int = 4, as_of: str = ""
    ) -> AdapterResult:
        raise NotImplementedError
