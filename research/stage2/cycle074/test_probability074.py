from fractions import Fraction as F
import pytest
from probability074 import infer
V=['a','b']; W={(False,False):6,(False,True):2,(True,False):1,(True,True):3}
def test_marginal(): assert infer(V,W,{'a':True})['probability']==F(1,3)
def test_bayes(): assert infer(V,W,{'a':True},{'b':True})['probability']==F(3,5)
def test_evidence(): assert infer(V,W,{}, {'b':True})['evidence_probability']==F(5,12)
def test_conflict(): assert infer(V,W,{'a':True},{'a':False})['probability']==0
def test_impossible(): assert infer(['a'],{(False,):1,(True,):0},{},{'a':True})['status']=='undefined'
def test_budget(): assert infer(V,W,{},max_states=3)['status']=='abstain'
def test_order(): assert infer(V,W,{})==infer(V,dict(reversed(list(W.items()))),{})
@pytest.mark.parametrize('w',[{}, {**W,(True,True):-1},{**W,(True,True):0.5},dict.fromkeys(W,0)])
def test_bad_weights(w):
    with pytest.raises(ValueError): infer(V,w,{})
def test_bad_query():
    with pytest.raises(ValueError): infer(V,W,{'c':True})
def test_large_weight(): assert infer(V,{**W,(True,True):2**256},{})['status']=='abstain'
