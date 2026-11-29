"""Finite deterministic SCM with explicit weighted exogenous worlds.
Counterfactuals share the same exogenous world before and after intervention.
The supplied structural model is an assumption, not inferred from observations.
"""
from fractions import Fraction
from itertools import product
from .stage2_budget028 import charge


def evaluate(data, number):
    if type(data) is not dict or set(data) != {'exogenous','worlds','nodes','given','do','event'}:
        raise ValueError('SCM schema')
    ex, worlds, nodes = (data[k] for k in ('exogenous','worlds','nodes'))
    def name(x):
        return type(x) is str and 1 <= len(x) <= 32
    if type(ex) is not list or len(ex)>8 or not all(map(name,ex)) or len(set(ex))!=len(ex):
        raise ValueError('exogenous variables')
    if type(nodes) is not dict or not 1<=len(nodes)<=8 or not all(map(name,nodes)) or set(ex)&set(nodes):
        raise ValueError('endogenous variables')
    for field in ('given','do','event'):
        a=data[field]
        if type(a) is not dict or any(k not in nodes or type(v) is not int or v not in (0,1) for k,v in a.items()):
            raise ValueError('assignment')
    for k, node in nodes.items():
        if type(node) is not dict or set(node)!={'parents','table'}: raise ValueError('equation schema')
        p,t=node['parents'],node['table']
        if type(p) is not list or len(p)>4 or not all(map(name,p)) or len(set(p))!=len(p) or any(v==k or v not in ex and v not in nodes for v in p):
            raise ValueError('parents')
        if type(t) is not list or len(t)!=2**len(p) or any(type(v) is not int or v not in (0,1) for v in t):
            raise ValueError('truth table')
    order=[]
    while len(order)<len(nodes):
        ready=sorted(k for k in nodes if k not in order and all(p in ex or p in order for p in nodes[k]['parents']))
        if not ready: raise ValueError('cycle')
        order.extend(ready)
    if type(worlds) is not list or len(worlds)!=2**len(ex): raise ValueError('complete exogenous joint required')
    def bound(x):
        charge()
        if max(x.numerator.bit_length(),x.denominator.bit_length())>512: raise ValueError('fraction bound')
        return x
    weights={}
    for row in worlds:
        if type(row) is not dict or set(row)!={'bits','weight'}: raise ValueError('world schema')
        b=row['bits']
        if type(b) is not list or len(b)!=len(ex) or any(type(v) is not int or v not in (0,1) for v in b) or tuple(b) in weights:
            raise ValueError('world bits')
        w=bound(number(row['weight']))
        if w<0: raise ValueError('negative weight')
        weights[tuple(b)]=w
    def model(bits, intervention):
        a=dict(zip(ex,bits))
        for k in order:
            charge(1+len(nodes[k]['parents']))
            if k in intervention: a[k]=intervention[k]; continue
            idx=0
            for p in nodes[k]['parents']: idx=2*idx+a[p]
            a[k]=nodes[k]['table'][idx]
        return a
    denominator=numerator=Fraction(0)
    for bits in product((0,1),repeat=len(ex)):
        w=weights[bits]
        if not w: continue
        factual=model(bits,{})
        if any(factual[k]!=v for k,v in data['given'].items()): continue
        denominator=bound(denominator+w)
        alternative=model(bits,data['do'])
        if all(alternative[k]==v for k,v in data['event'].items()): numerator=bound(numerator+w)
    if not denominator: raise ValueError('zero factual evidence mass')
    return {'status':'solved','value':str(bound(numerator/denominator)),'confidence':None}
