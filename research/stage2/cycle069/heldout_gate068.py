"""Persistent fail-closed held-out dataset registry with signed review audit."""
from __future__ import annotations
import sqlite3, base64, hashlib, json
from pathlib import Path
from .provenance067 import validate_provenance
from .review_attestation069 import verify_review_attestation

SCHEMA = """
CREATE TABLE IF NOT EXISTS benchmark_datasets (
 dataset_id TEXT PRIMARY KEY, split TEXT NOT NULL, content_sha256 TEXT NOT NULL,
 case_count INTEGER NOT NULL, provenance_integrity_verified INTEGER NOT NULL CHECK(provenance_integrity_verified=1),
 registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_benchmark_fingerprint ON benchmark_datasets(content_sha256);
CREATE TABLE IF NOT EXISTS reviewer_attestations (
 dataset_id TEXT PRIMARY KEY REFERENCES benchmark_datasets(dataset_id),
 reviewer_id TEXT NOT NULL, receipt_json TEXT NOT NULL,
 reviewer_public_key_sha256 TEXT NOT NULL,
 recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

def register_dataset(db_path: str | Path, metadata: dict, cases: list, *,
                     review_attestation: dict | None = None,
                     trusted_reviewers: dict | None = None) -> dict:
    evidence=validate_provenance(metadata,cases)
    dataset_id=evidence["dataset_id"]; split=evidence["split"]; fingerprint=evidence["content_sha256"]
    review=verify_review_attestation(metadata,review_attestation,trusted_reviewers or {})
    def persist_review(connection):
        if not review["verified"]: return
        reviewer=review["reviewer_id"]
        key_bytes=base64.b64decode((trusted_reviewers or {})[reviewer],validate=True)
        receipt_json=json.dumps(review_attestation,sort_keys=True,separators=(",",":"))
        key_hash=hashlib.sha256(key_bytes).hexdigest()
        existing=connection.execute("SELECT receipt_json,reviewer_public_key_sha256 FROM reviewer_attestations WHERE dataset_id=?",(dataset_id,)).fetchone()
        if existing and existing!=(receipt_json,key_hash): raise ValueError("conflicting reviewer attestation already recorded")
        if not existing:
            connection.execute("INSERT INTO reviewer_attestations(dataset_id,reviewer_id,receipt_json,reviewer_public_key_sha256) VALUES(?,?,?,?)",(dataset_id,reviewer,receipt_json,key_hash))
    evidence["independence_verified"]=review["verified"]
    evidence["review_attestation"]=review
    if split not in {"train","validation","test","held_out"}: raise ValueError("unsupported split")
    con=sqlite3.connect(str(db_path),timeout=10,isolation_level=None)
    try:
        con.execute("PRAGMA foreign_keys=ON"); con.execute("PRAGMA journal_mode=WAL"); con.executescript(SCHEMA); con.execute("BEGIN IMMEDIATE")
        by_id=con.execute("SELECT split,content_sha256 FROM benchmark_datasets WHERE dataset_id=?",(dataset_id,)).fetchone()
        if by_id:
            if by_id!=(split,fingerprint): raise ValueError("dataset_id already registered with different split or content")
            persist_review(con); con.execute("COMMIT")
            return {**evidence,"registered":True,"idempotent":True,"independence_verified":review["verified"],"stage_promotion":False}
        conflicts=con.execute("SELECT dataset_id,split FROM benchmark_datasets WHERE content_sha256=? AND split<>?",(fingerprint,split)).fetchall()
        if conflicts: raise ValueError("identical dataset content already registered in another split")
        con.execute("INSERT INTO benchmark_datasets(dataset_id,split,content_sha256,case_count,provenance_integrity_verified) VALUES(?,?,?,?,1)",(dataset_id,split,fingerprint,len(cases)))
        persist_review(con); con.execute("COMMIT")
        return {**evidence,"registered":True,"idempotent":False,"independence_verified":review["verified"],"stage_promotion":False}
    except Exception:
        if con.in_transaction: con.execute("ROLLBACK")
        raise
    finally: con.close()
