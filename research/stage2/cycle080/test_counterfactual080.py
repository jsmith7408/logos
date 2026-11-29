import random
from fractions import Fraction as F
import pytest
from logos_stage2 import dispatch
from logos_stage2.contract038 import valid
from logos_stage2.acceptance064 import assess


def req(given=None,do=None,event=None):
    # U confounds X and Y; X has no causal effect on Y.
    return {'operation':'counterfactual','input':{'exogenous':['U'],'worlds':[{'bits':[0],'weight':3},{'bits':[1],'weight':1}], 'nodes':{'X':{'parents':['U'],'table':[0,1]},'Y':{'parents':['U'],'table':[0,1]}},'given':given or {},'do':do or {},'event':event or {'Y':1}}}


def value(q):
    out=dispatch(q)
    assert out['status']=='solved' and out['confidence'] is None and valid(q,out),out
    return F(out['value'])


def test_confounding():
    assert value(req({'X':1}))==1
    assert value(req(do={'X':1}))==F(1,4)
    assert value(req({'X':1},{'X':0}))==1


def test_mediation():
    q=req({'X':1},{'X':0});q['input']['nodes']['Y']['parents']=['X']
    assert value(q)==0


def test_nonidentification():
    # Both models have the same observational distribution, but different interventions.
    a=req(do={'X':0});b=req(do={'X':0});b['input']['nodes']['Y']['parents']=['X']
    assert value(a)==F(1,4) and value(b)==0
    assert value(req({'X':1}))==1


def test_zero_evidence():
    assert dispatch(req({'X':1,'Y':0}))['status']=='abstain'


def test_budget():
    assert dispatch(req(),limit=1)['status']=='abstain'


def test_order():
    q=req({'X':1},{'X':0});r=req({'X':1},{'X':0});r['input']['worlds'].reverse();r['input']['nodes']=dict(reversed(list(r['input']['nodes'].items())))
    assert dispatch(q)==dispatch(r)


@pytest.mark.parametrize('bad',['duplicate','incomplete','negative','float','cycle','bad_table','unknown','bool','overlap','zero'])
def test_invalid(bad):
    q=req();d=q['input']
    if bad=='duplicate': d['worlds'][1]['bits']=[0]
    if bad=='incomplete': d['worlds'].pop()
    if bad=='negative': d['worlds'][0]['weight']=-1
    if bad=='float': d['worlds'][0]['weight']=0.5
    if bad=='cycle': d['nodes']['X']['parents']=['Y'];d['nodes']['Y']['parents']=['X']
    if bad=='bad_table': d['nodes']['X']['table']=[0]
    if bad=='unknown': d['nodes']['X']['parents']=['Z']
    if bad=='bool': d['given']={'X':True}
    if bad=='overlap': d['exogenous']=['X']
    if bad=='zero':
        for w in d['worlds']: w['weight']=0
    assert dispatch(q)['status']=='abstain'


def test_seeded_oracle():
    rng=random.Random(8001)
    for _ in range(60):
        # Independent direct sum over U,V, X=U, Y=(X xor V).
        weights=[rng.randint(1,9) for i in range(4)]
        factual=rng.randrange(2); intervention=rng.randrange(2); observed=rng.randrange(2)
        q={'operation':'counterfactual','input':{'exogenous':['U','V'],'worlds':[{'bits':[i//2,i%2],'weight':w} for i,w in enumerate(weights)],'nodes':{'X':{'parents':['U'],'table':[0,1]},'Y':{'parents':['X','V'],'table':[0,1,1,0]}},'given':{'X':factual},'do':{'X':intervention},'event':{'Y':observed}}}
        expected=F(weights[2*factual+(intervention^observed)],weights[2*factual]+weights[2*factual+1])
        assert value(q)==expected


def test_composition_and_acceptance():
    q=req(do={'X':1});out=dispatch({'operation':'compose','input':[q,{'operation':'multiply','input':[{'$ref':[0,'value']},4]}]})
    assert out['status']=='completed' and out['trace'][-1]['value']=='1'
    assert not valid(q,{'status':'solved','value':'2','confidence':None})
    assert assess([{'id':'x','request':q,'expected':{'value':'1/4'}}],[{'id':'x','passed':True}])['domains']['causal']['passed']==1
