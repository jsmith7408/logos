import json
import pytest
from logos_stage2.language085 import BPE,save,load,continue_text
from logos_stage2.transformer084 import initialize,forward,step

@pytest.mark.parametrize('text',['','hello hello hello','λόγος 神 🐈','\x00\n\t','a'*99,'abcabcabc'])
def test_roundtrip(text):
    t=BPE.fit(text); assert t.decode(t.encode(text))==text
    assert t.decode(t.encode('new 🧠'))=='new 🧠'
    assert t.merges==BPE.fit(text).merges


def test_merge_order():
    t=BPE.fit('abababab',2); assert t.merges==((97,98),(256,256)); assert t.encode('abab')==[257]
    assert t.decode([257])=='abab'

@pytest.mark.parametrize('merges',[[(256,0)],[(0,True)],[(0,1),(0,1)],[1]])
def test_bad_merges(merges):
    with pytest.raises(ValueError): BPE(merges)


def test_expansion_budget():
    with pytest.raises(ValueError,match='budget'): BPE([(97,97)]+[(i,i) for i in range(256,280)])
    with pytest.raises(ValueError,match='budget'): BPE.fit('abc'*100,32,budget=2)


def test_snapshot_resume(tmp_path):
    t=BPE.fit('hello hello'); p=initialize(vocab=len(t.tokens)); x=t.encode('hello hello world'); path=tmp_path/'model.json'
    p,_=step(p,x[:-1],x[1:]); save(path,t,p,1); tt,q,n=load(path)
    assert (tt.merges,q,n)==(t.merges,p,1)
    assert forward(p,x)[0].data==forward(q,x)[0].data
    assert step(p,x[:-1],x[1:])==step(q,x[:-1],x[1:])
    assert continue_text(t,p,'hello',2)==continue_text(tt,q,'hello',2)
    with pytest.raises(ValueError): load(path,max_bytes=10)
    obj=json.loads(path.read_text()); obj['payload']['steps']=2; path.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match='checksum'): load(path)


def test_invalid_save_preserves_checkpoint(tmp_path):
    t=BPE(); p=initialize(vocab=256); path=tmp_path/'model.json'; save(path,t,p,0); old=path.read_bytes()
    p['out'][0][0]=float('nan')
    with pytest.raises(ValueError): save(path,t,p,1)
    assert path.read_bytes()==old
    with pytest.raises(ValueError): save(path,t,{'emb':[],'ff1':[]},1)
    assert path.read_bytes()==old
