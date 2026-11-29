"""Conservative arithmetic equivalence fingerprint; not general semantic equivalence."""
import hashlib,json,re
from fractions import Fraction

def fingerprint(request):
    r=request
    if type(r) is dict and set(r)=={'operation','input'} and r['operation'] in ('add','subtract','multiply','divide') and type(r['input']) is list and len(r['input'])==2:
        try:
            values=[]
            for x in r['input']:
                if type(x) is int and x.bit_length()<=4096: pass
                elif type(x) is str and len(x)<=256 and re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',x): pass
                else: raise ValueError()
                values.append(str(Fraction(x)))
            if r['operation'] in ('add','multiply'): values.sort()
            r={'operation':r['operation'],'input':values}
        except (ValueError,ZeroDivisionError): pass
    return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
