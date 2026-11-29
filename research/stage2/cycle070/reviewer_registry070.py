"""Fail-closed trusted reviewer key registry with explicit revocation and scope."""
from __future__ import annotations
import base64, hashlib
from datetime import datetime, timezone

REQUIRED = {"reviewer_id", "public_key_b64", "scopes", "valid_from", "valid_until", "revoked_at"}

def _time(value: str | None) -> datetime | None:
    if value is None: return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None: raise ValueError("timezone-aware timestamp required")
    return parsed.astimezone(timezone.utc)

def validate_reviewer_entry(entry: dict, *, now: datetime | None = None) -> dict:
    """Validate one pinned Ed25519 reviewer key record; missing data is never trusted."""
    if not isinstance(entry, dict) or REQUIRED - set(entry):
        return {"trusted": False, "reason": "incomplete_reviewer_record"}
    try:
        if not isinstance(entry["reviewer_id"], str) or not entry["reviewer_id"].strip():
            raise ValueError("invalid reviewer ID")
        key = base64.b64decode(entry["public_key_b64"], validate=True)
        if len(key) != 32: raise ValueError("Ed25519 public key must be 32 bytes")
        if not isinstance(entry["scopes"], list) or not all(isinstance(s, str) for s in entry["scopes"]):
            raise ValueError("invalid scopes")
        start, end, revoked = _time(entry["valid_from"]), _time(entry["valid_until"]), _time(entry["revoked_at"])
        if start is None or end is None or end <= start: raise ValueError("invalid key validity interval")
    except (ValueError, TypeError, KeyError):
        return {"trusted": False, "reason": "invalid_reviewer_record"}
    instant = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if revoked is not None and revoked <= instant: return {"trusted": False, "reason": "reviewer_key_revoked"}
    if instant < start or instant > end: return {"trusted": False, "reason": "reviewer_key_outside_validity"}
    return {"trusted": True, "reviewer_id": entry["reviewer_id"], "public_key_b64": entry["public_key_b64"],
            "scopes": tuple(entry["scopes"]), "key_sha256": hashlib.sha256(key).hexdigest()}

def trusted_key_map(entries: list[dict], *, required_scope: str, now: datetime | None = None) -> dict:
    """Return reviewer->key map for only currently valid, unrevoked, scoped keys."""
    result = {}
    for entry in entries:
        checked = validate_reviewer_entry(entry, now=now)
        if checked["trusted"] and required_scope in checked["scopes"]:
            rid = checked["reviewer_id"]
            if rid in result: raise ValueError("duplicate trusted reviewer ID")
            result[rid] = checked["public_key_b64"]
    return result
