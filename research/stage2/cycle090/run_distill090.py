"""Matched expanded-student trial, frozen native teacher; one fresh poem for evaluation only."""
import json, random, math
from pathlib import Path
from logos_stage2.optimizer086 import load_training,initialize_state
from logos_stage2.stacked087 import step as hard_step
from logos_stage2.distill090 import step as soft_step
from logos_stage2.expand088 import expand
from logos_stage2.registry089 import evaluate,decide,digest
from logos_stage2.language085 import canonical
from train_language085 import TRAIN,TEST
from train_optimizer086 import LAMB,ROSE
# Emily Dickinson, public domain, Academy of American Poets; blank lines omitted.
HOPE="""Hope is the thing with feathers
That perches in the soul,
And sings the tune without the words,
And never stops at all,
And sweetest in the gale is heard;
And sore must be the storm
That could abash the little bird
That kept so many warm.
I’ve heard it in the chillest land,
And on the strangest sea;
Yet, never, in extremity,
It asked a crumb of me.
"""

def run(updates=30):
    tok,base,*_=load_training('checkpoint086.json'); c=dict(vocab=len(tok.tokens),width=8,heads=2,hidden=12,depth=1)
    p={k if k in ('emb','out') else '0.'+k:v for k,v in base.items()}; C,q,period=expand(c,p)
    def model(config,weights,pos): return dict(config=config,weights=weights,merges=tok.merges,position_period=pos)
    teacher=model(c,p,8); teacher_digest=digest(teacher)
    groups=dict(old_training=TRAIN,old_heldout=TEST,new_poem=ROSE,fresh_hope=HOPE)
    before=evaluate(teacher,groups); hard=soft=q; hs=initialize_state(q); ss=initialize_state(q)
    rng=random.Random(9002); corpora=[tok.encode(TRAIN),tok.encode(LAMB)]
    for i in range(updates):
        a=corpora[i%2]; j=rng.randrange(len(a)-8); x,y=a[j:j+8],a[j+1:j+9]
        hard,hs,_,_=hard_step(C,hard,hs,x,y,lr=.0005,position_period=period)
        soft,ss,_,_=soft_step(C,soft,ss,c,p,x,y,lr=.0005,position_period=period,teacher_period=8,alpha=.8 if i%2==0 else 0.)
    assert digest(teacher)==teacher_digest
    def summary(m): return {k:{'correct':v['correct'],'tokens':v['tokens'],'perplexity':math.exp(v['nll']),'nll':v['nll']} for k,v in m.items()}
    out=dict(seed=9002,updates=updates,alpha_old=.8,temperature=2.,lr=.0005,teacher_digest=teacher_digest,baseline=summary(before),arms={})
    for name,w,s in [('hard',hard,hs),('distilled',soft,ss)]:
        m=model(C,w,period); after=evaluate(m,groups); gate=decide(before,after,['old_training','old_heldout'],'new_poem')
        payload=dict(model=m,optimizer=s,rng=rng.getstate(),updates=updates); Path(f'experimental090-{name}.json').write_bytes(canonical(dict(payload=payload,sha256=digest(payload))))
        out['arms'][name]=dict(metrics=summary(after),gate=gate,model_digest=digest(m))
    return out
if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
