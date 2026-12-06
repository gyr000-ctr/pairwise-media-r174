import time

import pytest

import scorekeep


def _raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


def _under(fn, limit):
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) <= limit


def _s():
    return scorekeep.ScoreKeep(['kills', 'deaths'])


def _add_bool():
    return isinstance(_s().add('a', [1.0, 2.0]), bool)


def _top_list():
    s = _s()
    s.add('a', [1.0, 2.0])
    return isinstance(s.top('kills', 1), list)


def _top_order():
    s = _s()
    s.add('a', [1.0, 0.0])
    s.add('b', [3.0, 0.0])
    return [p for p, _ in s.top('kills', 2)] == ['b', 'a']


def _top_k_large():
    s = _s()
    s.add('a', [1.0, 0.0])
    return len(s.top('kills', 9)) == 1


def _rank():
    s = _s()
    s.add('a', [1.0, 0.0])
    s.add('b', [3.0, 0.0])
    return s.rank('a', 'kills') == 2


def _update_value():
    s = _s()
    s.add('a', [1.0, 0.0])
    return s.update('a', 'kills', 5.0) == 6.0


def _update_reorders():
    s = _s()
    s.add('a', [1.0, 0.0])
    s.add('b', [3.0, 0.0])
    s.update('a', 'kills', 9.0)
    return s.rank('a', 'kills') == 1


def _empty_player():
    s = _s()
    s.add('a', [1.0, 0.0])
    return _raises(lambda: s.add('', [1.0, 0.0]))


def _bad_scores():
    s = _s()
    s.add('a', [1.0, 0.0])
    return _raises(lambda: s.add('b', [1.0]))


def _bad_dim():
    s = _s()
    s.add('a', [1.0, 0.0])
    return _raises(lambda: s.top('zz', 1))


def _dup_add():
    s = _s()
    s.add('a', [1.0, 0.0])
    return s.add('a', [2.0, 0.0]) is False


def _bad_dims():
    return _raises(lambda: scorekeep.ScoreKeep([]))


def _rank_consistent():
    s = _s()
    s.add('a', [1.0, 0.0])
    s.add('b', [2.0, 0.0])
    board = s.top('kills', 2)
    return board[s.rank('b', 'kills') - 1][0] == 'b'


def _deterministic():
    # 同一输入下重复登记的结果确定：首次成功、重复失败。
    s = _s()
    return s.add('a', [1.0, 1.0]) is True and s.add('a', [1.0, 1.0]) is False


def _perf_100k():
    def workload():
        s = _s()
        for i in range(20000):
            s.add('p%d' % i, [float(i % 97), 0.0])
        for i in range(100000):
            s.update('p%d' % (i % 20000), 'kills', 1.0)
            s.top('kills', 10)
    return _under(workload, 0.3)


CASES = [
    ("add_bool", _add_bool),
    ("top_list", _top_list),
    ("top_order", _top_order),
    ("top_k_large", _top_k_large),
    ("rank", _rank),
    ("update_value", _update_value),
    ("update_reorders", _update_reorders),
    ("empty_player", _empty_player),
    ("bad_scores", _bad_scores),
    ("bad_dim", _bad_dim),
    ("dup_add", _dup_add),
    ("bad_dims", _bad_dims),
    ("rank_consistent", _rank_consistent),
    ("deterministic", _deterministic),
    ("perf_100k", _perf_100k),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
