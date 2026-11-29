import itertools
import random
from fractions import Fraction as F
import pytest
from logos_stage2 import dispatch
from logos_stage2.contract038 import valid
from logos_stage2.acceptance064 import assess


def h(prior, predictions, query):
    return dict(prior=prior, predictions=predictions, query=query)


def req(obs, hypotheses, noise='0'):
    return {'operation':'induce','input':dict(observations=obs,hypotheses=hypotheses,noise=noise)}


def value(q):
    out=dispatch(q)
    assert out['status']=='solved' and out['confidence'] is None, out
    return F(out['value'])


def test_counterexample_elimination():
    assert value(req([True],[h(1,[True],True),h(100,[False],False)]))==1


def test_noise_retains_alternative():
    assert value(req([True],[h(1,[True],True),h(1,[False],False)],'1/4'))==F(3,4)


def test_prior_only():
    assert value(req([],[h(3,[],True),h(2,[],False)]))==F(3,5)


def test_zero_mass():
    assert dispatch(req([True],[h(1,[False],True)]))['status']=='abstain'


def test_ambiguous_models():
    assert value(req([True],[h(1,[True],True),h(1,[True],False)]))==F(1,2)


def test_order_and_scale():
    a=[h(1,[True],True),h(3,[False],False)]
    b=[{**x,'prior':x['prior']*5} for x in reversed(a)]
    assert value(req([True],a,'1/4'))==value(req([True],b,'1/4'))


@pytest.mark.parametrize('obs,hs,noise', [([1],[h(1,[True],True)],0), ([],[],0), ([],[h(-1,[],True)],0), ([],[h(0,[],True)],0), ([True],[h(1,[],True)],0), ([],[h(1,[],1)],0), ([],[h(1,[],True)],'1/2'), ([],[h(1,[],True)],'-1/4'), ([],[h(1,[],True)]*17,0), ([True]*33,[h(1,[True]*33,True)],0), ([],[h(1,[],True)],0.1), ([True]*32,[h(1,[True]*32,True)],'1/'+str(2**100))])
def test_invalid(obs,hs,noise):
    assert dispatch(req(obs,hs,noise))['status']=='abstain'


def test_budget_and_contract():
    q=req([],[h(1,[],True)])
    assert dispatch(q,limit=1)['status']=='abstain'
    assert not valid(q,{'status':'solved','confidence':None,'value':'2'})
    assert valid(q,{'status':'solved','confidence':None,'value':'1'})


def test_native_composition():
    q=req([],[h(3,[],True),h(1,[],False)])
    out=dispatch({'operation':'compose','input':[q,{'operation':'multiply','input':[{'$ref':[0,'value']},4]}]})
    assert out['status']=='completed' and out['trace'][-1]['value']=='3'


def test_seeded_oracle():
    rng=random.Random(7801)
    # Independent integer likelihood calculation for noise 1/4: common 4**n cancels.
    for _ in range(60):
        obs=[rng.choice([True,False]) for _ in range(rng.randrange(7))]
        hs=[h(rng.randint(1,9),[rng.choice([True,False]) for _ in obs],rng.choice([True,False])) for _ in range(rng.randint(1,6))]
        weights=[x['prior']*3**sum(a==b for a,b in zip(obs,x['predictions'])) for x in hs]
        expected=F(sum(w for w,x in zip(weights,hs) if x['query']),sum(weights))
        assert value(req(obs,hs,'1/4'))==expected


def test_acceptance_new_domain_and_invalid_result():
    q=req([],[h(1,[],True)])
    cases=[dict(id='a',request=q,expected={'value':'1'})]
    assert assess(cases,[{'id':'a','passed':True}])['domains']['induction']['passed']==1
    with pytest.raises(ValueError,match='invalid result schema'):
        assess(cases,[{'foo':True}])
