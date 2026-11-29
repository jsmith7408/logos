"""Native dispatch candidate. No dynamic imports or caller-selected callables."""
from fractions import Fraction
from reasoning072 import entail
from predicate073 import infer as predicate
from probability074 import infer as probability
from causal075 import evaluate as causal
from induction076 import infer as induction

def arithmetic(a,b,op):
    if any(type(x) not in (int,Fraction) for x in (a,b)): raise ValueError('exact operands required')
    a,b=Fraction(a),Fraction(b)
    if any(max(x.numerator.bit_length(),x.denominator.bit_length())>256 for x in (a,b)): return {'status':'abstain','reason':'operand_bound'}
    if op=='div' and not b: return {'status':'undefined','reason':'division_by_zero'}
    if op=='add': v=a+b
    elif op=='sub': v=a-b
    elif op=='mul': v=a*b
    elif op=='div': v=a/b
    else: raise ValueError('unsupported operator')
    return {'status':'ok','value':v}

def run(kind, args):
    if type(kind) is not str or type(args) is not dict: raise ValueError('invalid request')
    handlers={'arithmetic':arithmetic,'propositional':entail,'predicate':predicate,'probability':probability,'causal':causal,'induction':induction}
    if kind not in handlers: return {'engine':kind,'status':'abstain','reason':'unsupported_fragment'}
    # Fixed ceilings; callers may request smaller limits, never larger ones.
    limits={'propositional':('max_atoms',12),'predicate':('budget',10000),'probability':('max_states',4096),'causal':('max_states',4096),'induction':('limit',4096)}
    args=dict(args)
    if kind in limits:
        key,cap=limits[kind]; value=args.get(key,cap)
        if type(value) is not int or not 1<=value<=cap: raise ValueError('invalid resource limit')
        args[key]=value
    result=handlers[kind](**args)
    return {'engine':kind,**result}
