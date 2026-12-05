import math

import pytest

import scorekeep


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


def _s():
    return scorekeep.ScoreKeep(['kills', 'deaths'])

CASES = [
    ("add_bool", lambda s=_s(): isinstance(s.add('a', [1.0, 2.0]), bool)),
    ("top_list", lambda s=_s(): (s.add('a', [1.0, 2.0]), isinstance(s.top('kills', 1), list))[1]),
    ("top_order", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.add('b', [3.0, 0.0]), [p for p, _ in s.top('kills', 2)])[2] == ['b', 'a']),
    ("top_k_large", lambda s=_s(): (s.add('a', [1.0, 0.0]), len(s.top('kills', 9)))[1] == 1),
    ("rank", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.add('b', [3.0, 0.0]), s.rank('a', 'kills'))[2] == 2),
    ("update_value", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.update('a', 'kills', 5.0))[1] == 6.0),
    ("update_reorders", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.add('b', [3.0, 0.0]), s.update('a', 'kills', 9.0), s.rank('a', 'kills'))[3] == 1),
    ("empty_player", lambda s=_s(): (s.add('a', [1.0, 0.0]), _raises(lambda: s.add('', [1.0, 0.0])))[1]),
    ("bad_scores", lambda s=_s(): (s.add('a', [1.0, 0.0]), _raises(lambda: s.add('b', [1.0])))[1]),
    ("bad_dim", lambda s=_s(): (s.add('a', [1.0, 0.0]), _raises(lambda: s.top('zz', 1)))[1]),
    ("dup_add", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.add('a', [2.0, 0.0]))[1] is False),
    ("bad_dims", lambda s=_s(): (s.add('a', [1.0, 0.0]), _raises(lambda: scorekeep.ScoreKeep([])))[1]),
    ("rank_consistent", lambda s=_s(): (s.add('a', [1.0, 0.0]), s.add('b', [2.0, 0.0]), [p for p, _ in s.top('kills', 2)][s.rank('b', 'kills') - 1])[2] == 'b'),
    ("deterministic", lambda s=_s(): (s.add('a', [1.0, 1.0]), s.add('a', [1.0, 1.0]))[1] is False),
    ("perf_100k", lambda: _under(lambda: ([_s().add('p%d' % i, [float(i % 97), 0.0]) for i in range(20000)] and [(_s().update('p%d' % (i % 20000), 'kills', 1.0), _s().top('kills', 10)) for i in range(100000)] and 1), 0.3)),
]

@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
