"""Governed, persistent registration of independently reviewed held-out datasets."""
from __future__ import annotations
import base64, hashlib, json, sqlite3
from datetime import datetime
from pathlib import Path
from research.stage2.cycle069.review_attestation069 import SCOPE, verify_review_attestation
from research.stage2.cycle070.reviewer_registry070 import trusted_key_map

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviewed_datasets (
 dataset_id TEXT PRIMARY KEY, split TEXT NOT NULL, content_sha256 TEXT NOT NULL,
 case_count INTEGER NOT NULL, reviewer_id TEXT NOT NULL,
 reviewer_key_sha256 TEXT NOT NULL, receipt_json TEXT NOT NULL,
 registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_reviewed_fingerprint ON reviewed_datasets(content_sha256);
"""

def authorize_and_register(metadata: dict, cases: list, key_records: list[dict], receipt: dict | None,
                           registry_path: str | Path, *, now: datetime | None = None) -> dict:
    """Fail closed: validate metadata, authorize key, verify signature, persist atomically."""
    required={"dataset_id","content_sha256","split"}
    if not isinstance(metadata,dict) or required-set(metadata):
        return {"registered":False,"independence_verified":False,"stage_promotion":False,"reason":"incomplete_dataset_metadata"}
    dataset_id=metadata["dataset_id"]; fingerprint=metadata["content_sha256"]; split=metadata["split"]
    if not isinstance(dataset_id,str) or not dataset_id.strip() or not isinstance(fingerprint,str) or len(fingerprint)!=64 or any(c not in "0123456789abcdef" for c in fingerprint):
        return {"registered":False,"independence_verified":False,"stage_promotion":False,"reason":"invalid_dataset_identity_or_fingerprint"}
    if split not in {"test","held_out"} or not isinstance(cases,list) or not cases:
        return {"registered":False,"independence_verified":False,"stage_promotion":False,"reason":"invalid_heldout_split_or_cases"}
    keys=trusted_key_map(key_records,required_scope=SCOPE,now=now)
    review=verify_review_attestation(metadata,receipt,keys)
    if not review.get("verified"):
        return {"registered":False,"independence_verified":False,"stage_promotion":False,"reason":review.get("reason","review_not_verified")}
    reviewer=review["reviewer_id"]
    key_bytes=base64.b64decode(keys[reviewer],validate=True)
    key_hash=hashlib.sha256(key_bytes).hexdigest()
    receipt_json=json.dumps(receipt,sort_keys=True,separators=(",",":"))
    con=sqlite3.connect(str(registry_path),timeout=10,isolation_level=None)
    try:
        con.execute("PRAGMA foreign_keys=ON"); con.execute("PRAGMA journal_mode=WAL"); con.executescript(SCHEMA); con.execute("BEGIN IMMEDIATE")
        existing=con.execute("SELECT split,content_sha256,case_count,reviewer_id,reviewer_key_sha256,receipt_json FROM reviewed_datasets WHERE dataset_id=?",(dataset_id,)).fetchone()
        expected=(split,fingerprint,len(cases),reviewer,key_hash,receipt_json)
        if existing:
            if existing!=expected: raise ValueError("conflicting dataset or reviewer evidence already registered")
            con.execute("COMMIT")
            return {"registered":True,"idempotent":True,"independence_verified":True,"reviewer_key_sha256":key_hash,"stage_promotion":False}
        collision=con.execute("SELECT dataset_id FROM reviewed_datasets WHERE content_sha256=? AND split<>?",(fingerprint,split)).fetchone()
        if collision: raise ValueError("identical dataset fingerprint already registered in another split")
        con.execute("INSERT INTO reviewed_datasets(dataset_id,split,content_sha256,case_count,reviewer_id,reviewer_key_sha256,receipt_json) VALUES(?,?,?,?,?,?,?)",(*expected[:5],expected[5]))
        con.execute("COMMIT")
        return {"registered":True,"idempotent":False,"independence_verified":True,"reviewer_key_sha256":key_hash,"stage_promotion":False}
    except Exception:
        if con.in_transaction: con.execute("ROLLBACK")
        raise
    finally: con.close()
