import json, sqlite3, base64
from unittest.mock import patch
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from logos_stage2.benchmark050 import evaluate
from logos_stage2.benchmark_cli050 import main
from logos_stage2.provenance067 import canonical_sha256
from logos_stage2.review_attestation069 import canonical_receipt
from test_governed_registration072 import fixture, NOW


def setup(tmp_path):
    m,c,k,r,_ = fixture()
    c=[{'id':'arithmetic','request':{'operation':'add','input':[23,19]},'expected':{'status':'solved','value':'42'}}]
    m['content_sha256']=r['content_sha256']=canonical_sha256(c)
    r['signature']=base64.b64encode(Ed25519PrivateKey.from_private_bytes(bytes(range(32))).sign(canonical_receipt(r))).decode()
    p=tmp_path/'cases.json'; p.write_text(json.dumps({'source':'synthetic fixture','split':'heldout','cases':c}))
    return p,tmp_path/'db',{'metadata':m,'key_records':[k],'receipt':r}


def count(db, table):
    with sqlite3.connect(db) as con:
        if not con.execute('SELECT name FROM sqlite_master WHERE name=?',(table,)).fetchone(): return 0
        return con.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]


def test_native_governed_execution(tmp_path):
    p,db,e=setup(tmp_path)
    out=evaluate(p,db,evidence=e,now=NOW)
    assert out['passed']==1 and out['review_signature_verified'] and out['evaluation_mode']=='governed'
    assert not out['independence_verified'] and not out['stage_promotion']
    assert count(db,'requests')==count(db,'reviewer_attestations')==1
    assert evaluate(p,db,evidence=e,now=NOW)['passed']==1
    assert count(db,'reviewer_attestations')==1


@pytest.mark.parametrize('defect',['revoked','tampered','bad_signature'])
def test_invalid_evidence_rolls_back_all_tables(tmp_path,defect):
    p,db,e=setup(tmp_path)
    if defect=='revoked': e['key_records'][0]['revoked_at']='2026-11-01T00:00:00Z'
    if defect=='tampered':
        data=json.loads(p.read_text()); data['cases'][0]['expected']['value']='99'; p.write_text(json.dumps(data))
    if defect=='bad_signature': e['receipt']['signature']=base64.b64encode(bytes(64)).decode()
    with patch('logos_stage2.benchmark050.dispatch') as dispatch:
        with pytest.raises(ValueError): evaluate(p,db,evidence=e,now=NOW)
        dispatch.assert_not_called()
    for table in ['requests','datasets','semantic054','benchmark_datasets','reviewer_attestations']:
        assert count(db,table)==0


def test_overlap_blocks_governed_receipt(tmp_path):
    p,db,e=setup(tmp_path)
    data=json.loads(p.read_text()); training=tmp_path/'train.json'; data['split']='training'; training.write_text(json.dumps(data))
    evaluate(training,db)
    with patch('logos_stage2.benchmark050.dispatch') as dispatch:
        with pytest.raises(ValueError,match='overlap'): evaluate(p,db,evidence=e,now=NOW)
        dispatch.assert_not_called()
    assert count(db,'requests')==1 and count(db,'reviewer_attestations')==0


def test_internal_mode_does_not_certify(tmp_path):
    p,db,e=setup(tmp_path)
    out=evaluate(p,db)
    assert out['evaluation_mode']=='internal' and not out['review_signature_verified'] and not out['independence_verified']
    assert count(db,'reviewer_attestations')==0


def test_null_cli_evidence_cannot_downgrade(tmp_path):
    p,db,_=setup(tmp_path); evidence=tmp_path/'null.json';evidence.write_text('null')
    with pytest.raises(SystemExit) as ex: main([str(p),'--registry',str(db),'--evidence',str(evidence)])
    assert ex.value.code==2 and not db.exists()
