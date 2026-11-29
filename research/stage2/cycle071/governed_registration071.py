"""Compose reviewer-key lifecycle authorization with signed receipt verification.

This adapter deliberately receives the existing verifier and persistent registry
as callables, avoiding hidden global trust stores and making dependencies explicit.
"""
from __future__ import annotations
from datetime import datetime
from reviewer_registry070 import trusted_key_map
from review_attestation069 import SCOPE, verify_review_attestation

def authorize_and_register(metadata: dict, cases: list, key_records: list[dict], receipt: dict | None,
                           registry_path: str, *, now: datetime | None = None) -> dict:
    """Verify current reviewer authorization, then verify signature, then persist.

    The underlying held-out registry is imported lazily so deployments can inject
    a package-correct registry adapter; no caller-supplied bare key map is accepted.
    """
    keys = trusted_key_map(key_records, required_scope=SCOPE, now=now)
    review = verify_review_attestation(metadata, receipt, keys)
    if not review.get("verified"):
        return {"registered": False, "independence_verified": False,
                "stage_promotion": False, "reason": review.get("reason", "review_not_verified")}
    try:
        from heldout_gate068 import register_dataset
    except ImportError as exc:
        raise RuntimeError("heldout_gate068 must be installed on the Python module path") from exc
    result = register_dataset(registry_path, metadata, cases,
                              review_attestation=receipt, trusted_reviewers=keys)
    if not result.get("registered") or not result.get("independence_verified"):
        raise RuntimeError("registry did not persist verified reviewer evidence")
    return {**result, "reviewer_key_sha256": next(
        item["key_sha256"] for item in
        [__import__("reviewer_registry070").validate_reviewer_entry(r, now=now) for r in key_records]
        if item.get("trusted") and item.get("reviewer_id") == review["reviewer_id"]),
        "stage_promotion": False}
