"""Synthetic key/value retrieval with unseen examples and sequence lengths."""
import json, random
from logos_stage2.autodiff082 import Tape
from logos_stage2.attention083 import embedding, attention


def dataset(seed,count,lengths):
    rng=random.Random(seed)
    rows=[]
    for _ in range(count):
        n=rng.choice(lengths); ids=rng.sample(range(6),n)
        vals=[rng.choice([-1.,1.]) for _ in ids]; query=rng.choice(ids)
        rows.append((ids,vals,query,vals[ids.index(query)]))
    return rows


def forward(params,row):
    ids,vals,query,target=row
    t=Tape(); e=t.tensor([params[0][i:i+4] for i in range(0,24,4)])
    q=t.tensor([params[1][i:i+4] for i in range(0,16,4)])
    k=t.tensor([params[2][i:i+4] for i in range(0,16,4)])
    v=t.tensor([[x] for x in vals]); target=t.tensor([[target]])
    out,weights=attention(embedding(e,[query]).matmul(q),embedding(e,ids).matmul(k),v)
    return out.mse(target),out,weights,(e,q,k)


def metrics(params,rows):
    loss=correct=uniform=selected=0
    for row in rows:
        l,out,w,_=forward(params,row); loss+=l.data[0]
        target=row[-1]; correct+=(out.data[0]>=0)==(target>=0)
        uniform+=(sum(row[1])>=0)==(target>=0)
        selected+=w.data.index(max(w.data))==row[0].index(row[2])
    return dict(count=len(rows),mse=loss/len(rows),correct=correct,uniform_correct=uniform,key_selected=selected)


def train():
    rng=random.Random(8301)
    params=[[rng.uniform(-.6,.6) for _ in range(n)] for n in (24,16,16)]
    train_rows=dataset(8302,300,[3]); test_rows=dataset(8303,200,[4,5,6])
    initial=metrics(params,test_rows)
    for _ in range(12):
        rng.shuffle(train_rows)
        for row in train_rows:
            loss,_,_,nodes=forward(params,row); grads=loss.backward()
            params=[[v-.025*g for v,g in zip(p,grads[node])] for p,node in zip(params,nodes)]
    return dict(seeds=[8301,8302,8303],epochs=12,train_rows=300,parameters=params,initial=initial,final=metrics(params,test_rows))


if __name__=='__main__': print(json.dumps(train(),sort_keys=True))
