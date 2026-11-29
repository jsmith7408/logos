import copy
import pytest
from logos_stage2.autodiff082 import Tape
from logos_stage2.distill090 import objective,step
from logos_stage2.transformer084 import cross_entropy
from logos_stage2.stacked087 import initialize
from logos_stage2.optimizer086 import initialize_state

def test_frozen_teacher_and_zero_kl():
    a=Tape().tensor([[1,2,3]]); b=Tape().tensor([[1,2,3]])
    loss=objective(a,b,[0],alpha=1); g=loss.backward()
    assert loss.data==(0.,) and g[a]==(0.,0.,0.) and b not in g

def test_hard_loss_equivalence():
    a=Tape().tensor([[1,2,3],[2,0,1]]); b=Tape().tensor([[3,2,1],[0,1,2]])
    x=objective(a,b,[0,2],alpha=0); y=cross_entropy(a,[0,2])
    assert x.data==pytest.approx(y.data) and x.backward()[a]==pytest.approx(y.backward()[a])

def test_finite_difference():
    vals=[.1,-.2,.3,.4,-.1,.7]; b=Tape().tensor([[1.,0.,-.5],[.3,.7,-1.]])
    def f():
        a=Tape().tensor([vals[:3],vals[3:]]); l=objective(a,b,[2,0],alpha=.8,temperature=2.)
        return l.data[0],l.backward()[a]
    _,g=f()
    for j,v in enumerate(vals):
        vals[j]=v+1e-6; hi,_=f(); vals[j]=v-1e-6; lo,_=f(); vals[j]=v
        assert g[j]==pytest.approx((hi-lo)/2e-6,abs=1e-8)

@pytest.mark.parametrize('kw',[{'alpha':-1},{'alpha':1.1},{'alpha':True},{'temperature':0},{'temperature':float('inf')}])
def test_invalid(kw):
    a=Tape().tensor([[0,1]])
    with pytest.raises(ValueError): objective(a,a,[0],**kw)

def test_shapes_and_budget():
    a=Tape().tensor([[0,1]]); b=Tape().tensor([[1]])
    with pytest.raises(ValueError): objective(a,b,[0])
    with pytest.raises(ValueError): objective(a,a,[2])
    a=Tape(3).tensor([[0,1]])
    with pytest.raises(ValueError,match='budget'): objective(a,a,[0])

def test_teacher_unchanged():
    c=dict(vocab=8,width=4,heads=2,hidden=6,depth=1); p=initialize(c); teacher=initialize(c,seed=9001); old=copy.deepcopy(teacher); s=initialize_state(p)
    q,z,loss,n=step(c,p,s,c,teacher,[1,2],[2,3]); assert q!=p and z['t']==1 and teacher==old and loss>0
