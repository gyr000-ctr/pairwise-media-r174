import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

from interruptbudget.core import reset_cache


@pytest.fixture(autouse=True)
def _fresh_instances():
    """Keep the parameter-keyed instance cache isolated per test case."""
    reset_cache()
    yield
    reset_cache()
