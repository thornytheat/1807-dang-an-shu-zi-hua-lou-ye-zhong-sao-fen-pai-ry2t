import pytest
from scanproof.workflow import Session

@pytest.fixture(scope='session')
def session():
    return Session()
