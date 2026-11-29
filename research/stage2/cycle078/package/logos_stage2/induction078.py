"""Finite Bayesian induction over explicitly supplied binary hypotheses.

Observations are conditionally independent given a hypothesis with shared
symmetric noise. Predict a latent (not noisy) binary label. No claim of
calibrated empirical confidence or exhaustive hypothesis discovery is made.
"""
from fractions import Fraction
from .stage2_budget028 import charge


def evaluate(data, number):
    if type(data) is not dict or set(data) != {'observations', 'hypotheses', 'noise'}:
        raise ValueError('induction schema')
    observations, hypotheses = data['observations'], data['hypotheses']
    if type(observations) is not list or len(observations) > 32 or any(type(x) is not bool for x in observations):
        raise ValueError('observations')
    if type(hypotheses) is not list or not 1 <= len(hypotheses) <= 16:
        raise ValueError('hypothesis bound')
    def bounded(x):
        charge()
        if max(x.numerator.bit_length(), x.denominator.bit_length()) > 512:
            raise ValueError('fraction bound')
        return x
    noise = bounded(number(data['noise']))
    if not 0 <= noise < Fraction(1, 2):
        raise ValueError('noise bound')
    total = Fraction(0)
    positive = Fraction(0)
    for h in hypotheses:
        charge()
        if type(h) is not dict or set(h) != {'prior', 'predictions', 'query'}:
            raise ValueError('hypothesis schema')
        predictions = h['predictions']
        if type(predictions) is not list or len(predictions) != len(observations) or any(type(x) is not bool for x in predictions) or type(h['query']) is not bool:
            raise ValueError('prediction schema')
        weight = bounded(number(h['prior']))
        if weight < 0:
            raise ValueError('negative prior')
        for actual, predicted in zip(observations, predictions):
            weight = bounded(weight * (1 - noise if actual == predicted else noise))
        total = bounded(total + weight)
        if h['query']:
            positive = bounded(positive + weight)
    if not total:
        raise ValueError('zero evidence mass')
    return {'status': 'solved', 'value': str(bounded(positive / total)), 'confidence': None}
