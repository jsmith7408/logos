"""Configurable native stacked transformer and development retention gate."""
import math, random
from .autodiff082 import Tape
from .attention083 import embedding, attention
from .transformer084 import concat, norm, cross_entropy
from .optimizer086 import update

def dimensions(config):
    if type(config) is not dict or set(config)!={'vocab','width','heads','hidden','depth'} or any(type(x) is not int or x<1 for x in config.values()): raise ValueError('configuration')
    v,d,h,f,l=(config[k] for k in ('vocab','width','heads','hidden','depth'))
    if d%h: raise ValueError('head width')
    return v,d,h,f,l

def parameter_count(config):
    v,d,h,f,l=dimensions(config)
    return 2*v*d+l*(4*d*d+2*d*f+f+5*d)

def shapes(config):
    v,d,h,f,l=dimensions(config)
    yield 'emb',v,d; yield 'out',d,v
    for i in range(l):
        a=f'{i}.'
        for k,m,n in [('mix',d,d),('ff1',d,f),('ff2',f,d),('b1',1,f),('b2',1,d),('g1',1,d),('g2',1,d),('beta1',1,d),('beta2',1,d)]: yield a+k,m,n
        for j in range(h):
            for k in 'qkv': yield a+f'{k}{j}',d,d//h

def initialize(config,seed=8701,budget=1000000):
    if type(budget) is not int or parameter_count(config)>budget: raise ValueError('parameter budget')
    rng=random.Random(seed); p={}
    for k,m,n in shapes(config):
        name=k.split('.')[-1]
        p[k]=[[1. if name in ('g1','g2') else 0. if name in ('b1','b2','beta1','beta2') else rng.uniform(-1,1)/math.sqrt(m) for _ in range(n)] for _ in range(m)]
    return p

def forward(config,params,ids,budget=4000000):
    v,d,h,f,l=dimensions(config); t=Tape(budget); t.charge(parameter_count(config))
    if type(params) is not dict or len(params)!=2+l*(9+3*h): raise ValueError('parameter keys')
    p={}
    for k,m,n in shapes(config):
        a=params.get(k)
        if type(a) is not list or len(a)!=m or any(type(r) is not list or len(r)!=n for r in a): raise ValueError('parameter shape')
        p[k]=t.tensor(a)
    x=embedding(p['emb'],ids); m=x.m; t.charge(m*d+m*m)
    pos=t.tensor([[.1*(math.sin(i/(10000**(2*(j//2)/d))) if j%2==0 else math.cos(i/(10000**(2*(j//2)/d)))) for j in range(d)] for i in range(m)])
    x=x.add(pos); mask=[j<=i for i in range(m) for j in range(m)]
    for i in range(l):
        a=f'{i}.'
        def q(k): return p[a+k]
        hs=[attention(x.matmul(q(f'q{j}')),x.matmul(q(f'k{j}')),x.matmul(q(f'v{j}')),mask)[0] for j in range(h)]
        x=norm(x.add(concat(hs).matmul(q('mix'))),q('g1'),q('beta1'))
        x=norm(x.add(x.matmul(q('ff1')).add(q('b1')).relu().matmul(q('ff2')).add(q('b2'))),q('g2'),q('beta2'))
    return x.matmul(p['out']),p

def step(config,p,s,ids,targets,*,lr=.003,clip=1.,budget=4000000):
    logits,nodes=forward(config,p,ids,budget); loss=cross_entropy(logits,targets); g=loss.backward()
    logits.tape.charge(12*parameter_count(config))
    q,z,n=update(p,s,{k:g[node] for k,node in nodes.items()},lr=lr,clip=clip)
    return q,z,loss.data[0],n

def learning_rate(i,total,peak=.003):
    if type(i) is not int or type(total) is not int or not 0<=i<total or type(peak) not in (int,float) or not math.isfinite(peak) or peak<=0: raise ValueError('schedule')
    return peak*(.2+.8*(1+math.cos(math.pi*i/max(1,total-1)))/2)

def retention_gate(baseline,candidate,*,protected,target,max_nll_increase=.05,max_correct_loss=3):
    """Development-set metric admission, not independent certification."""
    if type(max_nll_increase) not in (int,float) or not math.isfinite(max_nll_increase) or max_nll_increase<0 or type(max_correct_loss) is not int or max_correct_loss<0: raise ValueError('policy')
    if type(protected) not in (list,tuple) or not protected or len(set(protected))!=len(protected) or target in protected: raise ValueError('evaluation groups')
    reasons=[]
    for key in [*protected,target]:
        b,c=baseline[key],candidate[key]
        for m in (b,c):
            if type(m['tokens']) is not int or m['tokens']<1 or type(m['correct']) is not int or not 0<=m['correct']<=m['tokens'] or type(m['nll']) not in (int,float) or not math.isfinite(m['nll']) or m['nll']<0: raise ValueError('metric')
        if b['tokens']!=c['tokens']: raise ValueError('evaluation size mismatch')
        if key in protected:
            if c['nll']>b['nll']+max_nll_increase: reasons.append(key+':nll_regression')
            if c['correct']<b['correct']-max_correct_loss: reasons.append(key+':accuracy_regression')
        elif c['nll']>=b['nll']: reasons.append(key+':no_nll_improvement')
    return {'admit':not reasons,'reasons':reasons}
