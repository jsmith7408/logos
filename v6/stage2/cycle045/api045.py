"""Preflight raw JSON before spawning the bounded native worker."""
from .api040 import dispatch as legacy_dispatch
from .api040 import run as worker_run, fail
from .stage2_guard019 import decode

def run(source, limit=1000000):
    try:
        if type(source) is not str or len(source)>65536 or len(source.encode('utf-8'))>65536:
            return fail()
        req=decode(source)
        if type(req) is not dict or set(req)!={'operation','input'}:
            return fail()
    except (ValueError, TypeError, RecursionError):
        return fail()
    return worker_run(source,limit)

def dispatch(req, limit=1000000):
    return legacy_dispatch(req,limit)
