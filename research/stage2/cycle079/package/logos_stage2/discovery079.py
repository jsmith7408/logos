"""Bounded exact sequence discovery; consensus over a declared model family.

Models: Newton polynomials of degree 0..2 and periods 2..4. Fit on the
minimum prefix, reject on the remaining observations. At least one survivor
must have two validation observations; every survivor must agree on the next
value. No empirical confidence or unrestricted sequence prediction is claimed.
"""
from fractions import Fraction
from .stage2_budget028 import charge


def candidates(values, number):
    if type(values) is not list or not 1 <= len(values) <= 32:
        raise ValueError('sequence bound')
    def bounded(x):
        charge()
        if max(x.numerator.bit_length(), x.denominator.bit_length()) > 512:
            raise ValueError('fraction bound')
        return x
    ys = [bounded(number(v)) for v in values]
    n = len(ys)
    survivors = []
    def consider(family, parameters, fit_size, predict):
        for i in range(fit_size, n):
            if bounded(predict(i)) != ys[i]:
                return
        survivors.append((family, parameters, n-fit_size, bounded(predict(n))))
    a = ys[0]
    consider('constant', 1, 1, lambda i: a)
    if n >= 2:
        d = bounded(ys[1]-a)
        if d:
            consider('linear', 2, 2, lambda i: a+d*i)
        if n >= 3:
            e = bounded(ys[2]-ys[1]-d)
            if e:
                consider('quadratic', 3, 3, lambda i: a+d*i+e*Fraction(i*(i-1), 2))
    for p in range(2, min(4, n)+1):
        pattern = ys[:p]
        # Remove redundant periodic encodings of a smaller exact period.
        if any(p % k == 0 and all(pattern[i] == pattern[i%k] for i in range(p)) for k in range(1,p)):
            continue
        consider('periodic', p, p, lambda i: pattern[i%p])
    return survivors


def evaluate(data, number):
    if type(data) is not dict or set(data) != {'observations'}:
        raise ValueError('discovery schema')
    models = candidates(data['observations'], number)
    if not any(validation >= 2 for _, _, validation, _ in models):
        raise ValueError('insufficient validation evidence')
    predictions = {prediction for _, _, _, prediction in models}
    if len(predictions) != 1:
        raise ValueError('competing predictions')
    return {'status': 'solved', 'value': str(predictions.pop()), 'confidence': None}
