import random
import pytest
from logos_stage2.autodiff082 import Tape
from train_tensor082 import train


def test_matrix_and_row_bias():
    t=Tape(); a=t.tensor([[1,2],[3,4]]); b=t.tensor([[2,0],[1,3]]); c=t.tensor([[1,2]])
    assert a.matmul(b).add(c).data==(5.,8.,11.,14.)


def test_shared_nodes_and_fresh_backward():
    t=Tape(); a=t.tensor([[3]]); loss=a.add(a).mse(t.tensor([[0]]))
    assert loss.backward()[a]==(24.,)
    assert loss.backward()[a]==(24.,)


def test_relu_zero_convention():
    t=Tape(); a=t.tensor([[-1,0,2]]); loss=a.relu().mse(t.tensor([[1,1,1]]))
    assert loss.backward()[a]==pytest.approx((0,0,2/3))


def test_gradient_finite_difference():
    rng=random.Random(8202)
    x=[[rng.uniform(.1,1) for _ in range(3)] for _ in range(2)]
    w=[[rng.uniform(.1,1) for _ in range(2)] for _ in range(3)]
    b=[[.3,.4]]; y=[[.4,.2],[.8,.6]]
    def calc(values):
        t=Tape(); a,c,d,e=[t.tensor(v) for v in values]
        loss=a.matmul(c).add(d).relu().mse(e)
        grads=loss.backward(); return loss.data[0], [grads[p] for p in (a,c,d,e)]
    values=[x,w,b,y]; _,grad=calc(values)
    for k,matrix in enumerate(values):
        for i,row in enumerate(matrix):
            for j,v in enumerate(row):
                eps=1e-6; row[j]=v+eps; plus,_=calc(values); row[j]=v-eps; minus,_=calc(values); row[j]=v
                assert grad[k][i*len(row)+j]==pytest.approx((plus-minus)/(2*eps),abs=2e-8)


def test_iterative_graph():
    t=Tape(100000); a=t.tensor([[1]]); zero=t.tensor([[0]]); out=a
    for _ in range(1500): out=out.add(zero)
    assert out.backward()[a]==(1.,)


def test_budget_and_shape():
    t=Tape(10); a=t.tensor([[1,2],[3,4]])
    with pytest.raises(ValueError,match='budget'): a.matmul(a)
    t=Tape(); a=t.tensor([[1,2]]); b=t.tensor([[1,2]])
    with pytest.raises(ValueError,match='shape'): a.matmul(b)
    with pytest.raises(ValueError,match='same tape'): a.add(Tape().tensor([[1,2]]))
    with pytest.raises(ValueError,match='scalar'): a.backward()


@pytest.mark.parametrize('rows',[[],[[]],[[1],[1,2]],[[True]],[[float('nan')]],[[float('inf')]]])
def test_bad_input(rows):
    with pytest.raises(ValueError): Tape().tensor(rows)


def test_training_reproducible():
    result=train(); assert result==train()
    assert result['correct']==4 and result['final_loss']<1e-6
