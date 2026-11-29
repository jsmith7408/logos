import itertools, random, operator
import pytest
from logos_stage2 import dispatch
from logos_stage2.neural_csp081 import solve
from logos_stage2.stage2_budget028 import scope

OPS={'eq':operator.eq,'ne':operator.ne,'lt':operator.lt,'le':operator.le,'gt':operator.gt,'ge':operator.ge}
def req(ds,cs): return {'operation':'constraints_adaptive','input':{'domains':ds,'constraints':cs}}
def check(ds,cs,s): return set(s)==set(ds) and all(s[k] in ds[k] for k in ds) and all(OPS[op](s[a],s[b] if isinstance(b,str) else b) for op,a,b in cs)

def test_large_variables():
    ds={f'x{i}':[0,1] for i in range(64)};cs=[['eq',f'x{i}',f'x{i+1}'] for i in range(63)]+[['eq','x0',1]]
    q=req(ds,cs);r=dispatch(q);assert r['status']=='satisfiable' and check(ds,cs,r['solution'])
    assert dispatch({**q,'operation':'constraints'})['status']=='abstain'

def test_large_domain():
    ds={'x':list(range(256)),'y':list(range(256))};cs=[['eq','x',200],['gt','y','x']]
    r=dispatch(req(ds,cs));assert r['status']=='satisfiable' and check(ds,cs,r['solution'])

def test_unsat_cycle():
    ds={k:[0,1,2] for k in 'abc'};cs=[['lt','a','b'],['lt','b','c'],['lt','c','a']]
    assert dispatch(req(ds,cs))['status']=='unsatisfiable'

def test_unsat_requires_search():
    ds={k:[0,1] for k in 'abc'};cs=[['ne','a','b'],['ne','b','c'],['ne','a','c']]
    assert dispatch(req(ds,cs))['status']=='unsatisfiable'

def test_budget_abstention():
    assert dispatch(req({'x':list(range(100))},[]),limit=20)['status']=='abstain'

@pytest.mark.parametrize('ds,cs', [({'x':[True]},[]),({'x':[1,1]},[]),({'x':[]},[]),({'x':[1]},[['gt','x','missing']]),({'x':[1]},[['invalid','x',1]])])
def test_invalid(ds,cs): assert dispatch(req(ds,cs))['status']=='abstain'

def test_self_constraint():
    assert dispatch(req({'x':[1,2]},[['ne','x','x']]))['status']=='unsatisfiable'

def test_seeded_exhaustive_oracle():
    rng=random.Random(8104)
    for _ in range(100):
        ds={k:sorted(rng.sample(range(5),3)) for k in 'abcd'}
        cs=[[rng.choice(list(OPS)),rng.choice(list(ds)),rng.choice(list(ds)+[0,1,2])] for _ in range(6)]
        exists=any(check(ds,cs,dict(zip(ds,s))) for s in itertools.product(*ds.values()))
        for neural in (True,False):
            with scope(1000000): r=solve(req(ds,cs)['input'],neural=neural)
            assert r['status']==('satisfiable' if exists else 'unsatisfiable')
            if exists: assert check(ds,cs,r['solution'])

def test_neural_cannot_remove_solutions(monkeypatch):
    import logos_stage2.neural_csp081 as m
    monkeypatch.setattr(m,'score',lambda x:-1000.)
    d={'x':[1,2],'y':[1,2]};c=[['ne','x','y']]
    with scope(100000): r=solve(req(d,c)['input'])
    assert check(d,c,r['solution'])
