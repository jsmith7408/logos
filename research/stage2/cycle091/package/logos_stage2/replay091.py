"""Budgeted gradient-conflict projection and vulnerable-token replay.
Plain SGD is intentional: Adam preconditioning need not preserve the projected
inner product. A nonnegative first-order alignment is not a retention proof.
"""
import math
from .autodiff082 import Tensor, Tape
from .stacked087 import forward, parameter_count
from .transformer084 import cross_entropy


def combine(new, old, *, project=True, replay_weight=.5):
    if type(project) is not bool or type(replay_weight) not in (int,float) or not math.isfinite(replay_weight) or replay_weight<0:
        raise ValueError('replay policy')
    if not new or set(new)!=set(old): raise ValueError('gradient keys')
    keys=sorted(new)
    for k in keys:
        if len(new[k])!=len(old[k]) or not all(math.isfinite(x) for x in (*new[k],*old[k])): raise ValueError('gradient shape/value')
    dot=math.fsum(x*y for k in keys for x,y in zip(new[k],old[k]))
    norm=math.fsum(y*y for k in keys for y in old[k])
    coeff=dot/norm if project and dot<0 and norm else 0.
    out={k:tuple(x+(replay_weight-coeff)*y for x,y in zip(new[k],old[k])) for k in keys}
    if not all(math.isfinite(x) for k in keys for x in out[k]): raise ValueError('nonfinite direction')
    alignment=math.fsum(x*y for k in keys for x,y in zip(out[k],old[k]))
    return out,dict(conflict=dot<0,projected=bool(coeff),dot=dot,alignment=alignment)


def token_loss(logits,row,target):
    if type(row) is not int or not 0<=row<logits.m or type(target) is not int or not 0<=target<logits.n: raise ValueError('token index')
    n=logits.n; logits.tape.charge(5*len(logits.data)); a=logits.data[row*n:(row+1)*n]; peak=max(a)
    e=[math.exp(v-peak) for v in a]; total=sum(e); g=[0.]*len(logits.data)
    for i,v in enumerate(e): g[row*n+i]=v/total-int(i==target)
    return Tensor(logits.tape,1,1,[math.log(total)+peak-a[target]],(logits,),lambda u:([v*u[0] for v in g],))


def margin(logits,row,target):
    if type(row) is not int or not 0<=row<logits.m or type(target) is not int or not 0<=target<logits.n or logits.n<2: raise ValueError('token index')
    logits.tape.charge(logits.n); a=logits.data[row*logits.n:(row+1)*logits.n]
    return a[target]-max(v for j,v in enumerate(a) if j!=target)


def choose(config,p,candidates,*,period=None,budget=4000000):
    """Select smallest current correct-label margin among supplied protected items."""
    t=Tape(budget); best=None
    for i,(ids,row,target) in enumerate(candidates):
        t.charge(1); logits,_=forward(config,p,ids,t.remaining,position_period=period)
        m=margin(logits,row,target); t.remaining=logits.tape.remaining
        if best is None or m<best[0]: best=(m,i)
    if best is None: raise ValueError('empty replay candidates')
    return best[1],best[0],t.remaining


def step(config,p,ids,targets,replay,*,project=True,lr=.003,period=None,budget=4000000):
    if type(lr) not in (int,float) or not math.isfinite(lr) or lr<=0: raise ValueError('learning rate')
    a,nodes=forward(config,p,ids,budget,position_period=period); loss=cross_entropy(a,targets); g=loss.backward()
    x,row,target=replay
    b,refs=forward(config,p,x,a.tape.remaining,position_period=period); old=token_loss(b,row,target); h=old.backward()
    b.tape.charge(12*parameter_count(config))
    direction,info=combine({k:g[v] for k,v in nodes.items()},{k:h[v] for k,v in refs.items()},project=project)
    q={k:[[v-lr*direction[k][i*len(r)+j] for j,v in enumerate(r)] for i,r in enumerate(p[k])] for k in sorted(p)}
    if not all(math.isfinite(v) for a in q.values() for r in a for v in r): raise ValueError('nonfinite update')
    return q,{**info,'new_loss':loss.data[0],'replay_loss':old.data[0]}
