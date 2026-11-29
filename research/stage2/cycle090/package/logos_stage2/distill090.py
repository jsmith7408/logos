"""Frozen-teacher KL distillation over matching token IDs, native autodiff."""
import math
from .autodiff082 import Tensor
from .stacked087 import forward, parameter_count
from .optimizer086 import update


def objective(student, teacher, targets, *, alpha=.8, temperature=2.):
    if (student.m,student.n)!=(teacher.m,teacher.n): raise ValueError('logit shape')
    m,n=student.m,student.n
    if type(targets) is not list or len(targets)!=m or any(type(i) is not int or not 0<=i<n for i in targets): raise ValueError('targets')
    if type(alpha) not in (int,float) or not math.isfinite(alpha) or not 0<=alpha<=1 or type(temperature) not in (int,float) or not math.isfinite(temperature) or not 0<temperature<=100: raise ValueError('distillation parameters')
    student.tape.charge(20*m*n)
    def distribution(row,t):
        peak=max(row); z=[(v-peak)/t for v in row]; a=[math.exp(v) for v in z]; s=sum(a); ls=math.log(s)
        return [v/s for v in a],[v-ls for v in z]
    loss=0.; grads=[]
    for i,y in enumerate(targets):
        a=student.data[i*n:(i+1)*n]; b=teacher.data[i*n:(i+1)*n]
        hard,loghard=distribution(a,1.); p,lp=distribution(a,temperature); q,lq=distribution(b,temperature)
        if alpha<1: loss-=(1-alpha)*loghard[y]
        if alpha: loss+=alpha*temperature**2*sum(v*(u-w) for v,u,w in zip(q,lq,lp) if v)
        grads.extend(((1-alpha)*(hard[j]-int(j==y))+alpha*temperature*(p[j]-q[j]))/m for j in range(n))
    return Tensor(student.tape,1,1,[loss/m],(student,),lambda g:([v*g[0] for v in grads],))


def step(config,p,state,teacher_config,teacher,ids,targets,*,position_period=None,teacher_period=None,alpha=.8,temperature=2.,lr=.0005,budget=4000000):
    # Teacher has a separate tape, never a trainable parent of the objective.
    reference,_=forward(teacher_config,teacher,ids,budget,position_period=teacher_period)
    logits,nodes=forward(config,p,ids,reference.tape.remaining,position_period=position_period)
    loss=objective(logits,reference,targets,alpha=alpha,temperature=temperature)
    g=loss.backward(); logits.tape.charge(12*parameter_count(config))
    q,s,n=update(p,state,{k:g[node] for k,node in nodes.items()},lr=lr,clip=1.)
    return q,s,loss.data[0],n

