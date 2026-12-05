import math

import pytest

import interruptbudget

def _raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


def _under(fn, limit):
    import time
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) <= limit


def _i():
    return interruptbudget.InterruptBudget(1.0, 2)

CASES = [
    ('submit_bool', lambda: isinstance(_i().submit('a', 1, 0.0), bool)),
    ('current_after', lambda: (_i().submit('a', 1, 0.0), _i().current())[1] == 'a'),
    ('preempt_once', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().current())[2] == 'b'),
    ('preempt_count', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().preempted())[2] == 1),
    ('budget_exhausted', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().submit('c', 9, 0.2))[2] is False),
    ('rejected_count', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().submit('c', 9, 0.2), _i().rejected('c'))[3] == 1),
    ('state_kept', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().submit('c', 9, 0.2), _i().current())[3] == 'b'),
    ('next_frame_resets', lambda: (_i().submit('a', 1, 0.0), _i().submit('b', 5, 0.1), _i().submit('c', 9, 0.2), _i().submit('d', 9, 2.0))[3] is True),
    ('finish_pops', lambda: (_i().submit('a', 5, 0.0), _i().submit('b', 1, 5.0), _i().finish(6.0))[2] == 'b'),
    ('empty_action', lambda: (_i().submit('a', 1, 0.0), _raises(lambda: _i().submit('', 1, 0.0)))[1]),
    ('neg_prio', lambda: (_i().submit('a', 1, 0.0), _raises(lambda: _i().submit('b', -1, 0.0)))[1]),
    ('time_regress', lambda: (_i().submit('a', 1, 5.0), _raises(lambda: _i().submit('b', 1, 1.0)))[1]),
    ('dup_action', lambda: (_i().submit('a', 1, 0.0), _i().submit('a', 1, 0.1))[1] is False),
    ('bad_budget', lambda: (_i().current() is None, _raises(lambda: interruptbudget.InterruptBudget(1.0, 0)))[1]),
    ('perf_200k', lambda: _under(lambda: [(_i().submit('a%d' % i, i % 7, float(i)), _i().finish(float(i))) for i in range(200000)], 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
