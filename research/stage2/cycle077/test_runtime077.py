from fractions import Fraction as F
import pytest
from runtime077 import run

def test_exact(): assert run('arithmetic',dict(a=1,b=3,op='div'))['value']==F(1,3)
def test_zero(): assert run('arithmetic',dict(a=1,b=0,op='div'))['status']=='undefined'
def test_float():
    with pytest.raises(ValueError): run('arithmetic',dict(a=1.0,b=2,op='add'))
def test_bound(): assert run('arithmetic',dict(a=2**256,b=1,op='add'))['status']=='abstain'
def test_prop(): assert run('propositional',dict(clauses=[[1],[-1,2]],query=2))['status']=='entailed'
def test_pred(): assert run('predicate',dict(domain=['a'],facts=[('p','a')],rules=[],query=('p','a')))['status']=='entailed'
def test_probability(): assert run('probability',dict(variables=['x'],weights={(False,):1,(True,):2},query={'x':True}))['probability']==F(2,3)
def test_causal(): assert run('causal',dict(nodes={'x':((),{():F(1,3)})},query={'x':True}))['probability']==F(1,3)
def test_induction(): assert run('induction',dict(priors={'a':1},likelihoods={'a':1},observations=[True]))['posterior']=={'a':1}
def test_unknown(): assert run('external',{})['status']=='abstain'
def test_cap():
    with pytest.raises(ValueError): run('propositional',dict(clauses=[],query=1,max_atoms=16))
def test_composition():
    p=run('probability',dict(variables=['x'],weights={(False,):1,(True,):2},query={'x':True}))['probability']
    assert run('arithmetic',dict(a=p,b=3,op='mul'))['value']==2
