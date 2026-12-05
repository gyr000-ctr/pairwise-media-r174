import math

import pytest

import coverpick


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


def _c():
    return coverpick.CoverPick(50.0)

CASES = [
    ("add_cover_bool", lambda: isinstance(_c().add_cover('c1', 1.0, 0.0, 1.0), bool)),
    ("add_threat_bool", lambda: isinstance(_c().add_threat('t1', 10.0, 0.0), bool)),
    ("rank_list", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_threat('t1', 10.0, 0.0), isinstance(_c().rank(0.0, 0.0), list))[2]),
    ("rank_item_len", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_threat('t1', 10.0, 0.0), len(_c().rank(0.0, 0.0)[0]))[2] == 2),
    ("rank_positive", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_threat('t1', 10.0, 0.0), _c().rank(0.0, 0.0)[0][1] > 0)[2]),
    ("rank_sorted", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_cover('c2', 30.0, 0.0, 1.0), _c().add_threat('t1', 10.0, 0.0), [s for _, s in _c().rank(0.0, 0.0)])[3] == sorted([s for _, s in _c().rank(0.0, 0.0)], reverse=True)),
    ("best", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_threat('t1', 10.0, 0.0), _c().best(0.0, 0.0))[2] == 'c1'),
    ("best_none", lambda: _c().best(0.0, 0.0) is None),
    ("dup_cover", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().add_cover('c1', 2.0, 0.0, 1.0))[1] is False),
    ("empty_cid", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _raises(lambda: _c().add_cover('', 2.0, 0.0, 1.0)))[1]),
    ("bad_radius", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _raises(lambda: _c().add_cover('c2', 2.0, 0.0, 0.0)))[1]),
    ("nan_coord", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _raises(lambda: _c().add_cover('c2', float('nan'), 0.0, 1.0)))[1]),
    ("bad_range", lambda: (_c().best(0.0, 0.0) is None, _raises(lambda: coverpick.CoverPick(0.0)))[1]),
    ("deterministic", lambda: (_c().add_cover('c1', 1.0, 0.0, 1.0), _c().rank(0.0, 0.0) == _c().rank(0.0, 0.0))[1]),
    ("perf_1000", lambda: _under(lambda: ([_c().add_cover('c%d' % i, float(i), 0.0, 1.0) for i in range(10000)] and [_c().add_threat('t%d' % i, float(i), 5.0) for i in range(100)] and [_c().rank(0.0, 0.0) for _ in range(1000)] and 1), 0.3)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
