import itertools
import pytest
from logos_stage2.deduction077 import compile_request, solve

D=['a','b']; S={'P':1,'Q':1,'R':2}
def v(x): return ['var',x]
def c(x): return ['const',x]
def p(r,*args): return ['pred',r,*args]

def test_universal_instantiation_and_modus_ponens():
    rule=['forall','x',['implies',p('P',v('x')),p('Q',v('x'))]]
    result=solve(D,S,[rule,p('P',c('a'))],p('Q',c('a')))
    assert result['native']['value'] is True and result['countermodel'] is None

def test_open_world_countermodel():
    result=solve(D,S,[p('P',c('a'))],['forall','x',p('P',v('x'))])
    assert result['native']['value'] is False
    assert {tuple(row['arguments']):row['value'] for row in result['countermodel']} == {('a',):True,('b',):False}

def test_inconsistent_premises():
    atom=p('P',c('a'))
    assert solve(D,S,[atom,['not',atom]],p('Q',c('b')))['native']['status']=='contradiction'

def test_shadowing_and_distinct_names():
    formula=['forall','x',['exists','x',['eq',v('x'),c('a')]]]
    assert solve(D,S,[],formula)['native']['value'] is True
    assert solve(D,S,[],['eq',c('a'),c('b')])['native']['value'] is False

def test_order_reproducible():
    formula=['forall','x',['exists','y',p('R',v('x'),v('y'))]]
    assert compile_request(D,S,[],formula)==compile_request(D[::-1],dict(reversed(list(S.items()))),[],formula)

def test_existential_is_not_universal():
    f=p('P',v('x'))
    assert solve(D,S,[['exists','x',f]],['forall','x',f])['native']['value'] is False

def test_native_budget_abstains():
    assert solve(D,S,[],p('P',c('a')),limit=1)['native']['status']=='abstain'

@pytest.mark.parametrize('domain,sig,formula', [([],S,True),(['a','a'],S,True),(D,{'P':True},True),(D,S,p('P',v('x'))),(D,S,p('P',c('z'))),(D,S,p('P',c('a'),c('b'))),(D,S,['or',True,p('X',c('a'))]),(list('abcd'),S,['forall','x',['forall','y',p('R',v('x'),v('y'))]]),(list('abcdefgh'),S,['forall','x',['forall','y',['forall','z',True]]])])
def test_invalid(domain,sig,formula):
    with pytest.raises(ValueError): compile_request(domain,sig,[],formula)

def test_exhaustive_partial_binary_models():
    pairs=list(itertools.product(D,repeat=2))
    q=['forall','x',['exists','y',p('R',v('x'),v('y'))]]
    # 3^4 partial-information assignments; independent explicit truth-table oracle.
    for partial in itertools.product((None,False,True),repeat=4):
        premises=[]
        for (a,b),known in zip(pairs,partial):
            atom=p('R',c(a),c(b))
            if known is not None: premises.append(atom if known else ['not',atom])
        models=[bits for bits in itertools.product((False,True),repeat=4) if all(k is None or k==b for k,b in zip(partial,bits))]
        expected=all((bits[0] or bits[1]) and (bits[2] or bits[3]) for bits in models)
        out=solve(D,S,premises,q)
        assert out['native']['status']=='solved' and out['native']['value'] is expected
        assert out['native']['models']==len(models)
        if not expected:
            cm={tuple(x['arguments']):x['value'] for x in out['countermodel']}
            bits=tuple(cm[x] for x in pairs)
            assert bits in models and not ((bits[0] or bits[1]) and (bits[2] or bits[3]))
