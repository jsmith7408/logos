"""Native differentiable embeddings and single-head scaled dot-product attention."""
import math
from .autodiff082 import Tensor


def embedding(table, ids):
    if type(ids) is not list or not ids or any(type(i) is not int or not 0 <= i < table.m for i in ids):
        raise ValueError('invalid token IDs')
    n = table.n
    table.tape.charge(len(ids)*n + len(table.data))
    out = [x for i in ids for x in table.data[i*n:(i+1)*n]]
    def pull(g):
        dest = [0.]*len(table.data)
        for j,i in enumerate(ids_snapshot):
            for k in range(n):
                dest[i*n+k] += g[j*n+k]
        return (dest,)
    ids_snapshot = tuple(ids)
    return Tensor(table.tape,len(ids),n,out,(table,),pull)


def transpose(x):
    m,n=x.m,x.n
    x.tape.charge(m*n)
    return Tensor(x.tape,n,m,[x.data[i*n+j] for j in range(n) for i in range(m)],(x,),
                  lambda g: ([g[j*m+i] for i in range(m) for j in range(n)],))


def scale(x, factor):
    if type(factor) not in (int,float) or not math.isfinite(factor):
        raise ValueError('invalid scale')
    x.tape.charge(len(x.data))
    return Tensor(x.tape,x.m,x.n,[v*factor for v in x.data],(x,),lambda g: ([v*factor for v in g],))


def softmax(x, mask=None):
    m,n=x.m,x.n
    x.tape.charge(4*m*n)
    if mask is None:
        mask=[True]*(m*n)
    if type(mask) is not list or len(mask)!=m*n or any(type(b) is not bool for b in mask):
        raise ValueError('invalid attention mask')
    result=[]
    for i in range(m):
        row=x.data[i*n:(i+1)*n]; allowed=mask[i*n:(i+1)*n]
        if not any(allowed): raise ValueError('fully masked row')
        peak=max(v for v,a in zip(row,allowed) if a)
        exp=[math.exp(v-peak) if a else 0. for v,a in zip(row,allowed)]
        total=sum(exp)
        result.extend(v/total for v in exp)
    probabilities=tuple(result)
    def pull(g):
        x.tape.charge(3*m*n)
        out=[]
        for i in range(m):
            p=probabilities[i*n:(i+1)*n]; grad=g[i*n:(i+1)*n]
            dot=sum(a*b for a,b in zip(p,grad))
            out.extend(a*(b-dot) for a,b in zip(p,grad))
        return (out,)
    return Tensor(x.tape,m,n,probabilities,(x,),pull)


def attention(q,k,v,mask=None):
    q._pair(k); q._pair(v)
    if q.n!=k.n or k.m!=v.m: raise ValueError('attention shape mismatch')
    weights=softmax(scale(q.matmul(transpose(k)),1/math.sqrt(q.n)),mask)
    return weights.matmul(v),weights


def projected_attention(query,context,wq,wk,wv,mask=None):
    return attention(query.matmul(wq),context.matmul(wk),context.matmul(wv),mask)
