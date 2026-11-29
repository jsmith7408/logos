"""Local transactional inference checkpoint registry; no caller-supplied metrics.
Trusted local filesystem/owner only; not a signature or hostile-user sandbox.
Optimizer snapshots remain separate, and rollback is explicit.
"""
import hashlib, json, math, sqlite3
from contextlib import closing, contextmanager
from .language085 import BPE, canonical
from .stacked087 import dimensions, parameter_count, shapes, forward
from .transformer084 import cross_entropy


def digest(x): return hashlib.sha256(canonical(x)).hexdigest()


def validate_model(m):
    if type(m) is not dict or set(m)!={'config','weights','merges','position_period'}: raise ValueError('model schema')
    c,p=m['config'],m['weights']; v,d,_,_,_=dimensions(c)
    if parameter_count(c)>1000000: raise ValueError('parameter budget')
    period=m['position_period']
    if type(period) is not int or period<1 or d%period or len(BPE(m['merges']).tokens)!=v: raise ValueError('tokenizer/position')
    if type(p) is not dict or set(p)!={k for k,_,_ in shapes(c)}: raise ValueError('weight keys')
    for k,a,b in shapes(c):
        z=p[k]
        if type(z) is not list or len(z)!=a or any(type(r) is not list or len(r)!=b or any(type(x) not in (int,float) or not math.isfinite(x) for x in r) for r in z): raise ValueError('weight shape/value')
    return json.loads(canonical(m))


def evaluate(m,groups,window=8,budget=100000000):
    tok=BPE(m['merges']); results={}; remaining=budget
    for name,text in sorted(groups.items()):
        ids=tok.encode(text); total=0.; hits=[]
        if len(ids)<2: raise ValueError('evaluation text too short')
        for i in range(0,len(ids)-1,window):
            y=ids[i+1:i+window+1]; x=ids[i:i+len(y)]
            a,_=forward(m['config'],m['weights'],x,budget=remaining,position_period=m['position_period'])
            total+=cross_entropy(a,y).data[0]*len(y); remaining=a.tape.remaining
            hits.extend(max(range(a.n),key=lambda j:a.data[k*a.n+j])==v for k,v in enumerate(y))
        results[name]={'tokens':len(hits),'correct':sum(hits),'nll':total/len(hits),'hits':hits}
    return results


def decide(old,new,protected,target):
    reasons=[]; lost={}
    for k in protected:
        a,b=old[k],new[k]
        lost[k]=sum(x and not y for x,y in zip(a['hits'],b['hits']))
        if lost[k]>3: reasons.append(k+':lost_predictions')
        if b['nll']>a['nll']+.05: reasons.append(k+':nll_regression')
    if new[target]['nll']>=old[target]['nll']: reasons.append(target+':no_improvement')
    return {'admit':not reasons,'reasons':reasons,'lost':lost}


class Registry:
    def __init__(self,path): self.path=path

    @contextmanager
    def tx(self):
        with closing(sqlite3.connect(self.path,timeout=10)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db

    def bootstrap(self,model,groups,protected,target):
        m=validate_model(model)
        if type(groups) is not dict or not groups or any(type(k) is not str or not k or type(v) is not str for k,v in groups.items()) or sum(len(v.encode()) for v in groups.values())>100000: raise ValueError('evaluation groups')
        if type(protected) is not list or not protected or any(type(k) is not str for k in protected) or len(set(protected))!=len(protected) or target in protected or set(groups)!=set(protected)|{target}: raise ValueError('policy groups')
        policy={'groups':groups,'protected':protected,'target':target}; mid=digest(m)
        evaluate(m,groups)
        with self.tx() as db:
            db.execute('CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY, body BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS state(slot INTEGER PRIMARY KEY CHECK(slot=1), active TEXT NOT NULL REFERENCES models(id), previous TEXT REFERENCES models(id), revision INTEGER NOT NULL, policy BLOB NOT NULL, policy_hash TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, body BLOB NOT NULL)')
            if db.execute('SELECT 1 FROM state').fetchone(): raise ValueError('already initialized')
            db.execute('INSERT INTO models VALUES(?,?)',(mid,canonical(m)))
            db.execute('INSERT INTO state VALUES(1,?,NULL,0,?,?)',(mid,canonical(policy),digest(policy)))
            self._audit(db,{'action':'bootstrap','active':mid,'revision':0})
        return mid,0

    def _audit(self,db,body): db.execute('INSERT INTO audit(body) VALUES(?)',(canonical(body),))

    def _state(self,db):
        a,p,r,raw,h=db.execute('SELECT active,previous,revision,policy,policy_hash FROM state WHERE slot=1').fetchone()
        policy=json.loads(raw)
        if digest(policy)!=h: raise ValueError('policy integrity')
        return a,p,r,policy

    def _model(self,db,mid):
        row=db.execute('SELECT body FROM models WHERE id=?',(mid,)).fetchone()
        if row is None: raise ValueError('unknown checkpoint')
        m=json.loads(row[0])
        if digest(m)!=mid: raise ValueError('model integrity')
        return validate_model(m)

    def active(self):
        with self.tx() as db:
            a,_,r,_=self._state(db); return a,r,self._model(db,a)

    def propose(self,model,expected,revision):
        m=validate_model(model); mid=digest(m)
        with self.tx() as db:
            a,_,r,policy=self._state(db)
            if (a,r)!=(expected,revision): raise ValueError('stale active revision')
            old=self._model(db,a)
            if old['merges']!=m['merges']: raise ValueError('tokenizer mismatch')
            b=evaluate(old,policy['groups']); c=evaluate(m,policy['groups'])
            decision=decide(b,c,policy['protected'],policy['target'])
            db.execute('INSERT OR IGNORE INTO models VALUES(?,?)',(mid,canonical(m)))
            self._model(db,mid)
            if decision['admit']:
                db.execute('UPDATE state SET active=?,previous=?,revision=? WHERE slot=1',(mid,a,r+1))
            result={**decision,'action':'admit' if decision['admit'] else 'reject','candidate':mid,'active':mid if decision['admit'] else a,'revision':r+int(decision['admit']),'baseline':b,'metrics':c}
            self._audit(db,result); return result

    def rollback(self,expected,revision):
        with self.tx() as db:
            a,p,r,_=self._state(db)
            if (a,r)!=(expected,revision): raise ValueError('stale active revision')
            if p is None: raise ValueError('no rollback checkpoint')
            self._model(db,p)
            db.execute('UPDATE state SET active=?,previous=NULL,revision=? WHERE slot=1',(p,r+1))
            self._audit(db,{'action':'rollback','active':p,'revision':r+1,'from':a}); return p,r+1

    def audit(self):
        with self.tx() as db: return [json.loads(x[0]) for x in db.execute('SELECT body FROM audit ORDER BY seq')]
