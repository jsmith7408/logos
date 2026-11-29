"""Strict adapter for externally supplied simple integer addition examples."""
import re


def adapt(examples, source):
    """Preserve source targets; translate only explicit nonnegative addition."""
    if type(examples) is not list or not 1 <= len(examples) <= 256:
        raise ValueError('invalid example count')
    if type(source) is not str or not source.strip():
        raise ValueError('source required')
    cases = []
    seen = set()
    for i, example in enumerate(examples):
        if type(example) is not dict or set(example) != {'input', 'target'}:
            raise ValueError('invalid external example')
        question, target = example['input'], example['target']
        match = re.fullmatch(r'([0-9]{1,100}) \+ ([0-9]{1,100}) =', question) if type(question) is str else None
        if not match or type(target) is not str or not re.fullmatch(r'0|[1-9][0-9]{0,100}', target):
            raise ValueError('unsupported external example')
        a, b = map(int, match.groups())
        key = tuple(sorted((a, b)))
        if key in seen:
            raise ValueError('duplicate commutative addition')
        seen.add(key)
        cases.append({'id': f'external-{i:03d}', 'request': {'operation': 'add', 'input': [a, b]}, 'expected': {'status': 'solved', 'value': target}})
    return {'source': source, 'split': 'heldout', 'cases': cases}
