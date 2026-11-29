"""Native matrix reverse-mode autodiff; no external numerical or AI library."""
import math


class Tape:
    def __init__(self, budget=1000000):
        if type(budget) is not int or budget < 1:
            raise ValueError('invalid budget')
        self.remaining = budget

    def charge(self, n):
        if n > self.remaining:
            raise ValueError('tensor work budget exhausted')
        self.remaining -= n

    def tensor(self, rows):
        if not isinstance(rows, (list, tuple)) or not rows or not isinstance(rows[0], (list, tuple)) or not rows[0]:
            raise ValueError('nonempty matrix required')
        m, n = len(rows), len(rows[0])
        self.charge(m*n)
        if any(not isinstance(r,(list,tuple)) or len(r)!=n or any(type(x) not in (int,float) for x in r) for r in rows):
            raise ValueError('invalid matrix')
        return Tensor(self,m,n,[float(x) for r in rows for x in r])


class Tensor:
    def __init__(self,tape,m,n,data,parents=(),pullback=None):
        if not all(map(math.isfinite,data)):
            raise ValueError('nonfinite tensor')
        self.tape,self.m,self.n=tape,m,n
        self.data=tuple(data)
        self.parents,self.pullback=parents,pullback

    def _pair(self,b):
        if not isinstance(b,Tensor) or b.tape is not self.tape:
            raise ValueError('same tape required')

    def add(self,b):
        self._pair(b)
        if self.n!=b.n or b.m not in (1,self.m):
            raise ValueError('shape mismatch')
        self.tape.charge(len(self.data))
        def pull(g):
            bg=[0.]*len(b.data)
            for i,x in enumerate(g): bg[i%len(bg)]+=x
            return g,bg
        return Tensor(self.tape,self.m,self.n,[x+b.data[i%len(b.data)] for i,x in enumerate(self.data)],(self,b),pull)

    def matmul(self,b):
        self._pair(b)
        if self.n!=b.m: raise ValueError('shape mismatch')
        m,k,n=self.m,self.n,b.n
        self.tape.charge(m*k*n)
        out=[sum(self.data[i*k+h]*b.data[h*n+j] for h in range(k)) for i in range(m) for j in range(n)]
        def pull(g):
            self.tape.charge(2*m*k*n)
            return ([sum(g[i*n+j]*b.data[h*n+j] for j in range(n)) for i in range(m) for h in range(k)],
                    [sum(self.data[i*k+h]*g[i*n+j] for i in range(m)) for h in range(k) for j in range(n)])
        return Tensor(self.tape,m,n,out,(self,b),pull)

    def relu(self):
        self.tape.charge(len(self.data))
        return Tensor(self.tape,self.m,self.n,[max(0.,x) for x in self.data],(self,),lambda g:([v if x>0 else 0. for x,v in zip(self.data,g)],))

    def mse(self,b):
        self._pair(b)
        if (self.m,self.n)!=(b.m,b.n): raise ValueError('shape mismatch')
        self.tape.charge(len(self.data))
        d=[a-z for a,z in zip(self.data,b.data)]; n=len(d)
        return Tensor(self.tape,1,1,[sum(x*x for x in d)/n],(self,b),lambda g:([2*x*g[0]/n for x in d],[-2*x*g[0]/n for x in d]))

    def backward(self):
        """Fresh gradients, iterative topological traversal, shared-node accumulation."""
        if (self.m,self.n)!=(1,1): raise ValueError('scalar objective required')
        order=[]; seen=set(); stack=[(self,False)]
        while stack:
            node,done=stack.pop()
            self.tape.charge(1)
            if done: order.append(node); continue
            if node in seen: continue
            seen.add(node); stack.append((node,True))
            stack.extend((p,False) for p in node.parents)
        grads={self:[1.]}
        for node in reversed(order):
            g=grads[node]
            if node.pullback is None: continue
            self.tape.charge(sum(len(p.data) for p in node.parents))
            for p,pg in zip(node.parents,node.pullback(g)):
                dest=grads.setdefault(p,[0.]*len(p.data))
                for i,x in enumerate(pg):
                    dest[i]+=x
                    if not math.isfinite(dest[i]): raise ValueError('nonfinite gradient')
        return {p:tuple(g) for p,g in grads.items()}
