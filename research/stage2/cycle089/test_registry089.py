import copy, sqlite3
import pytest
from logos_stage2.registry089 import Registry, decide, validate_model
from logos_stage2.stacked087 import initialize


def model():
    c=dict(vocab=256,width=2,heads=1,hidden=2,depth=1)
    p=initialize(c); p['out']=[[0.]*256 for _ in range(2)]
    return dict(config=c,weights=p,merges=[],position_period=2)


def setup(path):
    r=Registry(path); m=model(); a,n=r.bootstrap(m,{'old':'aaaa','target':'aaaa'},['old'],'target'); return r,m,a,n


def test_reject_and_integrity(tmp_path):
    r,m,a,n=setup(tmp_path/'db'); result=r.propose(m,a,n)
    assert not result['admit'] and r.active()==(a,n,m)
    assert [x['action'] for x in r.audit()]==['bootstrap','reject']
    with pytest.raises(ValueError,match='already'): r.bootstrap(m,{'old':'aa','target':'aa'},['old'],'target')
    with sqlite3.connect(r.path) as db: db.execute('UPDATE models SET body=?',(b'{}',))
    with pytest.raises(ValueError,match='integrity'): r.active()


def test_admit_and_rollback(tmp_path):
    r,m,a,n=setup(tmp_path/'db'); p=copy.deepcopy(m)
    # Make a positive logit for token a in every row via final layer norm bias.
    p['weights']['0.g2']=[[0.,0.]]; p['weights']['0.beta2']=[[1.,1.]]; p['weights']['out'][0][97]=4.
    result=r.propose(p,a,n); assert result['admit'] and result['revision']==1
    b,rev,q=r.active(); assert q==p and b!=a
    with pytest.raises(ValueError,match='stale'): r.propose(m,a,n)
    assert r.rollback(b,rev)==(a,2) and r.active()==(a,2,m)
    with pytest.raises(ValueError,match='stale'): r.propose(p,a,n)
    with pytest.raises(ValueError,match='no rollback'): r.rollback(a,2)
    assert [x['action'] for x in r.audit()]==['bootstrap','admit','rollback']


def test_failed_audit_is_atomic(tmp_path,monkeypatch):
    r,m,a,n=setup(tmp_path/'db'); p=copy.deepcopy(m)
    p['weights']['0.g2']=[[0.,0.]]; p['weights']['0.beta2']=[[1.,1.]]; p['weights']['out'][0][97]=4.
    def fail(*args): raise RuntimeError('injected failure')
    monkeypatch.setattr(r,'_audit',fail)
    with pytest.raises(RuntimeError): r.propose(p,a,n)
    assert r.active()==(a,n,m) and len(r.audit())==1


def test_per_item_retention():
    old={'old':dict(hits=[True]*4+[False]*4,nll=2),'target':dict(nll=2)}
    new={'old':dict(hits=[False]*4+[True]*4,nll=2),'target':dict(nll=1)}
    result=decide(old,new,['old'],'target'); assert not result['admit'] and result['lost']=={'old':4}


def test_bad_model():
    m=model(); m['weights']['out'][0][0]=float('nan')
    with pytest.raises(ValueError): validate_model(m)


def test_policy_tamper(tmp_path):
    r,m,a,n=setup(tmp_path/'db')
    with sqlite3.connect(r.path) as db: db.execute('UPDATE state SET policy=?',(b'{}',))
    with pytest.raises(ValueError,match='policy integrity'): r.active()
