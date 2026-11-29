"""Function-preserving tiled width expansion of a one-block native transformer.

Replicates the old residual stream and attention heads; preserves positional
frequencies using position_period. New feed-forward units start with zero
outgoing weights. Optimizer moments are intentionally not transferred.
"""
import random
from .stacked087 import dimensions, initialize, parameter_count, shapes


def expand(config, weights, factor=4, extra_hidden=16, *, seed=8801, budget=1000000):
    v,d,h,f,l=dimensions(config)
    if l!=1 or type(factor) is not int or factor<1 or type(extra_hidden) is not int or extra_hidden<0:
        raise ValueError('expansion configuration')
    if set(weights)!={k for k,_,_ in shapes(config)}:
        raise ValueError('weight keys')
    for k,m,n in shapes(config):
        a=weights[k]
        if type(a) is not list or len(a)!=m or any(type(r) is not list or len(r)!=n for r in a):
            raise ValueError('weight shape')
    new=dict(vocab=v,width=d*factor,heads=h*factor,hidden=f*factor+extra_hidden,depth=1)
    p=initialize(new,seed=seed,budget=budget)
    p['emb']=[row*factor for row in weights['emb']]
    p['out']=[[x/factor for x in row] for row in weights['out']]*factor
    p['out']=[row[:] for row in p['out']]
    for k in ('b2','g1','g2','beta1','beta2'):
        p['0.'+k]=[weights['0.'+k][0]*factor]
    for tile in range(factor):
        for head in range(h):
            for k in 'qkv':
                old=weights[f'0.{k}{head}']
                p[f'0.{k}{tile*h+head}']=[old[i%d][:] if i//d==tile else [0.]*(d//h) for i in range(d*factor)]
    p['0.mix']=[[weights['0.mix'][i%d][j%d] if i//d==j//d else 0. for j in range(d*factor)] for i in range(d*factor)]
    rng=random.Random(seed+1)
    p['0.ff1']=[[weights['0.ff1'][i%d][j%f] if i//d==j//f else 0. for j in range(f*factor)]+[rng.uniform(-.1,.1) for _ in range(extra_hidden)] for i in range(d*factor)]
    p['0.b1']=[weights['0.b1'][0]*factor+[.1]*extra_hidden]
    p['0.ff2']=[[weights['0.ff2'][i%f][j%d] if i//f==j//d else 0. for j in range(d*factor)] for i in range(f*factor)]+[[0.]*(d*factor) for _ in range(extra_hidden)]
    return new,p,d
