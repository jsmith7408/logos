import random
from fractions import Fraction
from itertools import product
import pytest
from logos_stage2 import dispatch
from logos_stage2.joint075 import request
from logos_stage2.semantic054 import fingerprint
from history075.probability074 import infer


def test_fixed():
    r=request(['a','b'],[6,2,1,3],{'a':True},{'b':True})
    assert dispatch(r)['value']=='3/5'
    assert fingerprint(r)==fingerprint({'operation':'probability','input':{'weights':['1/2','1/6','1/12','1/4'],'event':[2,3],'given':[1,3]}})


def test_reference_comparison():
    rng=random.Random(7501)
    variables=['a','b','c']; states=list(product((False,True),repeat=3))
    for _ in range(40):
        weights=[rng.randint(1,20) for _ in states]
        q={rng.choice(variables):rng.choice([False,True])}
        e={rng.choice(variables):rng.choice([False,True])}
        ref=infer(variables,dict(zip(states,weights)),q,e)
        assert dispatch(request(variables,weights,q,e))['value']==str(ref['probability'])


def test_zero_evidence():
    assert dispatch(request(['a'],[1,0],{}, {'a':True}))['status']=='abstain'

@pytest.mark.parametrize('v,w,q,e', [(['a','a'],[1,2,3,4],{},{}), (['a'],[1],{},{}), (['a'],[-1,2],{},{}), (['a'],[0,0],{},{}), (['a'],[1,1],{'b':True},{}), (['a'],[1,1],{'a':1},{}), (list('abcdefghi'),[1],{},{}), (['a'],[1.0,2],{}, {})])
def test_invalid(v,w,q,e):
    with pytest.raises(ValueError): request(v,w,q,e)
