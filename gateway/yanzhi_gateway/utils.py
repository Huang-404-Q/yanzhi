"""Symbol identity, text hygiene and error sanitising."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any


class SymbolError(ValueError):
    pass


MARKET_ALIASES = {"SH": "SH", "SS": "SH", "SZ": "SZ", "BJ": "BJ", "BSE": "BJ"}
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Security:
    code: str
    market: str

    @property
    def canonical(self) -> str:
        return f"{self.code}.{self.market}"

    @property
    def prefix(self) -> str:
        return self.market.lower()


def resolve_symbol(symbol: str) -> Security:
    """Parse an A-share stock id, preserving an explicit exchange and rejecting
    anything that is not a stock (B shares, indices expressed with the wrong
    exchange, malformed input)."""
    s = str(symbol).strip().upper().replace(" ", "")
    explicit: str | None = None
    code: str

    if "." in s:
        head, _, tail = s.partition(".")
        if not (head.isdigit() and tail in MARKET_ALIASES):
            raise SymbolError(f"无法解析证券代码: {symbol!r}（示例：600519 / 600519.SH / SZ000001）")
        code, explicit = head, MARKET_ALIASES[tail]
    elif len(s) == 8 and s.isdigit() is False and s[:2] in MARKET_ALIASES and s[2:].isdigit():
        explicit, code = MARKET_ALIASES[s[:2]], s[2:]
    elif s.isdigit():
        code = s
    else:
        raise SymbolError(f"无法解析证券代码: {symbol!r}（示例：600519 / 600519.SH / SZ000001）")

    if len(code) != 6:
        raise SymbolError(f"证券代码必须是 6 位数字: {symbol!r}")
    if code.startswith("899"):
        raise SymbolError("北证 50 等指数代码不支持，本产品只接受 A 股股票")

    # B shares have their own currency and quotes; this product is A shares only.
    if code.startswith("2"):
        raise SymbolError("深市 B 股（200xxx）暂不支持，本产品只覆盖 A 股股票")
    if code.startswith("9") and not code.startswith("920"):
        raise SymbolError("沪市 B 股（900xxx）暂不支持，本产品只覆盖 A 股股票")

    if code.startswith("920") or code[0] in "48":
        market = "BJ"
    elif code[0] == "6":
        market = "SH"
    elif code[0] in "03":
        market = "SZ"
    elif code[0] == "5":
        market = "SH"
    elif code[0] == "1":
        market = "SZ"
    else:
        raise SymbolError(f"无法识别的 A 股/ETF 代码: {symbol!r}")

    # Accept stock and ETF ranges only. 399/000300-style index codes share the
    # same first digit as stocks and would otherwise be routed to an issuer.
    stock_sh = code.startswith(("600", "601", "603", "605", "688", "689"))
    etf_sh = code.startswith(("51", "56", "58"))
    stock_sz = code.startswith(("000", "001", "002", "003", "300", "301"))
    etf_sz = code.startswith("159")
    if market == "SH" and not (stock_sh or etf_sh):
        raise SymbolError(f"{symbol!r} 不是本产品支持的沪市 A 股/ETF 代码（指数/债券不支持）")
    if market == "SZ" and not (stock_sz or etf_sz):
        raise SymbolError(f"{symbol!r} 不是本产品支持的深市 A 股/ETF 代码（指数/债券不支持）")
    if market == "BJ" and not (code[0] in "48" or code.startswith("920")):
        raise SymbolError(f"{symbol!r} 不是本产品支持的北交所股票代码")

    if explicit and explicit != market:
        hint = ""
        if explicit == "SH" and code.startswith(("000", "399")):
            hint = "；带 SH 的 000/399 代码通常是指数，本产品只支持 A 股股票"
        raise SymbolError(
            f"市场标识不一致: {symbol!r} 标注为 {explicit}，但该代码属于 {market}{hint}"
        )
    return Security(code=code, market=market)


def is_etf(sec) -> bool:
    return sec.code.startswith(("51", "56", "58", "159"))


def normalize_symbol(symbol: str) -> str:
    return resolve_symbol(symbol).code


def to_ts_code(symbol: str) -> str:
    sec = resolve_symbol(symbol)
    return f"{sec.code}.{sec.market}"


def market_prefix(symbol: str) -> str:
    return resolve_symbol(symbol).prefix


STANDARD_PERIOD_SUFFIXES = {"0331", "0630", "0930", "1231"}


def is_report_period(text: str) -> bool:
    """A-share financial periods are quarter ends, not arbitrary valid dates."""
    if len(text) != 8 or not text.isdigit():
        return False
    if text[4:] not in STANDARD_PERIOD_SUFFIXES:
        return False
    try:
        from datetime import datetime as _dt

        _dt.strptime(text, "%Y%m%d")
    except ValueError:
        return False
    return True


def clean_text(value: Any, limit: int = 200) -> str | None:
    """Normalise a third-party string: strip control chars, collapse spaces, cap length."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = CONTROL_CHARS.sub(" ", str(value))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] if text else None


def sanitize_error(exc: BaseException | str, limit: int = 300) -> str:
    """Remove credentials, query strings and local paths before an error is shown,
    cached or embedded in a shareable report."""
    text = str(exc)
    # Specific shapes first: a generic key=value rule would consume "Bearer"
    # and leave the credential itself untouched.
    text = re.sub(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+", "Bearer ***", text)
    text = re.sub(
        r'(?i)"(token|api[_-]?key|authorization|secret)"\s*:\s*"[^"]*"',
        r'"\1":"***"',
        text,
    )
    text = re.sub(
        r"(?i)\b(token|api[_-]?key|authorization|secret)\b\s*[=:]\s*\S+",
        r"\1=***",
        text,
    )
    text = re.sub(r"(?i)(https?://[^\s?]+)\?[^\s]*", r"\1?***", text)
    text = re.sub(r"[A-Za-z]:\\[^\s'\"]+", "<path>", text)
    text = re.sub(r"/(?:home|Users|tmp)/[^\s'\"]+", "<path>", text)
    text = CONTROL_CHARS.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def to_number(value: Any) -> float | int | None:
    """Coerce numpy/pandas values to plain JSON numbers; NaN -> None."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip().replace("%", "").replace(",", "")
        if not value or value in {"-", "--", "None", "nan"}:
            return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return int(f) if f.is_integer() and abs(f) < 1e15 else f
