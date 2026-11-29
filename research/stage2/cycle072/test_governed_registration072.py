import base64
import sqlite3
from datetime import datetime, timezone
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from logos_stage2.provenance067 import canonical_sha256
from logos_stage2.review_attestation069 import canonical_receipt, SCOPE
from logos_stage2.governed_registration072 import authorize_and_register
from logos_stage2.heldout_gate068 import register_dataset

NOW = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)


def fixture():
    private = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    cases = [{'id': 'x', 'request': {'op': 'add', 'a': 2, 'b': 3}, 'expected': {'value': 5}}]
    m = dict(dataset_id='fixture', title='Synthetic fixture', source_url='https://example.org/data', publisher='fixture', authors=['fixture'], license='fixture', published_at='2025-01-01T00:00:00Z', acquired_at='2026-02-01T00:00:00Z', split='held_out', case_count=1, content_sha256=canonical_sha256(cases), answer_key_source='fixture', preparation_by='fixture')
    k = dict(reviewer_id='r', public_key_b64=base64.b64encode(public).decode(), scopes=[SCOPE], valid_from='2026-01-01T00:00:00Z', valid_until='2027-01-01T00:00:00Z', revoked_at=None)
    r = dict(reviewer_id='r', dataset_id=m['dataset_id'], content_sha256=m['content_sha256'], scope=SCOPE, reviewed_at='2026-11-01T00:00:00Z')
    def sign():
        r['signature'] = base64.b64encode(private.sign(canonical_receipt(r))).decode()
    sign()
    return m, cases, k, r, sign


def test_verified_receipt_persisted_not_independence(tmp_path):
    m,c,k,r,_ = fixture(); db = tmp_path/'registry.db'
    out = authorize_and_register(m,c,[k],r,db,now=NOW)
    assert out['registered'] and out['review_signature_verified'] and not out['independence_verified']
    assert not out['stage_promotion']
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT COUNT(*) FROM reviewer_attestations').fetchone() == (1,)
    assert authorize_and_register(m,c,[k],r,db,now=NOW)['idempotent']


def test_tampered_cases_rejected(tmp_path):
    m,c,k,r,_ = fixture(); c[0]['expected']['value'] = 99
    with pytest.raises(ValueError, match='SHA-256 mismatch'):
        authorize_and_register(m,c,[k],r,tmp_path/'db',now=NOW)
    assert not (tmp_path/'db').exists()


@pytest.mark.parametrize('field,value', [('revoked_at','2026-11-02T00:00:00Z'), ('valid_from','2026-11-15T00:00:00Z'), ('valid_until','2026-11-29T12:00:00Z'), ('scopes',['metadata']), ('valid_from',123)])
def test_invalid_key_rejected(tmp_path,field,value):
    m,c,k,r,_ = fixture(); k[field] = value
    assert not authorize_and_register(m,c,[k],r,tmp_path/'db',now=NOW)['registered']
    assert not (tmp_path/'db').exists()


@pytest.mark.parametrize('reviewed', ['2026-12-01T00:00:00Z','2026-01-01T00:00:00Z',123])
def test_invalid_review_time_rejected(tmp_path,reviewed):
    m,c,k,r,sign = fixture(); r['reviewed_at'] = reviewed; sign()
    assert not authorize_and_register(m,c,[k],r,tmp_path/'db',now=NOW)['registered']


def test_duplicate_key_rejected(tmp_path):
    m,c,k,r,_ = fixture()
    assert not authorize_and_register(m,c,[k,k],r,tmp_path/'db',now=NOW)['registered']


def test_existing_training_registration_blocks_heldout(tmp_path):
    m,c,k,r,_ = fixture(); db = tmp_path/'db'
    register_dataset(db, {**m,'dataset_id':'train','split':'train'}, c)
    with pytest.raises(ValueError,match='another split'):
        authorize_and_register(m,c,[k],r,db,now=NOW)
    with sqlite3.connect(db) as con:
        assert con.execute('SELECT COUNT(*) FROM benchmark_datasets').fetchone() == (1,)
        assert con.execute('SELECT COUNT(*) FROM reviewer_attestations').fetchone() == (0,)
