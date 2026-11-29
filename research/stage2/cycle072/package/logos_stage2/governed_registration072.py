"""Governed registration using the existing provenance and SQLite registry."""
from datetime import datetime, timezone
import base64
from .provenance067 import validate_provenance
from .review_attestation069 import SCOPE, verify_review_attestation
from .heldout_gate068 import register_dataset


def instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def authorize_and_register(metadata, cases, key_records, receipt, registry_path, *, now=None):
    evidence = validate_provenance(metadata, cases)
    if evidence['split'] not in ('test', 'held_out'):
        raise ValueError('held-out split required')
    current = instant(now if now is not None else datetime.now(timezone.utc))
    def reject(reason):
        return {'registered': False, 'review_signature_verified': False,
                'independence_verified': False, 'stage_promotion': False, 'reason': reason}
    if not isinstance(receipt, dict) or not isinstance(receipt.get('reviewer_id'), str):
        return reject('missing_review_attestation')
    try:
        reviewed = instant(receipt.get('reviewed_at'))
        if reviewed > current or reviewed < instant(metadata['acquired_at']):
            return reject('review_timestamp_outside_evidence_window')
        if not isinstance(key_records, list):
            raise ValueError('key records must be a list')
        matching = [r for r in key_records if isinstance(r, dict) and r.get('reviewer_id') == receipt['reviewer_id']]
        if len(matching) != 1:
            return reject('missing_or_ambiguous_reviewer')
        key = matching[0]
        start, end = instant(key['valid_from']), instant(key['valid_until'])
        revoked = None if key['revoked_at'] is None else instant(key['revoked_at'])
        scopes = key['scopes']
        if not isinstance(scopes, list) or SCOPE not in scopes or not all(isinstance(s, str) for s in scopes):
            return reject('review_scope_not_authorized')
        if not start <= reviewed <= current < end or (revoked is not None and revoked <= current):
            return reject('reviewer_key_not_authorized')
        if len(base64.b64decode(key['public_key_b64'], validate=True)) != 32:
            raise ValueError('invalid key length')
        if not isinstance(receipt.get('signature'), str):
            raise ValueError('invalid signature type')
        keys = {receipt['reviewer_id']: key['public_key_b64']}
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return reject('malformed_review_or_key_record')
    review = verify_review_attestation(metadata, receipt, keys)
    if not review['verified']:
        return reject(review['reason'])
    result = register_dataset(registry_path, metadata, cases, review_attestation=receipt, trusted_reviewers=keys)
    return {**result, 'review_signature_verified': True,
            'independence_verified': False, 'stage_promotion': False}
