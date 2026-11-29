import copy, random, json
import pytest
from logos_stage2.optimizer086 import initialize_state,update,step,save_training,load_training
from logos_stage2.language085 import BPE
from logos_stage2.transformer084 import initialize

def test_first_update_and_clip():
    p={'w':[[1.,2.]]}; s=initialize_state(p); before=copy.deepcopy(s)
    q,t,n=update(p,s,{'w':[3.,4.]},lr=.01,clip=1.)
    assert n==5 and t['t']==1 and s==before
    assert t['m']['w'][0]==pytest.approx([.06,.08])
    assert t['v']['w'][0]==pytest.approx([.00036,.00064])
    assert q['w'][0]==pytest.approx([.99,1.99])

def test_second_update_reference():
    p={'w':[[0.]]}; s=initialize_state(p)
    p,s,_=update(p,s,{'w':[.2]}); p,s,_=update(p,s,{'w':[-.4]})
    m=.9*.02-.04; v=.999*.00004+.001*.16
    assert s['m']['w'][0][0]==pytest.approx(m)
    assert p['w'][0][0]==pytest.approx(-.003*.2/(.2+1e-8)-.003*(m/(1-.9**2))/((v/(1-.999**2))**.5+1e-8))

@pytest.mark.parametrize('g',[{}, {'w':[1,2]}, {'w':[float('nan')]}, {'w':[True]}])
def test_bad_gradient(g):
    p={'w':[[0.]]}
    with pytest.raises(ValueError): update(p,initialize_state(p),g)

@pytest.mark.parametrize('kw',[{'clip':0},{'lr':-1},{'lr':float('inf')}])
def test_bad_hyperparameters(kw):
    p={'w':[[0.]]}
    with pytest.raises(ValueError): update(p,initialize_state(p),{'w':[1]},**kw)

def test_resume_exact(tmp_path):
    tok=BPE(); p=initialize(vocab=256,width=4,hidden=4); s=initialize_state(p); rng=random.Random(8602); ids=tok.encode('a small test of checkpoint state'); c={'lr':.003,'clip':1.,'window':4}
    def tick(p,s,r):
        i=r.randrange(len(ids)-4); return step(p,s,ids[i:i+4],ids[i+1:i+5])[:2]
    p,s=tick(p,s,rng); path=tmp_path/'state.json'; save_training(path,tok,p,s,rng,c,'a'*64,1)
    tt,q,z,r,cc,d,n=load_training(path)
    assert (tt.merges,q,z,r.getstate(),cc,d,n)==(tok.merges,p,s,rng.getstate(),c,'a'*64,1)
    assert tick(p,s,rng)==tick(q,z,r)
    original=path.read_bytes(); s['v']['emb'][0][0]=-1
    with pytest.raises(ValueError): save_training(path,tok,p,s,rng,c,'a'*64,1)
    assert path.read_bytes()==original
    data=json.loads(original); data['payload']['model']['steps']=2; path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='checksum'): load_training(path)
    with pytest.raises(ValueError,match='budget'): load_training(path,max_bytes=1)
