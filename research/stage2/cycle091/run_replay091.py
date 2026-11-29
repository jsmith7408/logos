"""Matched plain-SGD replay trial; same new and replay samples in both arms."""
import json, random, math
from pathlib import Path
from logos_stage2.optimizer086 import load_training
from logos_stage2.stacked087 import forward
from logos_stage2.replay091 import choose,step
from logos_stage2.registry089 import evaluate,decide,digest
from logos_stage2.language085 import canonical
from train_language085 import TRAIN,TEST
from train_optimizer086 import LAMB,ROSE
from run_distill090 import HOPE

def run(updates=40):
    tok,weights,*_=load_training('checkpoint086.json'); c=dict(vocab=len(tok.tokens),width=8,heads=2,hidden=12,depth=1)
    p={k if k in ('emb','out') else '0.'+k:v for k,v in weights.items()}
    def model(w): return dict(config=c,weights=w,merges=tok.merges,position_period=8)
    groups=dict(old_training=TRAIN,old_heldout=TEST,new_poem=ROSE,fresh_hope=HOPE)
    before=evaluate(model(p),groups); a=b=p; old=tok.encode(TRAIN); new=tok.encode(LAMB); pool=[]
    for i,hit in enumerate(before['old_training']['hits']):
        if hit:
            start=i//8*8; x=old[start:min(start+8,len(old)-1)]; pool.append((x,i-start,old[i+1]))
    rng=random.Random(9101); stats={k:dict(conflicts=0,projections=0,negative_alignment=0) for k in ('standard','projected')}; selected=[]
    for _ in range(updates):
        j=rng.randrange(len(new)-8); x,y=new[j:j+8],new[j+1:j+9]
        ids=rng.sample(range(len(pool)),min(4,len(pool))); k,m,_=choose(c,b,[pool[i] for i in ids],period=8); replay=pool[ids[k]]; selected.append(dict(pool_index=ids[k],margin=m))
        a,ia=step(c,a,x,y,replay,project=False,period=8,lr=.003)
        b,ib=step(c,b,x,y,replay,project=True,period=8,lr=.003)
        for name,info in [('standard',ia),('projected',ib)]:
            s=stats[name]; s['conflicts']+=info['conflict']; s['projections']+=info['projected']; s['negative_alignment']+=info['alignment'] < -1e-10
    def summary(m): return {k:dict(correct=v['correct'],tokens=v['tokens'],nll=v['nll'],perplexity=math.exp(v['nll'])) for k,v in m.items()}
    out=dict(seed=9101,updates=updates,lr=.003,replay_pool=len(pool),selected=selected,baseline=summary(before),arms={})
    for name,w in [('standard',a),('projected',b)]:
        m=model(w); after=evaluate(m,groups); gate=decide(before,after,['old_training','old_heldout'],'new_poem'); payload=dict(model=m,updates=updates,rng=rng.getstate())
        Path(f'experimental091-{name}.json').write_bytes(canonical(dict(payload=payload,sha256=digest(payload))))
        out['arms'][name]=dict(metrics=summary(after),gate=gate,stats=stats[name],model_digest=digest(m))
    return out
if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
