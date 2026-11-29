from pathlib import Path
import zipfile
import pytest
from verify_release102 import verify

WHEEL = next(Path(__file__).parent.glob('release102/*.whl'))

def test_valid():
    assert verify(WHEEL) > 0

def test_tampered(tmp_path):
    target = tmp_path / 'bad.whl'
    with zipfile.ZipFile(WHEEL) as src, zipfile.ZipFile(target, 'w') as dst:
        for name in src.namelist():
            dst.writestr(name, src.read(name) + (b'x' if name == 'logos_native/__init__.py' else b''))
    with pytest.raises(ValueError, match='member mismatch'):
        verify(target)
