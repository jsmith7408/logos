"""Reproducible XOR training demonstration using only the native autodiff engine."""
import random,json
from logos_stage2.autodiff082 import Tape


def train(seed=8201,epochs=600):
    rng=random.Random(seed)
    params=[[rng.uniform(-1,1) for _ in range(8)],[0.1]*4,[rng.uniform(-1,1) for _ in range(4)],[0.]]
    shapes=[(2,4),(1,4),(4,1),(1,1)]
    losses=[]
    for epoch in range(epochs+1):
        t=Tape(); x=t.tensor([[0,0],[0,1],[1,0],[1,1]]); y=t.tensor([[0],[1],[1],[0]])
        a,b,c,d=[t.tensor([p[i*n:(i+1)*n] for i in range(m)]) for p,(m,n) in zip(params,shapes)]
        pred=x.matmul(a).add(b).relu().matmul(c).add(d); loss=pred.mse(y)
        if epoch in (0,epochs): losses.append(loss.data[0])
        if epoch==epochs: break
        grads=loss.backward()
        params=[[v-.05*g for v,g in zip(p,grads[node])] for p,node in zip(params,(a,b,c,d))]
    return dict(seed=seed,epochs=epochs,initial_loss=losses[0],final_loss=losses[-1],predictions=pred.data,correct=sum((v>=.5)==bool(z) for v,z in zip(pred.data,[0,1,1,0])),parameters=params)


if __name__=='__main__': print(json.dumps(train(),sort_keys=True))
