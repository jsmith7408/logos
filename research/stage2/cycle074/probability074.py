"""Exact finite joint distributions; no causal interpretation implied."""
from fractions import Fraction
from itertools import product

def infer(variables, weights, query, evidence=None, *, max_states=4096):
    evidence = {} if evidence is None else evidence
    if type(max_states) is not int or not 1 <= max_states <= 65536:
        raise ValueError('invalid budget')
    if not isinstance(variables, (tuple,list)) or len(variables)>64 or any(not isinstance(v,str) or not v for v in variables) or len(set(variables))!=len(variables):
        raise ValueError('invalid variables')
    for event in (query,evidence):
        if not isinstance(event,dict) or any(k not in variables or type(v) is not bool for k,v in event.items()):
            raise ValueError('invalid event')
    if 2**len(variables)>max_states:
        return {'status':'abstain','reason':'state_budget'}
    states=list(product((False,True),repeat=len(variables)))
    if not isinstance(weights,dict) or len(weights)!=len(states) or any(type(k) is not tuple or any(type(x) is not bool for x in k) for k in weights) or set(weights)!=set(states):
        raise ValueError('complete Boolean joint required')
    total=Fraction(0); denominator=Fraction(0); numerator=Fraction(0)
    for state in states:
        raw=weights[state]
        if type(raw) not in (int,Fraction) or raw<0: raise ValueError('nonnegative exact weights required')
        w=Fraction(raw)
        if max(w.numerator.bit_length(),w.denominator.bit_length())>256: return {'status':'abstain','reason':'weight_budget'}
        total+=w
        assignment=dict(zip(variables,state))
        if all(assignment[k]==v for k,v in evidence.items()):
            denominator+=w
            if all(assignment[k]==v for k,v in query.items()): numerator+=w
        if any(max(x.numerator.bit_length(),x.denominator.bit_length())>4096 for x in (total,denominator,numerator)):
            return {'status':'abstain','reason':'arithmetic_budget'}
    if not total: raise ValueError('zero total mass')
    if not denominator: return {'status':'undefined','reason':'zero_probability_evidence'}
    return {'status':'ok','probability':numerator/denominator,'evidence_probability':denominator/total}
