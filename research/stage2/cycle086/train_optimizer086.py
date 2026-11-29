"""Matched continuation experiment using the inherited vocabulary and weights."""
import hashlib,json,math,random
from collections import Counter
from train_language085 import TRAIN,TEST,metrics
from logos_stage2.language085 import load,continue_text
from logos_stage2.transformer084 import step as sgd
from logos_stage2.optimizer086 import initialize_state,step,save_training,load_training
# Public-domain William Blake, The Lamb (poets.org/poem/lamb), transcribed.
LAMB="""Little Lamb who made thee
Dost thou know who made thee
Gave thee life & bid thee feed.
By the stream & o'er the mead;
Gave thee clothing of delight,
Softest clothing wooly bright;
Gave thee such a tender voice,
Making all the vales rejoice!
Little Lamb who made thee
Dost thou know who made thee
Little Lamb I'll tell thee,
Little Lamb I'll tell thee!
He is called by thy name,
For he calls himself a Lamb:
He is meek & he is mild,
He became a little child:
I a child & thou a lamb,
We are called by his name.
Little Lamb God bless thee.
Little Lamb God bless thee.
"""
# Separate public-domain poem: The Sick Rose (poets.org/poem/sick-rose).
ROSE="""O Rose thou art sick.
The invisible worm,
That flies in the night
In the howling storm:
Has found out thy bed
Of crimson joy:
And his dark secret love
Does thy life destroy.
"""

def baseline(train,test,vocab):
    pairs=Counter(zip(train,train[1:])); counts=Counter(train[:-1]); un=Counter(train[1:]); n=len(train)-1
    def score(bigram):
        total=0.; correct=0
        for a,b in zip(test,test[1:]):
            def prob(k): return (pairs[a,k]+1)/(counts[a]+vocab) if bigram else (un[k]+1)/(n+vocab)
            total-=math.log(prob(b)); correct+=max(range(vocab),key=prob)==b
        return {'tokens':len(test)-1,'correct':correct,'perplexity':math.exp(total/(len(test)-1))}
    return {'unigram':score(False),'bigram':score(True)}

def run(updates=180):
    tok,p,base=load('checkpoint085.json'); corpus=TRAIN+LAMB; ids=tok.encode(corpus); old=tok.encode(TEST); new=tok.encode(ROSE); config={'lr':.003,'clip':1.,'window':8}; digest=hashlib.sha256(corpus.encode()).hexdigest()
    rng=random.Random(8601); a=b=p; state=initialize_state(p); clipped=0
    for i in range(updates):
        j=rng.randrange(len(ids)-8); x,y=ids[j:j+8],ids[j+1:j+9]
        a,state,_,norm=step(a,state,x,y,lr=config['lr'],clip=config['clip']); clipped+=norm>config['clip']; b,_=sgd(b,x,y,.035)
        if i+1==updates//2:
            save_training('checkpoint086-mid.json',tok,a,state,rng,config,digest,base+i+1)
            tt,aa,ss,rr,cc,dd,nn=load_training('checkpoint086-mid.json'); assert (tt.merges,aa,ss,rr.getstate(),cc,dd,nn)==(tok.merges,a,state,rng.getstate(),config,digest,base+i+1)
            a,state,rng=aa,ss,rr
    save_training('checkpoint086.json',tok,a,state,rng,config,digest,base+updates)
    def measure(q): return {'old_heldout':metrics(q,old),'new_poem':metrics(q,new),'old_training':metrics(q,tok.encode(TRAIN))}
    return {'updates_per_arm':updates,'seed':8601,'train_bytes':len(corpus.encode()),'train_tokens':len(ids),'vocab':len(tok.tokens),'clipped_updates':clipped,'start':measure(p),'adam':measure(a),'sgd':measure(b),'baseline_old':baseline(ids,old,len(tok.tokens)),'baseline_new':baseline(ids,new,len(tok.tokens)),'adam_generation':continue_text(tok,a,'What the ',12,budget=4000000)}

if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
