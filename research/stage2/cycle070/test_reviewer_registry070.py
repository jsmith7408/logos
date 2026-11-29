import base64
from datetime import datetime, timezone
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from reviewer_registry070 import validate_reviewer_entry, trusted_key_map
SCOPE="authorship_and_answer_key_independence"
NOW=datetime(2026,11,29,12,tzinfo=timezone.utc)
def entry():
    key=Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    return {"reviewer_id":"r1","public_key_b64":base64.b64encode(key).decode(),"scopes":[SCOPE],"valid_from":"2026-01-01T00:00:00Z","valid_until":"2027-01-01T00:00:00Z","revoked_at":None}
def test_valid_key_is_trusted(): assert validate_reviewer_entry(entry(),now=NOW)["trusted"]
def test_revoked_key_rejected():
    e=entry(); e["revoked_at"]="2026-11-01T00:00:00Z"
    assert validate_reviewer_entry(e,now=NOW)["reason"]=="reviewer_key_revoked"
def test_expired_key_rejected():
    e=entry(); e["valid_until"]="2026-01-01T00:00:00Z"
    assert not validate_reviewer_entry(e,now=NOW)["trusted"]
def test_not_yet_valid_key_rejected():
    e=entry(); e["valid_from"]="2027-01-01T00:00:00Z"
    assert not validate_reviewer_entry(e,now=NOW)["trusted"]
def test_wrong_scope_excluded(): assert trusted_key_map([entry()],required_scope="metadata_only",now=NOW)=={}
def test_required_scope_included(): assert "r1" in trusted_key_map([entry()],required_scope=SCOPE,now=NOW)
def test_malformed_key_rejected():
    e=entry(); e["public_key_b64"]="not-base64"
    assert not validate_reviewer_entry(e,now=NOW)["trusted"]
def test_duplicate_reviewer_id_rejected():
    e=entry()
    with pytest.raises(ValueError): trusted_key_map([e,e],required_scope=SCOPE,now=NOW)
def test_naive_timestamp_rejected():
    e=entry(); e["valid_from"]="2026-01-01T00:00:00"
    assert not validate_reviewer_entry(e,now=NOW)["trusted"]
def test_missing_record_field_fails_closed():
    e=entry(); del e["revoked_at"]
    assert not validate_reviewer_entry(e,now=NOW)["trusted"]
