import math

import pytest

import respawnquota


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


EV = [(0.0, 'red'), (0.1, 'red'), (0.2, 'red'), (3.0, 'blue')]


def _r():
    return respawnquota.RespawnQuota(4, 1.0, 0.5, 2)

CASES = [
    ("plan_int", lambda: isinstance(_r().plan(EV), int)),
    ("plan_positive", lambda: (_r().plan(EV), _r().plan(EV) >= 2)[1]),
    ("team_cap", lambda: (_r().plan(EV), all(c.get('red', 0) <= 2 for _, _, c in _r().schedule()))[1]),
    ("slot_cap", lambda: (_r().plan(EV), all(sum(c.values()) <= 4 for _, _, c in _r().schedule()))[1]),
    ("schedule_sum", lambda: (_r().plan(EV), sum(sum(c.values()) for _, _, c in _r().schedule()))[1] == 4),
    ("overflow_nonneg", lambda: (_r().plan(EV), _r().overflow())[1] >= 0),
    ("team_batches", lambda: (_r().plan(EV), _r().team_batches('red') >= 1)[1]),
    ("empty", lambda: _r().plan([]) == 0),
    ("not_increasing", lambda: (_r().plan(EV), _raises(lambda: _r().plan([(1.0, 'a'), (0.5, 'a')])))[1]),
    ("negative_time", lambda: (_r().plan(EV), _raises(lambda: _r().plan([(-1.0, 'a')])))[1]),
    ("bad_iframe", lambda: (_r().plan(EV), _raises(lambda: respawnquota.RespawnQuota(4, 1.0, 0.0, 2)))[1]),
    ("bad_quota", lambda: (_r().plan(EV), _raises(lambda: respawnquota.RespawnQuota(4, 1.0, 0.5, 0)))[1]),
    ("delay_applied", lambda: (_r().plan(EV), _r().schedule()[0][1] >= 1.0 - 1e-9)[1]),
    ("deterministic", lambda: (_r().plan(EV) == _r().plan(EV))),
    ("perf_200k", lambda: _under(lambda: _r().plan([(float(i), 't%d' % (i % 5)) for i in range(200000)]), 0.25)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
