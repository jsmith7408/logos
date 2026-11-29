import math
import pytest
from logos_stage2.stacked087 import initialize,forward,step,parameter_count
from logos_stage2.expand088 import expand
from logos_stage2.optimizer086 import initialize_state
C=dict(vocab=8,width=8,heads=2,hidden=12,depth=1)
@pytest.mark.parametrize('factor,extra',[(1,0),(1,4),(2,0),(3,5),(4,16)])
def test_preservation(factor,extra):
    p=initialize(C); c,q,period=expand(C,p,factor,extra)
    assert parameter_count(c)==sum(len(a)*len(a[0]) for a in q.values())
    for ids in ([1],[1,2,3],[7,0,7,1,2]):
        a=forward(C,p,ids)[0].data; b=forward(c,q,ids,position_period=period)[0].data
        assert a==pytest.approx(b,abs=1e-12)
    assert q==expand(C,p,factor,extra)[1]

def test_train_new_capacity():
    p=initialize(C); c,q,period=expand(C,p,2,4)
    r,s,loss,_=step(c,q,initialize_state(q),[1,2,3],[2,3,4],position_period=period)
    assert s['t']==1 and math.isfinite(loss)
    assert r['0.ff2'][-4:]!=q['0.ff2'][-4:]
    assert r!=q

def test_position_period_required():
    p=initialize(C); c,q,period=expand(C,p,2)
    a=forward(c,q,[1,2,3],position_period=period)[0].data
    assert a!=forward(c,q,[1,2,3])[0].data
    with pytest.raises(ValueError,match='period'): forward(c,q,[1],position_period=3)

@pytest.mark.parametrize('factor,extra',[(0,0),(True,0),(2,-1)])
def test_invalid(factor,extra):
    with pytest.raises(ValueError): expand(C,initialize(C),factor,extra)

def test_budget_and_bad_shape():
    p=initialize(C)
    with pytest.raises(ValueError,match='budget'): expand(C,p,4,budget=100)
    p['out']=[[1]]
    with pytest.raises(ValueError,match='shape'): expand(C,p)
