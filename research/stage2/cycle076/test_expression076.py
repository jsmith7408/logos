import random
from fractions import Fraction
import pytest
from logos_stage2 import dispatch
from logos_stage2.expression076 import request

@pytest.mark.parametrize('source,expected',[('2+3*4','14'),('(2+3)*4','20'),('1/3+1/6','1/2'),('8/4/2','1'),('-(2+3)*-4','20'),('0','0'),('2--3','5'),('1/(2/3)','3/2'),('+'+'9'*100,'9'*100)])
def test_native(source,expected):
    out=dispatch(request(source)); assert out['status']=='completed' and out['trace'][-1]['value']==expected

@pytest.mark.parametrize('source',['2**3','2//3','2%3','1.5+2','1_000+2','True','__import__("os")','1\n+2','(1+2','1;2','1+'*9+'1','9'*155])
def test_reject(source):
    with pytest.raises(ValueError): request(source)

def test_zero_division_stops():
    out=dispatch(request('3/(2-2)+9')); assert out['status']=='stopped' and len(out['trace'])==2 and out['trace'][-1]['status']=='abstain'

def test_dependency_trace():
    out=request('(2+3)*(4-1)'); assert out['input'][-1]['input']==[{'$ref':[0,'value']},{'$ref':[1,'value']}]

def test_seeded_oracle():
    rng=random.Random(7601)
    for _ in range(40):
        a,b,c,d=[rng.randint(-20,20) for _ in range(4)]; d=d or 1
        expected=(Fraction(a)+b)*Fraction(c,d)
        actual=dispatch(request(f'({a}+{b})*({c}/{d})'))
        assert actual['status']=='completed' and actual['trace'][-1]['value']==str(expected)
