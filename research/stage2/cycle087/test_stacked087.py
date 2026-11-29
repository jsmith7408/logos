import copy, math
import pytest
from logos_stage2.stacked087 import initialize, parameter_count, forward, step, learning_rate, retention_gate
from logos_stage2.transformer084 import initialize as legacy_init, forward as legacy_forward, cross_entropy
from logos_stage2.optimizer086 import initialize_state

C=dict(vocab=8,width=4,heads=2,hidden=6,depth=2)
def test_parameter_count():
    c=dict(vocab=288,width=32,heads=4,hidden=64,depth=3)
    p=initialize(c); assert parameter_count(c)==43680==sum(len(a)*len(a[0]) for a in p.values())
    assert p==initialize(c)

def test_legacy_equivalence():
    c={**C,'depth':1}; p=legacy_init(vocab=8,width=4,heads=2,hidden=6)
    q={k if k in ('emb','out') else '0.'+k:v for k,v in p.items()}
    assert forward(c,q,[1,2,3])[0].data==legacy_forward(p,[1,2,3])[0].data

def test_causal_and_deep_gradient():
    p=initialize(C); a,nodes=forward(C,p,[1,2,3]); b,_=forward(C,p,[1,2,4]); c,_=forward(C,p,[1,2]); assert a.data[:16]==b.data[:16]==c.data
    loss=cross_entropy(a,[2,3,4]); g=loss.backward(); assert set(nodes.values())<=set(g)
    for key in ('0.q0','1.ff1','out'):
        v=p[key][0][0]; eps=1e-6
        p[key][0][0]=v+eps; hi=cross_entropy(forward(C,p,[1,2,3])[0],[2,3,4]).data[0]
        p[key][0][0]=v-eps; lo=cross_entropy(forward(C,p,[1,2,3])[0],[2,3,4]).data[0]; p[key][0][0]=v
        assert g[nodes[key]][0]==pytest.approx((hi-lo)/(2*eps),abs=2e-7)

def test_step_updates_and_budget():
    p=initialize(C); s=initialize_state(p); before=copy.deepcopy(p)
    q,z,loss,n=step(C,p,s,[1,2],[2,3]); assert q!=p==before and z['t']==1 and math.isfinite(loss) and n>0
    with pytest.raises(ValueError,match='budget'): step(C,p,s,[1,2],[2,3],budget=10)
    assert p==before and s['t']==0

@pytest.mark.parametrize('c',[{**C,'depth':0},{**C,'heads':3},{**C,'width':True},{**C,'other':1}])
def test_bad_config(c):
    with pytest.raises(ValueError): initialize(c)

def test_parameter_budget_and_shape():
    with pytest.raises(ValueError,match='budget'): initialize(C,budget=2)
    p=initialize(C); p['out']=[[0]]
    with pytest.raises(ValueError,match='shape'): forward(C,p,[1])

def test_schedule():
    r=[learning_rate(i,10) for i in range(10)]; assert r[0]==pytest.approx(.003) and r[-1]==pytest.approx(.0006) and r==sorted(r,reverse=True)
    with pytest.raises(ValueError): learning_rate(10,10)

def metric(nll,correct,tokens=10): return dict(nll=nll,correct=correct,tokens=tokens)
def test_retention_gate():
    b={'old':metric(2,8),'new':metric(3,4)}
    assert retention_gate(b,{'old':metric(2,8),'new':metric(2,5)},protected=['old'],target='new')['admit']
    r=retention_gate(b,{'old':metric(2.2,2),'new':metric(2,5)},protected=['old'],target='new'); assert not r['admit'] and len(r['reasons'])==2
    assert not retention_gate(b,b,protected=['old'],target='new')['admit']
    with pytest.raises(ValueError): retention_gate(b,{'old':metric(float('nan'),8),'new':metric(2,5)},protected=['old'],target='new')
    with pytest.raises(ValueError): retention_gate(b,{'old':metric(2,8,11),'new':metric(2,5)},protected=['old'],target='new')
