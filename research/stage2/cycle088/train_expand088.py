"""Matched development experiment; reset Adam in both arms after expansion."""
import hashlib,json,math,random
from pathlib import Path
from train_language085 import TRAIN,TEST
from train_optimizer086 import LAMB,ROSE
from logos_stage2.optimizer086 import load_training,initialize_state
from logos_stage2.stacked087 import forward,step,parameter_count,retention_gate
from logos_stage2.expand088 import expand
from logos_stage2.transformer084 import cross_entropy
from logos_stage2.language085 import canonical

def run(updates=30):
    tok,base,_,_,_,_,base_steps=load_training('checkpoint086.json')
    c=dict(vocab=len(tok.tokens),width=8,heads=2,hidden=12,depth=1)
    p={k if k in ('emb','out') else '0.'+k:v for k,v in base.items()}
    C,q,period=expand(c,p); s=initialize_state(p); z=initialize_state(q)
    groups={k:tok.encode(text) for k,text in [('old_training',TRAIN),('old_heldout',TEST),('new_poem',ROSE)]}
    def measure(config,w,ids,pos):
        loss=correct=count=0
        for i in range(0,len(ids)-1,8):
            y=ids[i+1:i+9]; x=ids[i:i+len(y)]; a,_=forward(config,w,x,position_period=pos)
            loss+=cross_entropy(a,y).data[0]*len(y); correct+=sum(max(range(a.n),key=lambda j:a.data[k*a.n+j])==v for k,v in enumerate(y)); count+=len(y)
        return dict(tokens=count,correct=correct,nll=loss/count,perplexity=math.exp(loss/count))
    def metrics(config,w,pos): return {k:measure(config,w,ids,pos) for k,ids in groups.items()}
    baseline=metrics(c,p,8); initial=metrics(C,q,period)
    maxdiff=0.; coordinates=0
    for ids in groups.values():
        for i in range(0,len(ids)-1,8):
            x=ids[i:i+8]; a=forward(c,p,x,position_period=8)[0].data; b=forward(C,q,x,position_period=period)[0].data
            maxdiff=max(maxdiff,max(abs(u-v) for u,v in zip(a,b))); coordinates+=len(a)
    assert maxdiff<1e-12
    rng=random.Random(8802); corpora=[tok.encode(TRAIN),tok.encode(LAMB)]
    for i in range(updates):
        a=corpora[i%2]; j=rng.randrange(len(a)-8); x,y=a[j:j+8],a[j+1:j+9]
        p,s,_,_=step(c,p,s,x,y,lr=.0005,position_period=8)
        q,z,_,_=step(C,q,z,x,y,lr=.0005,position_period=period)
    final={'small':metrics(c,p,8),'expanded':metrics(C,q,period)}
    gates={k:retention_gate(baseline,m,protected=['old_training','old_heldout'],target='new_poem') for k,m in final.items()}
    for name,config,w,state,pos in [('small',c,p,s,8),('expanded',C,q,z,period)]:
        payload=dict(config=config,weights=w,optimizer=state,position_period=pos,merges=tok.merges,updates=updates,base_steps=base_steps,rng=rng.getstate())
        Path(f'experimental088-{name}.json').write_bytes(canonical(dict(payload=payload,sha256=hashlib.sha256(canonical(payload)).hexdigest())))
    return dict(seed=8802,expansion_seed=8801,updates=updates,parameters=[parameter_count(c),parameter_count(C)],config=C,position_period=period,logit_coordinates=coordinates,max_initial_logit_difference=maxdiff,baseline=baseline,expanded_initial=initial,final=final,gates=gates,active_checkpoint='checkpoint086.json',learning_rate=.0005)
if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
