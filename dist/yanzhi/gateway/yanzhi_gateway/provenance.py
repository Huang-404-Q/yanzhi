"""Provenance, evidence hashes and run manifests.

Two digests, because two different claims are being made:

- `data_digest`: the same tool calls over the same data produce the same value,
  regardless of call order, cache warmth or fetch time.
- `evidence_digest`: additionally covers what the run could verify — cross-check
  status, conflicts, degradation and stale fallback. Same data can come with
  different evidence, and the digest must not hide that.

Neither digest covers the model's own answer; that is a host-side artefact.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

CST = timezone(timedelta(hours=8))


def now_cst() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


@dataclass
class Provenance:
    source: str
    endpoint: str
    symbol: str
    as_of: str
    fetched_at: str
    unit: str = ""
    fields: dict[str, Any] = field(default_factory=dict)
    cache_hit: bool = False
    cache_state: str = "miss"  # miss | hit | stale
    stale_age_s: float = 0
    returned_at: str = ""
    degraded: bool = False
    degraded_reason: str = ""
    cross_check: dict[str, Any] = field(default_factory=dict)
    # A stale fallback keeps this attempt's live evidence even when its data was
    # rejected, so evidence_digest can distinguish "sources failed" from
    # "sources disagreed" without adopting unverified numbers.
    live_cross_check: dict[str, Any] = field(default_factory=dict)
    live_source: str = ""
    live_error: str = ""
    unsettled_today_dropped: str = ""


def make_envelope(
    data: dict[str, Any], prov: Provenance, hash_exclude: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Wrap data with its provenance and a stable content hash.

    `hash_exclude` is for evidence-only flags carried in the data for the host's
    convenience (e.g. identity/demo): they belong to evidence_digest, not to the
    reproducibility digest of the data itself.
    """
    hashed = {key: value for key, value in data.items() if key not in hash_exclude}
    content_hash = sha256_json(
        {
            "data": hashed,
            "source": prov.source,
            "symbol": prov.symbol,
            "as_of": prov.as_of,
        }
    )
    provenance = asdict(prov)
    provenance["content_hash"] = content_hash
    return {"data": data, "provenance": provenance}


def evidence_hash(provenance: dict[str, Any]) -> str:
    cross = provenance.get("cross_check") or {}
    payload = {
        "content_hash": provenance.get("content_hash"),
        "source": provenance.get("source"),
        "endpoint": provenance.get("endpoint"),
        "as_of": provenance.get("as_of"),
        "degraded": bool(provenance.get("degraded")),
        "stale": provenance.get("cache_state") == "stale",
        # Unknown identity is not verified identity: a missing flag must never
        # be hashed as if the data's security had been checked.
        "identity_verified": bool(
            (provenance.get("fields") or {}).get("identity_verified", False)
        ),
        "live_error": provenance.get("live_error") or "",
        "live_source": provenance.get("live_source") or "",
        "live_cross_check": provenance.get("live_cross_check") or {},
        "unsettled_today_dropped": provenance.get("unsettled_today_dropped") or "",
        "cross_check": {
            "status": cross.get("status"),
            "reason": cross.get("reason"),
            "secondary_source": cross.get("secondary_source"),
            "secondary_endpoint": cross.get("secondary_endpoint"),
            "secondary_as_of": cross.get("secondary_as_of"),
            "checked": sorted(str(item) for item in cross.get("checked") or []),
            "conflicts": sorted(
                [
                    {
                        "field": item.get("field"),
                        "primary": item.get("primary"),
                        "secondary": item.get("secondary"),
                        "diff_pct": item.get("diff_pct"),
                        "tolerance_pct": item.get("tolerance_pct"),
                    }
                    for item in cross.get("conflicts") or []
                ],
                key=lambda item: str(item.get("field")),
            ),
            "missing": sorted(cross.get("missing") or []),
            "skipped": sorted(
                [
                    {
                        "indicator": item.get("indicator"),
                        "reason": item.get("reason"),
                    }
                    for item in cross.get("skipped") or []
                    if isinstance(item, dict)
                ],
                key=lambda item: str(item.get("indicator")),
            ),
        },
    }
    return sha256_json(payload)


@dataclass
class ManifestEntry:
    tool: str
    args: dict[str, Any]
    source: str
    as_of: str
    content_hash: str
    evidence_hash: str
    cache_state: str
    status: str = "ok"  # ok | error
    error_code: str = ""


class RunManifest:
    """Records every tool call (success or failure) in a run."""

    def __init__(self) -> None:
        self.run_id = uuid.uuid4().hex[:12]
        self.entries: list[ManifestEntry] = []
        # True when this manifest was re-created for an evicted/unknown run id:
        # it cannot claim to be the complete record of that run.
        self.rebuilt = False

    def record(self, tool: str, args: dict[str, Any], envelope: dict[str, Any]) -> None:
        prov = envelope["provenance"]
        self.entries.append(
            ManifestEntry(
                tool=tool,
                args=dict(args),
                source=prov["source"],
                as_of=prov["as_of"],
                content_hash=prov["content_hash"],
                evidence_hash=evidence_hash(prov),
                cache_state=prov.get("cache_state", "miss"),
            )
        )

    def record_error(self, tool: str, args: dict[str, Any], error_code: str) -> None:
        self.entries.append(
            ManifestEntry(
                tool=tool,
                args=dict(args),
                source="",
                as_of="",
                content_hash="",
                evidence_hash="",
                cache_state="miss",
                status="error",
                error_code=error_code,
            )
        )

    def _sorted(self, include_evidence: bool) -> list[dict[str, Any]]:
        rows = []
        for entry in self.entries:
            row = {
                "tool": entry.tool,
                "args": entry.args,
                "source": entry.source,
                "as_of": entry.as_of,
                "content_hash": entry.content_hash,
                "status": entry.status,
                "error_code": entry.error_code,
            }
            if include_evidence:
                row["evidence_hash"] = entry.evidence_hash
            rows.append(row)
        return sorted(rows, key=canonical_json)

    def data_digest(self) -> str:
        return sha256_json(self._sorted(include_evidence=False))

    def evidence_digest(self) -> str:
        return sha256_json(self._sorted(include_evidence=True))

    def digest(self) -> str:
        return self.evidence_digest()

    @property
    def failures(self) -> int:
        return sum(1 for entry in self.entries if entry.status == "error")

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "data_digest": self.data_digest(),
            "evidence_digest": self.evidence_digest(),
            "tool_calls": len(self.entries),
            "failures": self.failures,
            "empty": not self.entries,
            "complete": bool(self.entries) and self.failures == 0 and not self.rebuilt,
            "rebuilt": self.rebuilt,
            "entries": [asdict(entry) for entry in self.entries],
        }

    def reset(self) -> None:
        self.run_id = uuid.uuid4().hex[:12]
        self.entries.clear()
