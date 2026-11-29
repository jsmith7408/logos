import math
import pytest
from logos_stage2.autodiff082 import Tape
from logos_stage2.attention083 import embedding, transpose, scale, softmax, attention, projected_attention


def test_embedding_repeat_gradient_and_snapshot():
    t=Tape(); e=t.tensor([[1,2],[3,4]]); ids=[0,0,1]; x=embedding(e,ids); ids[0]=1
    loss=x.mse(t.tensor([[0,0]]*3))
    assert loss.backward()[e]==pytest.approx((2/3,4/3,1,4/3))

@pytest.mark.parametrize('ids',[[],[True],[-1],[2],(0,)])
def test_invalid_ids(ids):
    with pytest.raises(ValueError): embedding(Tape().tensor([[1],[2]]),ids)


def test_stable_masked_softmax():
    t=Tape(); x=t.tensor([[10000,9999,-10000],[1,2,3]])
    p=softmax(x,[True,True,False,False,True,False])
    assert p.data==pytest.approx((1/(1+math.exp(-1)),1/(1+math.exp(1)),0,0,1,0))
    loss=p.mse(t.tensor([[0,1,2],[1,0,1]])); g=loss.backward()[x]
    assert g[2:]==(0.,0.,0.,0.) and sum(g[:3])==pytest.approx(0,abs=1e-15)

@pytest.mark.parametrize('mask',[[False,False],[True],[1,0]])
def test_invalid_mask(mask):
    with pytest.raises(ValueError): softmax(Tape().tensor([[1,2]]),mask)


def test_projection_and_causal_mask():
    t=Tape(); x=t.tensor([[1,0],[0,1]]); eye=t.tensor([[1,0],[0,1]])
    out,w=projected_attention(x,x,eye,eye,eye,[True,False,True,True])
    assert out.data[:2]==(1.,0.) and w.data[1]==0
    assert sum(w.data[2:])==pytest.approx(1)


def test_numerical_gradients():
    vals=[[.1,.3,.2,.4], [.5,-.2,.3,.1,-.1,.7], [1.,-.4,.5]]
    def calc(vs):
        t=Tape(); q=t.tensor([vs[0][:2],vs[0][2:]]); k=t.tensor([vs[1][i:i+2] for i in range(0,6,2)]); v=t.tensor([[x] for x in vs[2]])
        out,_=attention(q,k,v,[True,False,True,True,True,True]); loss=out.mse(t.tensor([[.2],[-.3]])); g=loss.backward()
        return loss.data[0],[g[q],g[k],g[v]]
    _,gs=calc(vals)
    for i,row in enumerate(vals):
        for j,z in enumerate(row):
            row[j]=z+1e-6; a,_=calc(vals); row[j]=z-1e-6; b,_=calc(vals); row[j]=z
            assert gs[i][j]==pytest.approx((a-b)/2e-6,abs=1e-8)


def test_cross_tape_and_shape():
    t=Tape(); x=t.tensor([[1,2]])
    with pytest.raises(ValueError): attention(x,Tape().tensor([[1,2]]),x)
    with pytest.raises(ValueError): attention(x,t.tensor([[1]]),x)


def test_resource_budget():
    t=Tape(10); x=t.tensor([[1,2]])
    with pytest.raises(ValueError,match='budget'): attention(x,x,x)


def test_variable_length_128():
    t=Tape(100000); q=t.tensor([[1,0]]); k=t.tensor([[1,0]]*128); v=t.tensor([[i] for i in range(128)])
    out,w=attention(q,k,v)
    assert out.data==pytest.approx((63.5,)) and len(w.data)==128


def test_transpose_and_scale():
    t=Tape(); x=t.tensor([[1,2,3],[4,5,6]]); y=scale(transpose(x),2)
    assert y.data==(2.,8.,4.,10.,6.,12.)
    g=y.mse(t.tensor([[0,0]]*3)).backward()[x]
    assert g==pytest.approx(tuple(8*i/6 for i in range(1,7)))
