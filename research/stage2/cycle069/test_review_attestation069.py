import base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from logos_stage2.review_attestation069 import canonical_receipt, verify_review_attestation, SCOPE
from logos_stage2.provenance067 import canonical_sha256
from logos_stage2.heldout_gate068 import register_dataset
CASES=[{"id":"x1","request":{"op":"add","a":2,"b":3},"expected":{"value":5}}]
def setup():
    private=Ed25519PrivateKey.generate()
    public=private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    m={"dataset_id":"independent-set-1","title":"Reviewed fixture","source_url":"https://publisher.example/dataset","publisher":"Publisher","authors":["Author"],"license":"CC BY 4.0","published_at":"2025-01-01T00:00:00Z","acquired_at":"2025-02-01T00:00:00Z","split":"held_out","case_count":1,"content_sha256":canonical_sha256(CASES),"answer_key_source":"publisher key","preparation_by":"independent evaluator"}
    r={"reviewer_id":"reviewer-1","dataset_id":m["dataset_id"],"content_sha256":m["content_sha256"],"scope":SCOPE,"reviewed_at":"2025-03-01T00:00:00Z"}
    r["signature"]=base64.b64encode(private.sign(canonical_receipt(r))).decode()
    return m,r,{"reviewer-1":base64.b64encode(public).decode()}
def test_valid_signature(): 
    m,r,t=setup(); assert verify_review_attestation(m,r,t)["verified"]
def test_fingerprint_tamper():
    m,r,t=setup(); r["content_sha256"]="0"*64; assert not verify_review_attestation(m,r,t)["verified"]
def test_untrusted_reviewer():
    m,r,_=setup(); assert verify_review_attestation(m,r,{})["reason"]=="reviewer_not_trusted"
def test_wrong_scope():
    m,r,t=setup(); r["scope"]="metadata_only"; assert verify_review_attestation(m,r,t)["reason"]=="insufficient_review_scope"
def test_bad_signature():
    m,r,t=setup(); r["signature"]=base64.b64encode(b"x"*64).decode(); assert not verify_review_attestation(m,r,t)["verified"]
def test_registry_independence_requires_signature(tmp_path):
    m,r,t=setup(); out=register_dataset(tmp_path/"review.db",m,CASES,review_attestation=r,trusted_reviewers=t)
    assert out["independence_verified"] is True and out["stage_promotion"] is False

def test_valid_attestation_is_persisted_for_audit(tmp_path):
    import sqlite3
    m,r,t=setup(); db=tmp_path/"audit.db"
    register_dataset(db,m,CASES,review_attestation=r,trusted_reviewers=t)
    with sqlite3.connect(db) as con:
        row=con.execute("SELECT reviewer_id,receipt_json,reviewer_public_key_sha256 FROM reviewer_attestations WHERE dataset_id=?",(m["dataset_id"],)).fetchone()
    assert row and row[0]=="reviewer-1" and r["signature"] in row[1] and len(row[2])==64
