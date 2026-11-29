import pytest
from logos_stage2.external074 import adapt


def test_target_not_recomputed():
    data = adapt([{'input': '2 + 3 =', 'target': '99'}], 'fixture')
    assert data['cases'][0]['expected']['value'] == '99'
    assert data['cases'][0]['request'] == {'operation': 'add', 'input': [2, 3]}


@pytest.mark.parametrize('row', [
    {'input': '2 * 3 =', 'target': '6'},
    {'input': '2 + 3 =', 'target': 5},
    {'input': '2 + 3 =', 'target': '05'},
    {'input': '2 + 3 =; print(1)', 'target': '5'},
    {'input': '2 + 3 =', 'target': '5', 'extra': True},
    {'input': '9'*101 + ' + 3 =', 'target': '5'},
])
def test_unsupported_rows_rejected(row):
    with pytest.raises(ValueError):
        adapt([row], 'fixture')


def test_commutative_duplicate_rejected():
    with pytest.raises(ValueError, match='duplicate'):
        adapt([{'input': '2 + 3 =', 'target': '5'}, {'input': '3 + 2 =', 'target': '5'}], 'fixture')
