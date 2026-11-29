"""Evaluate inherited candidates against fixed development groups; no deployment."""
import json, pathlib
from logos_stage2.optimizer086 import load_training
from logos_stage2.registry089 import Registry
from logos_stage2.language085 import canonical
from train_language085 import TRAIN,TEST
from train_optimizer086 import ROSE

def main():
    tok,p,*_=load_training('checkpoint086.json')
    base=dict(config=dict(vocab=len(tok.tokens),width=8,heads=2,hidden=12,depth=1),weights={k if k in ('emb','out') else '0.'+k:v for k,v in p.items()},merges=tok.merges,position_period=8)
    groups=dict(old_training=TRAIN,old_heldout=TEST,new_poem=ROSE)
    results={}
    for name in ('small','expanded','continuation087'):
        path=pathlib.Path(f'registry089-{name}.sqlite'); path.unlink(missing_ok=True)
        reg=Registry(path); a,r=reg.bootstrap(base,groups,['old_training','old_heldout'],'new_poem')
        if name=='continuation087':
            x=json.loads(pathlib.Path('experimental087-continuation.json').read_text())['payload']; candidate={**base,'weights':{k if k in ('emb','out') else '0.'+k:v for k,v in x['weights'].items()}}
        else:
            x=json.loads(pathlib.Path(f'experimental088-{name}.json').read_text())['payload']; candidate={k:x[k] for k in ('config','weights','merges','position_period')}
        result=reg.propose(candidate,a,r); results[name]={k:result[k] for k in ('admit','reasons','lost','active','revision')}
        results[name]['metrics']={k:{i:v for i,v in m.items() if i!='hits'} for k,m in result['metrics'].items()}
        if result['admit']:
            assert reg.rollback(result['active'],result['revision'])==(a,2)
        assert reg.active()[0]==a
    print(json.dumps(results,sort_keys=True))
if __name__=='__main__': main()
