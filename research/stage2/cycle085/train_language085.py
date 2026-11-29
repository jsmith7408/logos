"""Small public-domain text experiment; tokenizer fitted only on training lines."""
import json, math, random
from pathlib import Path
from logos_stage2.language085 import BPE,save,load,continue_text
from logos_stage2.transformer084 import initialize,forward,cross_entropy,step
TRAIN="""Tyger Tyger, burning bright,
In the forests of the night;
What immortal hand or eye,
Could frame thy fearful symmetry?
In what distant deeps or skies.
Burnt the fire of thine eyes?
On what wings dare he aspire?
What the hand, dare seize the fire?
And what shoulder, & what art,
Could twist the sinews of thy heart?
And when thy heart began to beat,
What dread hand? & what dread feet?
What the hammer? what the chain,
In what furnace was thy brain?
What the anvil? what dread grasp,
Dare its deadly terrors clasp!
"""
TEST="""When the stars threw down their spears
And water'd heaven with their tears:
Did he smile his work to see?
Did he who made the Lamb make thee?
"""

def metrics(p,ids):
    nll=correct=0; count=0
    for i in range(0,len(ids)-1,8):
        x=ids[i:i+8]; y=ids[i+1:i+9]; x=x[:len(y)]
        logits,_=forward(p,x); nll+=cross_entropy(logits,y).data[0]*len(y)
        for j,target in enumerate(y): correct+=max(range(logits.n),key=lambda k:logits.data[j*logits.n+k])==target
        count+=len(y)
    return dict(tokens=count,correct=correct,nll=nll/count,perplexity=math.exp(nll/count))

def run(updates=600):
    t=BPE.fit(TRAIN,32); a=t.encode(TRAIN); b=t.encode(TEST); p=initialize(vocab=len(t.tokens),width=8,hidden=12,seed=8501); rng=random.Random(8502)
    before=metrics(p,b)
    for _ in range(updates):
        i=rng.randrange(len(a)-8); p,_=step(p,a[i:i+8],a[i+1:i+9],.035)
    digest=save('checkpoint085.json',t,p,updates); t2,p2,s=load('checkpoint085.json'); assert p==p2 and t.merges==t2.merges and s==updates
    return dict(seeds=[8501,8502],updates=updates,vocab=len(t.tokens),train_bytes=len(TRAIN.encode()),train_tokens=len(a),test_bytes=len(TEST.encode()),parameters=sum(len(x)*len(x[0]) for x in p.values()),before=before,after=metrics(p,b),train=metrics(p,a),checkpoint_sha256=digest,generation=continue_text(t2,p2,'What the ',12,budget=4000000))

if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
