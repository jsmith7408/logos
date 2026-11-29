"""Translate bounded named Boolean joint weights to the authoritative probability request.

No inference here: normalization and event indexing only. Zero evidence is
handled by the existing runtime's abstention contract. The older 074 standalone
implementation remains preserved for comparison, not as another public runtime.
"""
from fractions import Fraction
from itertools import product
from .stage2_unified032 import number


def request(variables, weights, query, evidence=None):
    evidence={} if evidence is None else evidence
    if type(variables) is not list or len(variables)>8 or any(type(v) is not str or not 1<=len(v)<=32 for v in variables) or len(set(variables))!=len(variables):
        raise ValueError('invalid variables or state bound')
    for event in (query,evidence):
        if type(event) is not dict or any(k not in variables or type(v) is not bool for k,v in event.items()):
            raise ValueError('invalid event')
    states=list(product((False,True),repeat=len(variables)))
    if type(weights) is not list or len(weights)!=len(states): raise ValueError('complete ordered joint required')
    def bounded(x):
        if max(x.numerator.bit_length(),x.denominator.bit_length())>512: raise ValueError('fraction bound')
        return x
    values=[bounded(number(w)) for w in weights]
    if min(values)<0: raise ValueError('negative weight')
    total=Fraction(0)
    for w in values: total=bounded(total+w)
    if not total: raise ValueError('zero total mass')
    normalized=[str(bounded(w/total)) for w in values]
    def indices(event):
        return [i for i,state in enumerate(states) if all(state[variables.index(k)]==v for k,v in event.items())]
    return {'operation':'probability','input':{'weights':normalized,'event':indices(query),'given':indices(evidence)}}
