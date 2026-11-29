"""Exploratory matched continuation versus expanded cold-start model."""
import json, math, random, hashlib
from pathlib import Path
from train_language085 import TRAIN, TEST, metrics
from train_optimizer086 import LAMB, ROSE
from logos_stage2.optimizer086 import load_training, initialize_state, step as old_step
from logos_stage2.stacked087 import initialize, parameter_count, forward, step, learning_rate, retention_gate
from logos_stage2.transformer084 import cross_entropy
from logos_stage2.language085 import canonical
CONFIG=dict(vocab=288,width=32,heads=4,hidden=64,depth=3)
def measure(p,ids,config=None):
    if config is None: return metrics(p,ids)
    nll=correct=count=0
    for i in range(0,len(ids)-1,8):
        x=ids[i:i+8]; y=ids[i+1:i+9]; x=x[:len(y)]
        logits,_=forward(config,p,x); nll+=cross_entropy(logits,y).data[0]*len(y)
        for j,target in enumerate(y): correct+=max(range(logits.n),key=lambda k:logits.data[j*logits.n+k])==target
        count+=len(y)
    return dict(tokens=count,correct=correct,nll=nll/count,perplexity=math.exp(nll/count))
def run(updates=60):
    tok,base,state,_,_,_,base_steps=load_training('checkpoint086.json')
    groups={k:tok.encode(text) for k,text in [('old_training',TRAIN),('old_heldout',TEST),('new_poem',ROSE)]}
    def evaluate(p,config=None): return {k:measure(p,ids,config) for k,ids in groups.items()}
    baseline=evaluate(base); q=initialize(CONFIG); initial=evaluate(q,CONFIG); s=initialize_state(q); p=base
    rng=random.Random(8702); corpora=[tok.encode(TRAIN),tok.encode(LAMB)]
    for i in range(updates):
        a=corpora[i%2]; j=rng.randrange(len(a)-8); x,y=a[j:j+8],a[j+1:j+9]; lr=learning_rate(i,updates)
        p,state,_,_=old_step(p,state,x,y,lr=lr,clip=1.)
        q,s,_,_=step(CONFIG,q,s,x,y,lr=lr,clip=1.)
    candidates={'continuation':evaluate(p),'expanded':evaluate(q,CONFIG)}
    gates={k:retention_gate(baseline,m,protected=['old_training','old_heldout'],target='new_poem') for k,m in candidates.items()}
    for name,payload in [('expanded',{'config':CONFIG,'weights':q,'optimizer':s}),('continuation',{'weights':p,'optimizer':state,'base_steps':base_steps})]:
        payload.update(updates=updates,rng=rng.getstate(),merges=tok.merges)
        raw=canonical(payload); Path(f'experimental087-{name}.json').write_bytes(canonical({'payload':payload,'sha256':hashlib.sha256(raw).hexdigest()}))
    return dict(updates=updates,seed=8702,initialization_seed=8701,config=CONFIG,parameters=parameter_count(CONFIG),baseline=baseline,expanded_initial=initial,candidates=candidates,gates=gates,active_checkpoint='checkpoint086.json',policy={'protected':['old_training','old_heldout'],'target':'new_poem','max_nll_increase':.05,'max_correct_loss':3})
if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
