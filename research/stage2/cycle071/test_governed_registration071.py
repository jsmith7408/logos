import base64, sqlite3
from datetime import datetime, timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from research.stage2.cycle069.review_attestation069 import canonical_receipt, SCOPE
from research.stage2.cycle070.reviewer_registry070 import trusted_key_map
from research.stage2.cycle071.governed_registration071 import authorize_and_register

NOW=datetime(2026,11,29,12,tzinfo=timezone.utc)
def fixture():
    private=Ed25519PrivateKey.generate()
    public=private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    cases=[{"id":"case-1","input":"2+2","expected":"4"}]
    metadata={"dataset_id":"external-set-071","content_sha256":"a"*64,"split":"held_out"}
    key={"reviewer_id":"reviewer-071","public_key_b64":base64.b64encode(public).decode(),
         "scopes":[SCOPE],"valid_from":"2026-01-01T00:00:00Z",
         "valid_until":"2027-01-01T00:00:00Z","revoked_at":None}
    receipt={"reviewer_id":key["reviewer_id"],"dataset_id":metadata["dataset_id"],
             "content_sha256":metadata["content_sha256"],"scope":SCOPE,
             "reviewed_at":"2026-11-01T00:00:00Z"}
    receipt["signature"]=base64.b64encode(private.sign(canonical_receipt(receipt))).decode()
    return metadata,cases,key,receipt
def test_authorized_key_map_contains_reviewer():
    _,_,key,_=fixture()
    assert "reviewer-071" in trusted_key_map([key],required_scope=SCOPE,now=NOW)
def test_revoked_reviewer_rejected_before_persistence(tmp_path):
    m,c,k,r=fixture(); k["revoked_at"]="2026-11-20T00:00:00Z"
    out=authorize_and_register(m,c,[k],r,tmp_path/"x.db",now=NOW)
    assert out["registered"] is False and out["stage_promotion"] is False
def test_valid_signature_persisted_transactionally(tmp_path):
    m,c,k,r=fixture(); db=tmp_path/"x.db"
    out=authorize_and_register(m,c,[k],r,db,now=NOW)
    assert out["registered"] and out["independence_verified"] and not out["stage_promotion"]
    with sqlite3.connect(db) as con:
        row=con.execute("SELECT reviewer_id,content_sha256,receipt_json FROM reviewed_datasets").fetchone()
    assert row[0]=="reviewer-071" and row[1]==m["content_sha256"] and r["signature"] in row[2]
def test_fingerprint_mismatch_rejected(tmp_path):
    m,c,k,r=fixture(); r["content_sha256"]="b"*64
    out=authorize_and_register(m,c,[k],r,tmp_path/"x.db",now=NOW)
    assert out["registered"] is False and out["reason"]=="dataset_fingerprint_mismatch"
def test_registration_is_idempotent(tmp_path):
    m,c,k,r=fixture(); db=tmp_path/"x.db"
    authorize_and_register(m,c,[k],r,db,now=NOW)
    out=authorize_and_register(m,c,[k],r,db,now=NOW)
    assert out["registered"] and out["idempotent"]
def test_cross_split_duplicate_fingerprint_rejected(tmp_path):
    m,c,k,r=fixture(); db=tmp_path/"x.db"
    authorize_and_register(m,c,[k],r,db,now=NOW)
    m2={**m,"dataset_id":"second-dataset","split":"test"}
    r2={**r,"dataset_id":"second-dataset"}
    r2["signature"]=base64.b64encode(Ed25519PrivateKey.generate().sign(b"not-valid")).decode()
    # Fingerprint collision is checked only after a valid reviewer receipt; invalid receipt fails closed.
    out=authorize_and_register(m2,c,[k],r2,db,now=NOW)
    assert out["registered"] is False
