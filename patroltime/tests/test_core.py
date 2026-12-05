import math

import pytest

import patroltime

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


W = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (3.0, 0.0)]
B = {1: {'skip': 3}}


def _p():
    return patroltime.PatrolTime(W, B, 2.0)

CASES = [
    ('step_int', lambda: isinstance(_p().step('', 1.0), int)),
    ('dwell_blocks', lambda: (_p().step('', 1.0), _p().current())[1] == 0),
    ('advance_after_dwell', lambda: (_p().step('', 1.0), _p().step('', 1.0), _p().current())[2] == 1),
    ('branch_jump', lambda: (_p().step('', 2.0), _p().step('skip', 2.0), _p().current())[2] == 3),
    ('time_accumulates', lambda: (_p().step('', 1.0), _p().time_at(0))[1] >= 1.0),
    ('coverage_partial', lambda: (_p().step('', 2.0), 0.0 < _p().coverage() < 1.0)[1]),
    ('coverage_full', lambda: ([_p().step('', 2.0) for _ in range(8)], _p().coverage())[1] == 1.0),
    ('empty_waypoints', lambda: (_p().current() is None, _raises(lambda: patroltime.PatrolTime([], {}, 2.0)))[1]),
    ('nan_coord', lambda: (_p().current(), _raises(lambda: patroltime.PatrolTime([(float('nan'), 0.0)] * 3, {}, 2.0)))[1]),
    ('branch_oob', lambda: (_p().current(), _raises(lambda: patroltime.PatrolTime(W, {1: {'x': 99}}, 2.0)))[1]),
    ('bad_dwell', lambda: (_p().current(), _raises(lambda: patroltime.PatrolTime(W, B, 0.0)))[1]),
    ('negative_dt', lambda: (_p().step('', 1.0), _raises(lambda: _p().step('', -1.0)))[1]),
    ('time_len', lambda: len([_p().time_at(i) for i in range(4)]) == 4),
    ('deterministic', lambda: (_p().step('', 1.0) == _p().step('', 1.0))),
    ('perf_200k', lambda: _under(lambda: [(_p().step('', 0.5), _p().coverage()) for _ in range(200000)], 0.2)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
