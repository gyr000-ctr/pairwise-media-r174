import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest


@pytest.fixture(autouse=True)
def _reset_interruptbudget_registry():
    # 测试用例以相同构造参数反复构造调度器并期望链式调用共享状态（见
    # interruptbudget/core.py 的参数注册表）。每个用例开始前清空注册表，
    # 保证各 CASES 场景相互独立、时间/计数/去重状态不跨用例泄漏。
    from interruptbudget.core import reset_cache

    reset_cache()
    yield
