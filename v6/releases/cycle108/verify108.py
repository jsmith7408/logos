import hashlib
from pathlib import Path

def verify(root, manifest):
    root = Path(root).resolve()
    seen = set()
    for line in manifest.splitlines():
        digest, name = line.split('  ', 1)
        p = (root / name).resolve()
        if not p.is_relative_to(root) or p in seen or not p.is_file():
            raise ValueError('invalid manifest member')
        seen.add(p)
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError('digest mismatch')
    if not seen:
        raise ValueError('empty manifest')
    return len(seen)
