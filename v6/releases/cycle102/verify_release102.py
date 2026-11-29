"""Verify every wheel RECORD digest and size before installation."""
import base64, csv, hashlib, io, sys, zipfile

def verify(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError('duplicate wheel member')
        record, = [n for n in names if n.endswith('.dist-info/RECORD')]
        rows = list(csv.reader(io.StringIO(z.read(record).decode())))
        if len(rows) != len(names) or {r[0] for r in rows} != set(names):
            raise ValueError('incomplete RECORD')
        for name, digest, size in rows:
            if name == record:
                if digest or size: raise ValueError('invalid RECORD self entry')
                continue
            data = z.read(name)
            expected = 'sha256=' + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
            if digest != expected or size != str(len(data)):
                raise ValueError('wheel member mismatch: ' + name)
        return len(rows)-1

if __name__ == '__main__':
    print(f'{verify(sys.argv[1])} wheel members verified')
