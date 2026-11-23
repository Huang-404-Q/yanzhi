"""Local TTL cache backed by SQLite. Keeps repeat runs cheap and fast."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any


def default_cache_path() -> Path:
    env = os.environ.get("YANZHI_CACHE")
    if env:
        return Path(env)
    return Path.home() / ".yanzhi" / "cache.db"


class SqliteCache:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or default_cache_path())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache (
                    key        TEXT PRIMARY KEY,
                    payload    TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    ttl        REAL NOT NULL,
                    source     TEXT NOT NULL
                )
                """
            )

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def get(self, key: str, now: float | None = None) -> dict[str, Any] | None:
        now = time.time() if now is None else now
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload, created_at, ttl FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        payload, created_at, ttl = row
        if ttl >= 0 and now - created_at > ttl:
            return None
        return _decode(payload)

    def get_stale(self, key: str) -> tuple[dict[str, Any], float] | None:
        """Return an expired entry and its age in seconds, for labelled fallback."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload, created_at FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        payload, created_at = row
        decoded = _decode(payload)
        if decoded is None:
            return None
        return decoded, max(0.0, time.time() - created_at)

    def put(self, key: str, payload: dict[str, Any], ttl: float, source: str) -> None:
        # Order by when the observation was captured, not when this process got
        # around to writing it: a delayed stale fetch must not overwrite a newer
        # snapshot.
        observed = _fetched_timestamp(payload)
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO cache (key, payload, created_at, ttl, source) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "payload = excluded.payload, created_at = excluded.created_at, "
                "ttl = excluded.ttl, source = excluded.source "
                "WHERE excluded.created_at >= cache.created_at",
                (
                    key,
                    json.dumps(payload, ensure_ascii=False),
                    observed,
                    ttl,
                    source,
                ),
            )

    def clear(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM cache")


def _fetched_timestamp(payload: dict[str, Any]) -> float:
    try:
        return datetime.fromisoformat(str(payload.get("fetched_at"))).timestamp()
    except (TypeError, ValueError):
        return time.time()


def _decode(raw: str) -> dict[str, Any] | None:
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(value, dict):
        return None
    if not isinstance(value.get("data"), dict) or not value.get("as_of"):
        return None
    return value
