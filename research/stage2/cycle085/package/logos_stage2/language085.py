"""Native UTF-8 byte-pair tokenizer and atomic, checksummed model snapshots."""
import hashlib
import json
import math
import os
import tempfile
from collections import Counter
from pathlib import Path
from .transformer084 import generate


def merge(ids, pair, new):
    out=[]; i=0
    while i<len(ids):
        if i+1<len(ids) and (ids[i],ids[i+1])==pair:
            out.append(new); i+=2
        else:
            out.append(ids[i]); i+=1
    return out


class BPE:
    def __init__(self, merges=(), byte_budget=1000000):
        if type(merges) not in (list,tuple) or type(byte_budget) is not int or byte_budget<256:
            raise ValueError('merge input')
        if any(type(p) not in (list,tuple) for p in merges): raise ValueError('invalid merge')
        self.merges=tuple(tuple(p) for p in merges)
        byte_budget-=256
        self.tokens=[bytes([i]) for i in range(256)]
        seen=set()
        for p in self.merges:
            if len(p)!=2 or any(type(i) is not int or not 0<=i<len(self.tokens) for i in p) or p in seen:
                raise ValueError('invalid merge')
            byte_budget-=len(self.tokens[p[0]])+len(self.tokens[p[1]])
            if byte_budget<0: raise ValueError('token expansion budget')
            seen.add(p); self.tokens.append(self.tokens[p[0]]+self.tokens[p[1]])

    @classmethod
    def fit(cls, text, count=32, budget=1000000):
        if type(text) is not str or type(count) is not int or count<0 or type(budget) is not int or budget<1:
            raise ValueError('tokenizer input')
        ids=list(text.encode('utf-8')); pairs=[]
        for _ in range(count):
            budget-=2*len(ids)
            if budget<0: raise ValueError('tokenizer work budget')
            counts=Counter(zip(ids,ids[1:]))
            if not counts: break
            p=min(counts,key=lambda x:(-counts[x],x))
            if counts[p]<2: break
            ids=merge(ids,p,256+len(pairs)); pairs.append(p)
        return cls(pairs)

    def encode(self,text):
        if type(text) is not str: raise ValueError('text required')
        ids=list(text.encode('utf-8'))
        for i,p in enumerate(self.merges): ids=merge(ids,p,256+i)
        return ids

    def decode(self,ids,*,errors='strict'):
        if any(type(i) is not int or not 0<=i<len(self.tokens) for i in ids): raise ValueError('invalid token ID')
        return b''.join(self.tokens[i] for i in ids).decode('utf-8',errors=errors)


def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def validate(payload):
    if type(payload) is not dict or set(payload)!={'version','merges','weights','steps'} or type(payload['version']) is not int or payload['version']!=1 or type(payload['steps']) is not int or payload['steps']<0: raise ValueError('checkpoint schema')
    tok=BPE(payload['merges']); p=payload['weights']; v=len(tok.tokens)
    if type(p) is not dict or 'emb' not in p or 'ff1' not in p: raise ValueError('weights')
    if any(type(p[k]) is not list or not p[k] or type(p[k][0]) is not list or not p[k][0] for k in ('emb','ff1')): raise ValueError('weight shape')
    d=len(p['emb'][0]); h=len(p['ff1'][0])
    if d<2 or d%2 or h<1: raise ValueError('model dimensions')
    shapes={'emb':(v,d),'out':(d,v),'mix':(d,d),'ff1':(d,h),'ff2':(h,d),'b1':(1,h),'b2':(1,d)}
    for i in range(2):
        for k in 'qkv': shapes[f'{k}{i}']=(d,d//2)
    for i in (1,2):
        for k in ('g','beta'): shapes[f'{k}{i}']=(1,d)
    if set(p)!=set(shapes): raise ValueError('weight keys')
    for k,(m,n) in shapes.items():
        a=p[k]
        if type(a) is not list or len(a)!=m or any(type(r) is not list or len(r)!=n or any(type(x) not in (int,float) or not math.isfinite(x) for x in r) for r in a): raise ValueError('weight shape/value')
    return tok,p


def save(path,tok,weights,steps):
    payload=dict(version=1,merges=tok.merges,weights=weights,steps=steps)
    validate(payload); raw=canonical(payload)
    envelope=canonical(dict(payload=payload,sha256=hashlib.sha256(raw).hexdigest()))
    path=Path(path); fd,temp=tempfile.mkstemp(dir=path.parent,prefix='.checkpoint-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(envelope); f.flush(); os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp): os.unlink(temp)
    return hashlib.sha256(raw).hexdigest()


def load(path,max_bytes=16000000):
    if type(max_bytes) is not int or max_bytes<1: raise ValueError('checkpoint byte budget')
    with open(path,'rb') as f: raw=f.read(max_bytes+1)
    if len(raw)>max_bytes: raise ValueError('checkpoint byte budget')
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d: raise ValueError('duplicate key')
            d[k]=v
        return d
    obj=json.loads(raw,object_pairs_hook=pairs)
    if type(obj) is not dict or set(obj)!={'payload','sha256'} or hashlib.sha256(canonical(obj['payload'])).hexdigest()!=obj['sha256']: raise ValueError('checkpoint checksum')
    tok,p=validate(obj['payload']); return tok,p,obj['payload']['steps']


def continue_text(tok,p,prompt,count,*,budget=1000000):
    ids=tok.encode(prompt)
    return tok.decode(generate(p,ids,count,budget=budget),errors='replace')
