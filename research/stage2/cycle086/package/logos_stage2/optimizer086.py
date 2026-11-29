"""Native Adam with global clipping and resumable state."""
import hashlib,json,math,os,random,tempfile
from pathlib import Path
from .language085 import canonical,validate
from .transformer084 import forward,cross_entropy

def initialize_state(p):
    return {'t':0,**{k:{n:[[0. for _ in r] for r in a] for n,a in p.items()} for k in ('m','v')}}

def validate_state(p,s):
    if type(s) is not dict or set(s)!={'t','m','v'} or type(s['t']) is not int or not 0<=s['t']<2**53: raise ValueError('optimizer schema')
    for k in ('m','v'):
        if type(s[k]) is not dict or set(s[k])!=set(p): raise ValueError('optimizer keys')
        for n,a in p.items():
            b=s[k][n]
            if type(b) is not list or len(b)!=len(a): raise ValueError('optimizer shape')
            for r,z in zip(a,b):
                if type(z) is not list or len(z)!=len(r) or any(type(x) not in (int,float) or not math.isfinite(x) or (k=='v' and x<0) for x in z): raise ValueError('optimizer value')

def update(p,s,g,*,lr=.003,clip=1.):
    validate_state(p,s)
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<=0 for x in (lr,clip)): raise ValueError('hyperparameters')
    if type(g) is not dict or set(g)!=set(p): raise ValueError('gradient keys')
    norm=0.
    for k in sorted(p):
        a=p[k]
        if type(g[k]) not in (list,tuple) or len(g[k])!=sum(map(len,a)) or any(type(x) not in (int,float) or not math.isfinite(x) for x in g[k]): raise ValueError('gradient shape/value')
        for x in g[k]: norm=math.hypot(norm,x)
    if not math.isfinite(norm): raise ValueError('norm overflow')
    scale=min(1.,clip/norm) if norm else 1.; t=s['t']+1; nxt=initialize_state(p); nxt['t']=t; out={}
    for k in sorted(p):
        a=p[k]
        out[k]=[]; j=0
        for i,row in enumerate(a):
            r=[]
            for h,w in enumerate(row):
                x=g[k][j]*scale; j+=1
                m=.9*s['m'][k][i][h]+.1*x; v=.999*s['v'][k][i][h]+.001*x*x
                z=w-lr*(m/(1-.9**t))/(math.sqrt(v/(1-.999**t))+1e-8)
                if not all(map(math.isfinite,(m,v,z))): raise ValueError('nonfinite update')
                nxt['m'][k][i][h]=m; nxt['v'][k][i][h]=v; r.append(z)
            out[k].append(r)
    return out,nxt,norm

def step(p,s,ids,targets,**kw):
    logits,nodes=forward(p,ids); loss=cross_entropy(logits,targets); g=loss.backward()
    q,z,n=update(p,s,{k:g[v] for k,v in nodes.items()},**kw)
    return q,z,loss.data[0],n

def _validate(x):
    if type(x) is not dict or set(x)!={'model','optimizer','rng','config','corpus_sha256'}: raise ValueError('schema')
    tok,p=validate(x['model']); validate_state(p,x['optimizer']); r=random.Random(); a=x['rng']
    if type(a) not in (list,tuple) or len(a)!=3 or type(a[1]) not in (list,tuple): raise ValueError('rng schema')
    r.setstate((a[0],tuple(a[1]),a[2])); c=x['config']; d=x['corpus_sha256']
    if type(c) is not dict or set(c)!={'lr','clip','window'} or any(type(c[k]) not in (int,float) or not math.isfinite(c[k]) or c[k]<=0 for k in ('lr','clip')) or type(c['window']) is not int or c['window']<1: raise ValueError('config')
    if type(d) is not str or len(d)!=64 or any(v not in '0123456789abcdef' for v in d): raise ValueError('corpus digest')
    return tok,p,x['optimizer'],r,c,d,x['model']['steps']

def save_training(path,tok,p,s,rng,config,digest,steps):
    x={'model':dict(version=1,merges=tok.merges,weights=p,steps=steps),'optimizer':s,'rng':rng.getstate(),'config':config,'corpus_sha256':digest}
    _validate(x); h=hashlib.sha256(canonical(x)).hexdigest(); raw=canonical({'payload':x,'sha256':h}); path=Path(path); fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.training-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return h

def load_training(path,max_bytes=32000000):
    if type(max_bytes) is not int or max_bytes<1: raise ValueError('checkpoint budget')
    with open(path,'rb') as f: raw=f.read(max_bytes+1)
    if len(raw)>max_bytes: raise ValueError('checkpoint budget')
    def pairs(items):
        d={}
        for k,v in items:
            if k in d: raise ValueError('duplicate key')
            d[k]=v
        return d
    x=json.loads(raw,object_pairs_hook=pairs)
    if type(x) is not dict or set(x)!={'payload','sha256'} or hashlib.sha256(canonical(x['payload'])).hexdigest()!=x['sha256']: raise ValueError('checkpoint checksum')
    return _validate(x['payload'])
