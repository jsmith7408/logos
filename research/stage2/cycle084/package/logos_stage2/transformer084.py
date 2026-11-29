"""Native one-block causal transformer; pure Python, no external inference."""
import math
import random
from .autodiff082 import Tape, Tensor
from .attention083 import embedding, attention


def concat(parts):
    if not parts: raise ValueError('empty heads')
    a=parts[0]; m=a.m
    for p in parts:
        a._pair(p)
        if p.m!=m: raise ValueError('head shape')
    n=sum(p.n for p in parts); a.tape.charge(m*n)
    data=[v for i in range(m) for p in parts for v in p.data[i*p.n:(i+1)*p.n]]
    def pull(g):
        out=[]; start=0
        for p in parts:
            out.append([v for i in range(m) for v in g[i*n+start:i*n+start+p.n]])
            start+=p.n
        return tuple(out)
    return Tensor(a.tape,m,n,data,tuple(parts),pull)


def norm(x,gamma,beta,eps=1e-5):
    x._pair(gamma); x._pair(beta)
    if (gamma.m,gamma.n)!=(1,x.n) or (beta.m,beta.n)!=(1,x.n): raise ValueError('norm shape')
    m,n=x.m,x.n; x.tape.charge(8*m*n); z=[]; inv=[]
    for i in range(m):
        row=x.data[i*n:(i+1)*n]; mean=sum(row)/n
        a=[v-mean for v in row]; s=1/math.sqrt(sum(v*v for v in a)/n+eps)
        inv.append(s); z.extend(v*s for v in a)
    def pull(g):
        x.tape.charge(8*m*n); dx=[]; dg=[0.]*n; db=[0.]*n
        for i in range(m):
            a=z[i*n:(i+1)*n]; b=g[i*n:(i+1)*n]; h=[v*w for v,w in zip(b,gamma.data)]
            hmean=sum(h)/n; dot=sum(v*w for v,w in zip(h,a))/n
            dx.extend(inv[i]*(v-hmean-u*dot) for v,u in zip(h,a))
            for j in range(n): dg[j]+=b[j]*a[j]; db[j]+=b[j]
        return dx,dg,db
    return Tensor(x.tape,m,n,[v*gamma.data[i%n]+beta.data[i%n] for i,v in enumerate(z)],(x,gamma,beta),pull)


def cross_entropy(logits,targets):
    m,n=logits.m,logits.n
    if type(targets) is not list or len(targets)!=m or any(type(t) is not int or not 0<=t<n for t in targets): raise ValueError('target IDs')
    logits.tape.charge(5*m*n); probs=[]; loss=0.
    for i,t in enumerate(targets):
        row=logits.data[i*n:(i+1)*n]; peak=max(row); e=[math.exp(v-peak) for v in row]; s=sum(e)
        loss+=math.log(s)+(peak-row[t]); probs.extend(v/s for v in e)
    for i,t in enumerate(targets): probs[i*n+t]-=1
    return Tensor(logits.tape,1,1,[loss/m],(logits,),lambda g:([v*g[0]/m for v in probs],))


def initialize(vocab=8,width=8,heads=2,hidden=12,seed=8401):
    if any(type(v) is not int or v<1 for v in (vocab,width,heads,hidden)) or width%heads: raise ValueError('configuration')
    rng=random.Random(seed); d=width//heads
    def rand(m,n): return [[rng.uniform(-1,1)/math.sqrt(m) for _ in range(n)] for _ in range(m)]
    p={'emb':rand(vocab,width),'out':rand(width,vocab),'mix':rand(width,width),'ff1':rand(width,hidden),'ff2':rand(hidden,width),'b1':[[0.]*hidden],'b2':[[0.]*width]}
    for i in range(heads):
        for k in 'qkv': p[f'{k}{i}']=rand(width,d)
    for i in (1,2): p[f'g{i}']=[[1.]*width]; p[f'beta{i}']=[[0.]*width]
    return p


def forward(params,ids,heads=2,budget=1000000):
    t=Tape(budget); p={k:t.tensor(v) for k,v in params.items()}; x=embedding(p['emb'],ids); m,d=x.m,x.n
    if type(heads) is not int or heads<1 or d%heads: raise ValueError('head count')
    t.charge(m*d+m*m)
    pos=t.tensor([[.1*(math.sin(i/(10000**(2*(j//2)/d))) if j%2==0 else math.cos(i/(10000**(2*(j//2)/d)))) for j in range(d)] for i in range(m)])
    x=x.add(pos); mask=[j<=i for i in range(m) for j in range(m)]
    h=[attention(x.matmul(p[f'q{i}']),x.matmul(p[f'k{i}']),x.matmul(p[f'v{i}']),mask)[0] for i in range(heads)]
    z=norm(x.add(concat(h).matmul(p['mix'])),p['g1'],p['beta1'])
    z=norm(z.add(z.matmul(p['ff1']).add(p['b1']).relu().matmul(p['ff2']).add(p['b2'])),p['g2'],p['beta2'])
    return z.matmul(p['out']),p


def step(params,ids,targets,lr=.03):
    if not isinstance(lr,(int,float)) or not math.isfinite(lr) or lr<=0: raise ValueError('learning rate')
    logits,nodes=forward(params,ids); loss=cross_entropy(logits,targets); g=loss.backward()
    updated={k:[[v-lr*g[n][i*n.n+j] for j,v in enumerate(row)] for i,row in enumerate(params[k])] for k,n in nodes.items()}
    if not all(math.isfinite(v) for a in updated.values() for row in a for v in row): raise ValueError('nonfinite update')
    return updated,loss.data[0]


def generate(params,prefix,count,*,budget=1000000):
    if type(count) is not int or count<0 or type(prefix) is not list or not prefix: raise ValueError('generation input')
    ids=prefix[:]; remaining=budget
    for _ in range(count):
        logits,_=forward(params,ids,budget=remaining)
        remaining=logits.tape.remaining
        row=logits.data[-logits.n:]; ids.append(max(range(logits.n),key=row.__getitem__))
    return ids
