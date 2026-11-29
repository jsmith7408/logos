"""Native neural-guided CSP: learned ordering, exact propagation/search.
No fixed variable/domain count beyond the common JSON and work limits.
The neural ranker cannot prune a branch or assert satisfiability.
"""
from collections import deque
from .stage2_budget028 import charge
from .stage2_constraints028 import OPS
from .neural_weights081 import WEIGHTS


def features(value, domain, arcs, domains):
    ratios=[]
    for op, other, reverse in arcs:
        d=domains[other]
        good=0
        for b in d:
            charge()
            good+=bool(OPS[op](b,value) if reverse else OPS[op](value,b))
        ratios.append(good/len(d))
    charge()
    return (min(ratios,default=1.),sum(ratios)/max(1,len(ratios)),
            domain.index(value)/max(1,len(domain)-1),1/(1+len(arcs)))


def score(x):
    charge(40)
    w,b,o,c=WEIGHTS
    hidden=[max(0.,sum(a*v for a,v in zip(row,x))+bias) for row,bias in zip(w,b)]
    return sum(a*v for a,v in zip(o,hidden))+c


def solve(data, *, neural=True):
    if type(data) is not dict or set(data)!={'domains','constraints'}: raise ValueError('schema')
    raw, cs=data['domains'],data['constraints']
    if type(raw) is not dict or not raw or type(cs) is not list: raise ValueError('schema')
    domains={}; links={}
    for k,v in raw.items():
        charge(1+len(v) if type(v) is list else 1)
        if type(k) is not str or not k or len(k)>64 or type(v) is not list or not v or any(type(x) is not int or x.bit_length()>32 for x in v) or len(set(v))!=len(v): raise ValueError('domain')
        domains[k]=tuple(sorted(v)); links[k]=[]
    for c in cs:
        charge()
        if type(c) is not list or len(c)!=3: raise ValueError('constraint')
        op,a,b=c
        if type(op) is not str or op not in OPS or type(a) is not str or a not in domains: raise ValueError('operand')
        if type(b) is int and b.bit_length()<=32:
            charge(len(domains[a])); domains[a]=tuple(x for x in domains[a] if OPS[op](x,b))
        elif type(b) is str and b in domains:
            if a==b:
                charge(len(domains[a])); domains[a]=tuple(x for x in domains[a] if OPS[op](x,x))
            else:
                links[a].append((op,b,False)); links[b].append((op,a,True))
        else: raise ValueError('operand')
    def propagate(ds):
        if any(not d for d in ds.values()): return False
        queue=deque(sorted(ds)); pending=set(queue)
        while queue:
            a=queue.popleft(); pending.remove(a); charge()
            for op,b,reverse in links[a]:
                keep=[]
                for x in ds[b]:
                    for y in ds[a]:
                        charge()
                        if OPS[op](x,y) if reverse else OPS[op](y,x):
                            keep.append(x); break
                if not keep: return False
                if len(keep)!=len(ds[b]):
                    ds[b]=tuple(keep)
                    if b not in pending: queue.append(b);pending.add(b)
        return True
    # Explicit stack avoids recursion depth being a domain-size restriction.
    stack=[domains]
    while stack:
        ds=stack.pop(); charge(len(ds))
        if not propagate(ds): continue
        open_vars=[k for k in ds if len(ds[k])>1]
        if not open_vars:
            ans={k:ds[k][0] for k in sorted(ds)}
            for op,a,b in cs:
                charge()
                if not OPS[op](ans[a],ans[b] if type(b) is str else b): raise RuntimeError('invalid witness')
            return {'status':'satisfiable','solution':ans,'confidence':None}
        k=min(open_vars,key=lambda x:(len(ds[x]),-len(links[x]),x))
        values=ds[k]
        if neural:
            values=sorted(values,key=lambda v:(-score(features(v,ds[k],links[k],ds)),v))
        # Account for branch storage before allocation.
        charge(len(values)*len(ds))
        for v in reversed(values): stack.append({**ds,k:(v,)})
    return {'status':'unsatisfiable','solution':None,'confidence':None}


def evaluate(data): return solve(data)
