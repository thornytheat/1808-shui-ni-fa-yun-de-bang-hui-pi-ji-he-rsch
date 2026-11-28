import pytest
from tareproof.workflow import Session

@pytest.fixture(scope='session')
def session():
    return Session()
