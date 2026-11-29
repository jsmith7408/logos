import json, random
from logos_stage2.transformer084 import initialize,forward,cross_entropy,step,generate


def sequence(start,direction,length):
    return [6 if direction==1 else 7]+[(start+i*direction)%6 for i in range(length-1)]


def metrics(p,rows):
    loss=0; correct=0; total=0; sequences=0
    for r in rows:
        x,_=forward(p,r[:-1]); targets=r[1:]; loss+=cross_entropy(x,targets).data[0]*len(targets)
        # First token after marker is unpredictable. Score only predictable positions.
        pred=[max(range(x.n),key=lambda j:x.data[i*x.n+j]) for i in range(1,x.m)]
        correct+=sum(a==b for a,b in zip(pred,targets[1:])); total+=len(pred)
        sequences+=generate(p,r[:2],len(r)-2)==r
    return dict(correct=correct,total=total,full_sequences_correct=sequences,sequences=len(rows),mean_loss_including_unpredictable_start=loss/sum(len(r)-1 for r in rows))


def train(updates=2500):
    p=initialize(); rng=random.Random(8402)
    train_rows=[sequence(s,d,l) for s in range(6) for d in [-1,1] for l in [3,4,5,6]]
    evaluation=[sequence(s,d,l) for s in range(6) for d in [-1,1] for l in [7,8,9]]
    before=metrics(p,evaluation)
    for _ in range(updates):
        r=rng.choice(train_rows); p,_=step(p,r[:-1],r[1:],.04)
    longer=[sequence(s,d,l) for s in range(6) for d in [-1,1] for l in [10,11,12]]
    return dict(longer=metrics(p,longer),seeds=[8401,8402],updates=updates,train_sequences=len(train_rows),parameters=sum(len(a)*len(a[0]) for a in p.values()),initial=before,final=metrics(p,evaluation),weights=p)


if __name__=='__main__': print(json.dumps(train(),sort_keys=True))
