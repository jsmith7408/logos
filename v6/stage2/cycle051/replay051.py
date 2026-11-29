"""Replay original datasets into a new registry; never overwrite an existing registry."""
import os
import tempfile
from pathlib import Path
from benchmark050 import evaluate

def replay(paths, destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    paths = list(paths)
    if not 1 <= len(paths) <= 256:
        raise ValueError('invalid dataset count')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        candidate = Path(tmp) / 'registry.sqlite'
        reports = [evaluate(path, candidate) for path in paths]
        if any(r['passed'] != r['total'] for r in reports):
            raise ValueError('dataset evaluation failed')
        os.link(candidate, destination)
    return reports
