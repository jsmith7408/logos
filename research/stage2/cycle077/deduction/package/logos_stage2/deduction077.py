"""Finite-domain relational entailment via bounded propositional grounding.
Domain is exactly the supplied distinct named objects. Relations are open-world;
there are no functions, unnamed objects, or general first-order validity claims.
"""
import re
from . import dispatch


def compile_request(domain, signature, premises, conclusion):
    def name(x):
        return type(x) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', x) is not None
    if type(domain) is not list or not 1 <= len(domain) <= 8 or not all(map(name, domain)) or len(set(domain)) != len(domain):
        raise ValueError('invalid finite domain')
    if type(signature) is not dict or len(signature) > 16 or any(not name(k) or type(v) is not int or not 1 <= v <= 3 for k,v in signature.items()):
        raise ValueError('invalid relation signature')
    if type(premises) is not list or len(premises) > 16:
        raise ValueError('premise bound')
    atoms = set()
    work = 0
    def tick():
        nonlocal work
        work += 1
        if work > 128: raise ValueError('grounding budget')
    def term(t, env):
        if type(t) is not list or len(t) != 2 or not name(t[1]): raise ValueError('invalid term')
        if t[0] == 'var' and t[1] in env: return env[t[1]]
        if t[0] == 'const' and t[1] in domain: return t[1]
        raise ValueError('unbound term')
    def ground(f, env, depth=0):
        tick()
        if depth > 12: raise ValueError('formula depth')
        if type(f) is bool: return f
        if type(f) is not list or not f or type(f[0]) is not str: raise ValueError('invalid formula')
        op = f[0]
        if op in ('forall','exists') and len(f) == 3 and name(f[1]):
            terms = [ground(f[2], {**env, f[1]:v}, depth+1) for v in sorted(domain)]
            def combine(xs):
                if len(xs) == 1: return xs[0]
                tick(); mid = len(xs)//2
                return ['and' if op == 'forall' else 'or', combine(xs[:mid]), combine(xs[mid:])]
            return combine(terms)
        if op == 'pred' and len(f) >= 2 and name(f[1]) and f[1] in signature and len(f) == signature[f[1]]+2:
            atom = (f[1], *(term(t, env) for t in f[2:]))
            atoms.add(atom)
            if len(atoms) > 10: raise ValueError('ground atom bound')
            return atom
        if op == 'eq' and len(f) == 3: return term(f[1],env) == term(f[2],env)
        if op == 'not' and len(f) == 2: return [op, ground(f[1],env,depth+1)]
        if op in ('and','or','implies','iff') and len(f) == 3:
            return [op, ground(f[1],env,depth+1), ground(f[2],env,depth+1)]
        raise ValueError('unsupported formula')
    ps = [ground(p,{}) for p in premises]; q = ground(conclusion,{})
    names = {atom:f'p{i:02}' for i,atom in enumerate(sorted(atoms))}
    def encode(x, depth=0):
        if depth > 12: raise ValueError('grounded depth bound')
        if type(x) is tuple: return names[x]
        if type(x) is list: return [x[0], *(encode(t,depth+1) for t in x[1:])]
        return x
    request = {'operation':'entail','input':{'premises':[encode(p) for p in ps],'conclusion':encode(q)}}
    return request, {v:list(k) for k,v in names.items()}


def solve(domain, signature, premises, conclusion, *, limit=1000000):
    """Return native result plus a decoded countermodel over referenced atoms."""
    req, names = compile_request(domain, signature, premises, conclusion)
    result = dispatch(req, limit=limit)
    counter = result.get('counterexample')
    witness = None if counter is None else [
        {'relation':atom[0], 'arguments':atom[1:], 'value':counter[k]}
        for k,atom in names.items()]
    return {'native':result,'countermodel':witness,'scope':'exact finite domain; referenced atoms only'}
