"""Verify externally signed reviewer attestations for a specific dataset.

A valid signature proves that a trusted key signed the stated review receipt;
it does not independently prove the reviewer's honesty or competence.
"""
from __future__ import annotations
import base64
import json
from datetime import datetime
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

REQUIRED = {"reviewer_id", "dataset_id", "content_sha256", "scope", "reviewed_at", "signature"}
SCOPE = "authorship_and_answer_key_independence"

def canonical_receipt(receipt: dict) -> bytes:
    body = {k: receipt[k] for k in ("reviewer_id", "dataset_id", "content_sha256", "scope", "reviewed_at")}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def verify_review_attestation(metadata: dict, receipt: dict | None, trusted_reviewers: dict) -> dict:
    """Verify Ed25519 receipt against trusted reviewer keys (base64 raw public keys)."""
    if not isinstance(receipt, dict) or REQUIRED - set(receipt):
        return {"verified": False, "reason": "missing_review_attestation"}
    reviewer = receipt.get("reviewer_id")
    if not isinstance(reviewer, str) or reviewer not in trusted_reviewers:
        return {"verified": False, "reason": "reviewer_not_trusted"}
    if receipt.get("dataset_id") != metadata.get("dataset_id"):
        return {"verified": False, "reason": "dataset_id_mismatch"}
    if receipt.get("content_sha256") != metadata.get("content_sha256"):
        return {"verified": False, "reason": "dataset_fingerprint_mismatch"}
    if receipt.get("scope") != SCOPE:
        return {"verified": False, "reason": "insufficient_review_scope"}
    try:
        reviewed = datetime.fromisoformat(receipt["reviewed_at"].replace("Z", "+00:00"))
        if reviewed.tzinfo is None:
            raise ValueError("timezone required")
        public_bytes = base64.b64decode(trusted_reviewers[reviewer], validate=True)
        signature = base64.b64decode(receipt["signature"], validate=True)
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical_receipt(receipt))
    except (ValueError, TypeError, KeyError, InvalidSignature):
        return {"verified": False, "reason": "invalid_signature_or_receipt"}
    return {"verified": True, "reviewer_id": reviewer, "scope": SCOPE,
            "reviewed_at": receipt["reviewed_at"],
            "limitation": "signature authenticates the receipt, not reviewer competence or truthfulness"}
