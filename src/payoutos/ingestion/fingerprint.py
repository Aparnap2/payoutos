"""Deterministic SHA-256 file and event fingerprinting for idempotency."""

from __future__ import annotations

import hashlib
from pathlib import Path

CHUNK_SIZE = 65536


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file using bounded streaming reads."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def build_idempotency_key(*parts: str | None) -> str:
    """Build deterministic SHA-256 idempotency key from canonical natural fields."""
    canonical = "|".join("" if part is None else part.strip() for part in parts)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def deterministic_event_id(idempotency_key: str, prefix: str = "evt") -> str:
    """Derive a stable event identifier from an idempotency key."""
    return f"{prefix}_{idempotency_key[:16]}"
