"""Compose reviewer governance, Ed25519 verification and durable held-out registration."""
from __future__ import annotations
from datetime import datetime
from research.stage2.cycle069.review_attestation069 import SCOPE, verify_review_attestation
from research.stage2.cycle070.reviewer_registry070 import trusted_key_map, validate_reviewer_entry

def authorize_and_register(metadata: dict, cases: list, key_records: list[dict], receipt: dict | None,
                           registry_path: str, *, now: datetime | None = None) -> dict:
    """Authorize a current reviewer key, verify its receipt, then persist the audit record."""
    keys = trusted_key_map(key_records, required_scope=SCOPE, now=now)
    review = verify_review_attestation(metadata, receipt, keys)
    if not review.get("verified"):
        return {"registered": False, "independence_verified": False,
                "stage_promotion": False, "reason": review.get("reason", "review_not_verified")}
    from research.stage2.cycle069.heldout_gate068 import register_dataset
    result = register_dataset(registry_path, metadata, cases,
                              review_attestation=receipt, trusted_reviewers=keys)
    if not result.get("registered") or not result.get("independence_verified"):
        raise RuntimeError("registry did not persist verified reviewer evidence")
    checked = [validate_reviewer_entry(record, now=now) for record in key_records]
    reviewer = next((item for item in checked if item.get("trusted") and item.get("reviewer_id") == review["reviewer_id"]), None)
    if reviewer is None:
        raise RuntimeError("verified reviewer key disappeared during registration")
    return {**result, "reviewer_key_sha256": reviewer["key_sha256"], "stage_promotion": False}
