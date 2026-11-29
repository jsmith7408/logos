import math,random,copy
import pytest
from logos_stage2.autodiff082 import Tape
from logos_stage2.replay091 import combine,token_loss,margin,choose,step
from logos_stage2.stacked087 import initialize,forward

C=dict(vocab=8,width=4,heads=2,hidden=6,depth=1)

def test_conflict_projection():
    a={'w':[-3.,4.]}; b={'w':[1.,0.]}
    p,info=combine(a,b); q,base=combine(a,b,project=False)
    assert p['w']==(.5,4.) and q['w']==(-2.5,4.)
    assert info['conflict'] and info['projected'] and info['alignment']==.5
    assert base['alignment']==-2.5

@pytest.mark.parametrize('a,b',[([1,2],[0,0]),([1,2],[2,1]),([-1,0],[1,0])])
def test_no_negative_alignment(a,b):
    _,info=combine({'w':a},{'w':b}); assert info['alignment']>=0

def test_seeded_projection():
    rng=random.Random(9102)
    for _ in range(100):
        a=[rng.uniform(-10,10) for _ in range(10)]; b=[rng.uniform(-10,10) for _ in range(10)]
        out,info=combine({'w':a[:5],'z':a[5:]},{'w':b[:5],'z':b[5:]},replay_weight=0)
        assert sum(x*y for x,y in zip(out['w']+out['z'],b))>=-1e-10
        assert info['projected']==(sum(x*y for x,y in zip(a,b))<0)

@pytest.mark.parametrize('a,b,kw',[({}, {}, {}),({'w':[1]},{'z':[1]},{}),({'w':[1]},{'w':[1,2]},{}),({'w':[float('nan')]},{'w':[1]},{}),({'w':[1]},{'w':[1]},{'replay_weight':-1}),({'w':[1]},{'w':[1]},{'project':1})])
def test_invalid_gradients(a,b,kw):
    with pytest.raises(ValueError): combine(a,b,**kw)

def test_token_gradient():
    vals=[.2,-.3,.7,.4,.5,-.6]
    def f():
        t=Tape(); x=t.tensor([vals[:3],vals[3:]]); loss=token_loss(x,1,2); return loss.data[0],loss.backward()[x]
    _,g=f(); assert g[:3]==(0.,0.,0.)
    for i,v in enumerate(vals):
        vals[i]=v+1e-6; a,_=f(); vals[i]=v-1e-6; b,_=f(); vals[i]=v
        assert g[i]==pytest.approx((a-b)/2e-6,abs=1e-8)

def test_margin_selection():
    p=initialize(C); pool=[([1,2],0,3),([2,3],1,4),([3,4],1,2)]
    ms=[margin(forward(C,p,x)[0],i,t) for x,i,t in pool]
    idx,m,left=choose(C,p,pool); assert idx==ms.index(min(ms)) and m==min(ms) and left<4000000
    with pytest.raises(ValueError): choose(C,p,[])
    with pytest.raises(ValueError,match='budget'): choose(C,p,pool,budget=1)

@pytest.mark.parametrize('row,target',[(-1,0),(2,0),(0,8),(True,0)])
def test_bad_index(row,target):
    x=Tape().tensor([[0]*8,[0]*8])
    with pytest.raises(ValueError): token_loss(x,row,target)
    with pytest.raises(ValueError): margin(x,row,target)

def test_step_pure_deterministic_budget():
    p=initialize(C); before=copy.deepcopy(p); args=(C,p,[1,2],[2,3],([3,4],1,5))
    q,info=step(*args); assert q!=p==before and info['alignment']>=-1e-10
    assert step(*args)==(q,info)
    with pytest.raises(ValueError,match='budget'): step(*args,budget=1)
    with pytest.raises(ValueError): step(*args,lr=float('nan'))
    assert p==before
