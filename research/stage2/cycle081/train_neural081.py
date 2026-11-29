"""Train a tiny native 4x8x1 ReLU ranker on exact synthetic feasibility labels."""
import random, math, itertools, operator
from pathlib import Path
R=random.Random(8101); OPS=[operator.lt,operator.ne,operator.eq,operator.gt]
def dataset(n,seed):
    rng=random.Random(seed); rows=[]
    for _ in range(n):
        ds=[sorted(rng.sample(range(6),3)) for _ in range(3)]
        cs=[(0,1,rng.choice(OPS)),(1,2,rng.choice(OPS)),(0,2,rng.choice(OPS))]
        solutions=[a for a in itertools.product(*ds) if all(op(a[i],a[j]) for i,j,op in cs)]
        for i,d in enumerate(ds):
            for v in d:
                ratios=[]
                for a,b,op in cs:
                    if a==i: ratios.append(sum(op(v,x) for x in ds[b])/len(ds[b]))
                    elif b==i: ratios.append(sum(op(x,v) for x in ds[a])/len(ds[a]))
                rows.append(((min(ratios),sum(ratios)/len(ratios),d.index(v)/(len(d)-1),1/(1+len(ratios))),int(any(s[i]==v for s in solutions))))
    return rows
w=[[R.uniform(-.4,.4) for _ in range(4)] for _ in range(8)]; b=[.1]*8; o=[R.uniform(-.4,.4) for _ in range(8)]; c=0.
def forward(x):
    z=[sum(a*v for a,v in zip(row,x))+bias for row,bias in zip(w,b)]; h=[max(0.,v) for v in z]; p=1/(1+math.exp(-max(-60,min(60,sum(a*v for a,v in zip(o,h))+c))))
    return z,h,p
train=dataset(300,8102); test=dataset(100,8103)
for epoch in range(18):
    R.shuffle(train)
    for x,y in train:
        z,h,p=forward(x); err=p-y; lr=.025; old=o[:]
        for j in range(8):
            o[j]-=lr*err*h[j]; g=err*old[j]*(z[j]>0); b[j]-=lr*g
            for i in range(4): w[j][i]-=lr*g*x[i]
        c-=lr*err
print('seed=8101 train_seed=8102 test_seed=8103 train_rows=',len(train),'test_rows=',len(test),'epochs=18')
print('test_correct=',sum((forward(x)[2]>=.5)==bool(y) for x,y in test),'majority_baseline=',max(sum(y for x,y in test),sum(not y for x,y in test)))
Path('package/logos_stage2/neural_weights081.py').write_text('"""Frozen native synthetic-training checkpoint; see train_neural081.py."""\nWEIGHTS = '+repr((w,b,o,c))+'\n')
