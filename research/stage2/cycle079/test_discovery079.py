import random
from fractions import Fraction as F
import pytest
from logos_stage2 import dispatch
from logos_stage2.discovery079 import candidates
from logos_stage2.stage2_unified032 import number
from logos_stage2.contract038 import valid
from logos_stage2.acceptance064 import assess


def req(xs):
    return {'operation':'discover','input':{'observations':xs}}


@pytest.mark.parametrize('xs,expected', [([4]*6,'4'), ([2,5,8,11,14,17],'20'), ([0,1,4,9,16,25],'36'), ([3,1]*3,'3'), ([2,5,1]*3,'2'), ([1,3,2,7]*2,'1'), (['1/3','2/3','1','4/3','5/3','2'],'7/3')])
def test_predictions(xs,expected):
    out=dispatch(req(xs))
    assert out=={'status':'solved','value':expected,'confidence':None}
    assert valid(req(xs),out)


@pytest.mark.parametrize('xs', [[],[1],[1,2,3,4],[1,2,4,8,16,32],[1,2,3,4,5,99],[True]*6,[1.5]*6,['1/0']*6,[0]*33,['9'*155]*6])
def test_abstain(xs):
    assert dispatch(req(xs))['status']=='abstain'


def test_ambiguous_survivors():
    models=candidates([1,2,3,4],number)
    assert {m[3] for m in models}=={F(1),F(5)}
    assert dispatch(req([1,2,3,4]))['status']=='abstain'


def test_redundancy():
    assert [m[0] for m in candidates([2]*6,number)]==['constant']


def test_budget_and_composition():
    q=req([0,1,4,9,16,25])
    assert dispatch(q,limit=1)['status']=='abstain'
    out=dispatch({'operation':'compose','input':[q,{'operation':'add','input':[{'$ref':[0,'value']},1]}]})
    assert out['status']=='completed' and out['trace'][-1]['value']=='37'
    assert assess([{'id':'a','request':q,'expected':{'value':'36'}}],[{'id':'a','passed':True}])['domains']['induction']['passed']==1


def test_seeded_unseen_polynomials():
    rng=random.Random(7901)
    for _ in range(30):
        a,b,c=[rng.randint(-9,9) for _ in range(3)]
        oracle=lambda i:a+b*i+c*i*i
        assert dispatch(req([oracle(i) for i in range(6)]))['value']==str(oracle(6))


def test_seeded_unseen_periods():
    rng=random.Random(7902)
    for _ in range(30):
        p=rng.randint(2,4); pattern=[rng.randint(-9,9) for _ in range(p)]
        xs=[pattern[i%p] for i in range(9)]
        assert dispatch(req(xs))['value']==str(pattern[9%p])
