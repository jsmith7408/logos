import pytest
from logos_stage2.external075 import request
from logos_stage2 import dispatch

@pytest.mark.parametrize('source,target', [('True or False and False is',True),('not ( True or False ) is',False),('not not False is',False),('True and False or True is',True)])
def test_native(source,target):
    assert dispatch(request(source))['value'] is target

@pytest.mark.parametrize('source',['True + False is','__import__("os") is','True is True is','True and is','True # comment is','True','not '*50+'True is','True and '*20+'False is'])
def test_reject(source):
    with pytest.raises(ValueError): request(source)
