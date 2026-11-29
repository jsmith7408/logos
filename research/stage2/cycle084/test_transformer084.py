import math
import pytest
from logos_stage2.autodiff082 import Tape
from logos_stage2.transformer084 import concat,norm,cross_entropy,initialize,forward,step,generate


def test_concat_shared_gradient():
    t=Tape(); x=t.tensor([[1,2],[3,4]]); y=concat([x,x]); assert y.data==(1.,2.,1.,2.,3.,4.,3.,4.)
    assert y.mse(t.tensor([[0]*4]*2)).backward()[x]==pytest.approx((.5,1,1.5,2))


def test_norm_gradients():
    vs=[[.2,-.3,.8,.1,.7,-.4],[1.1,.8,.9],[.1,.2,.3]]
    def calc():
        t=Tape(); x=t.tensor([vs[0][:3],vs[0][3:]]); g=t.tensor([vs[1]]); b=t.tensor([vs[2]])
        l=norm(x,g,b).mse(t.tensor([[.3,-.1,.7],[.2,.5,-.2]])); grads=l.backward()
        return l.data[0],[grads[x],grads[g],grads[b]]
    _,gs=calc()
    for i,row in enumerate(vs):
        for j,v in enumerate(row):
            row[j]=v+1e-6; a,_=calc(); row[j]=v-1e-6; b,_=calc(); row[j]=v
            assert gs[i][j]==pytest.approx((a-b)/2e-6,abs=1e-7)


def test_cross_entropy_stability_and_gradient():
    t=Tape(); x=t.tensor([[10000,9999,-10000],[1,2,3]])
    l=cross_entropy(x,[0,2]); assert math.isfinite(l.data[0]); g=l.backward()[x]
    assert sum(g[:3])==pytest.approx(0,abs=1e-12) and sum(g[3:])==pytest.approx(0,abs=1e-12)
    assert g[0]==pytest.approx((1/(1+math.exp(-1))-1)/2)


def test_cross_entropy_finite_difference():
    values=[.1,.2,-.3,.4,.5,-.1]
    def calc():
        t=Tape(); x=t.tensor([values[:3],values[3:]]); l=cross_entropy(x,[0,2]); return l.data[0],l.backward()[x]
    _,g=calc()
    for i,v in enumerate(values):
        values[i]=v+1e-6; a,_=calc(); values[i]=v-1e-6; b,_=calc(); values[i]=v
        assert g[i]==pytest.approx((a-b)/2e-6,abs=1e-8)


def test_causal_no_future_leakage():
    p=initialize(); a,_=forward(p,[6,1,2,3]); b,_=forward(p,[6,1,5,0]); c,_=forward(p,[6,1]);
    assert a.data[:16]==b.data[:16]==c.data


def test_update_and_loss_decrease():
    p=initialize(); q=[6,1,2]; y=[1,2,3]; initial=cross_entropy(forward(p,q)[0],y).data[0]; original=p
    for _ in range(35): p,_=step(p,q,y)
    assert p!=original and cross_entropy(forward(p,q)[0],y).data[0]<initial


def test_generation_and_budget():
    p=initialize(); out=generate(p,[6,1],3); assert out[:2]==[6,1] and len(out)==5 and all(0<=x<8 for x in out)
    assert generate(p,[6,1],3)==out
    with pytest.raises(ValueError,match='budget'): generate(p,[6,1],3,budget=20)


@pytest.mark.parametrize('ids',[[],[True],[8],[-1]])
def test_invalid_tokens(ids):
    with pytest.raises(ValueError): forward(initialize(),ids)


@pytest.mark.parametrize('targets',[[],[True],[3]])
def test_invalid_targets(targets):
    with pytest.raises(ValueError): cross_entropy(Tape().tensor([[0,1,2]]),targets)


def test_configuration():
    with pytest.raises(ValueError): initialize(width=7,heads=2)
