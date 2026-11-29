import hashlib
import pytest
from verify108 import verify

def test_manifest(tmp_path):
    (tmp_path / 'a').write_bytes(b'abc')
    line = hashlib.sha256(b'abc').hexdigest() + '  a'
    assert verify(tmp_path, line) == 1
    for bad in ('', line+'\n'+line, line.replace('  a','  ../a'), '0'*64+'  a'):
        with pytest.raises(ValueError):
            verify(tmp_path, bad)
