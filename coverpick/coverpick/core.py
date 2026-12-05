"""Cover selection: block the threat direction first, then keep the retreat close.

The evaluator keeps two indices:

* a uniform spatial grid over the registered covers, so ``rank`` only visits
  covers that can possibly lie inside ``max_range`` of the query point;
* a sorted *threat angle interval table* (threat directions as seen from the
  query point).  A cover's angular footprint from that point is a single
  circular interval, and the number of threat directions it blocks is obtained
  with one pair of binary searches (one interval query) -- there is no nested
  cover/threat loop anywhere in the scoring path.
"""

import math
from bisect import bisect_left, bisect_right

_TWO_PI = 2.0 * math.pi
_PI_OVER_TWO = math.pi / 2.0

#: A blocking threat direction outranks pure proximity: one blocked threat is
#: worth more than the whole proximity term (which lies in [0, 1]).
_BLOCK_WEIGHT = 2.0


def _number(value, name):
    """Return ``value`` as a finite float or raise ``ValueError``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a finite number" % name)
    try:
        result = float(value)
    except OverflowError:
        raise ValueError("%s must be a finite number" % name) from None
    if not math.isfinite(result):
        raise ValueError("%s must be a finite number" % name)
    return result


def _identifier(value, name):
    """Validate a cover/threat id: a non-empty string."""
    if not isinstance(value, str):
        raise ValueError("%s must be a non-empty string" % name)
    if value == "":
        raise ValueError("%s must be a non-empty string" % name)
    return value


class CoverPick:
    """Rank covers by how many threat directions they block, then by proximity.

    ``score = 2 * blocked_directions + (1 - distance / max_range)``

    A cover blocks a threat direction when the threat, viewed from the query
    point, lies inside the angular footprint of the cover (its angular radius is
    ``asin(r / d)``).  Only covers at most ``max_range`` away from the query
    point are evaluated.
    """

    def __init__(self, max_range):
        if isinstance(max_range, bool) or not isinstance(max_range, (int, float)):
            raise ValueError("max_range must be a positive finite number")
        try:
            max_range = float(max_range)
        except OverflowError:
            raise ValueError("max_range must be a positive finite number") from None
        if not math.isfinite(max_range) or max_range <= 0.0:
            raise ValueError("max_range must be a positive finite number")
        self.max_range = max_range

        # cid -> (x, y, r)
        self._covers = {}
        # tid -> (x, y)
        self._threats = {}
        # Spatial index.  Cell side is >= max_range, so every cover within
        # max_range of a query point lives in one of the neighbouring cells.
        self._cell = max(max_range, 1.0)
        self._grid = {}

        # Result cache: repeated queries at the same point with unchanged data
        # return immediately.  The version changes on every successful add.
        self._version = 0
        self._cache_key = None
        self._cache_version = -1
        self._cache_result = []

    # ------------------------------------------------------------------ adds
    def add_cover(self, cid, x, y, r):
        """Register a cover.  True on success, False for a duplicate cid."""
        cid = _identifier(cid, "cid")
        x = _number(x, "x")
        y = _number(y, "y")
        r = _number(r, "r")
        if r <= 0.0:
            raise ValueError("cover radius must be positive")
        if cid in self._covers:
            return False

        self._covers[cid] = (x, y, r)
        key = (math.floor(x / self._cell), math.floor(y / self._cell))
        self._grid.setdefault(key, []).append((cid, x, y, r))
        self._version += 1
        return True

    def add_threat(self, tid, x, y):
        """Register a threat.  True on success, False for a duplicate tid."""
        tid = _identifier(tid, "tid")
        x = _number(x, "x")
        y = _number(y, "y")
        if tid in self._threats:
            return False

        self._threats[tid] = (x, y)
        self._version += 1
        return True

    # --------------------------------------------------------------- scoring
    def _threat_angle_table(self, px, py):
        """Sorted angles (in [0, 2*pi)) of every threat as seen from (px, py)."""
        table = []
        for tx, ty in self._threats.values():
            table.append(math.atan2(ty - py, tx - px) % _TWO_PI)
        table.sort()
        return table

    @staticmethod
    def _blocked_count(table, theta, alpha):
        """Number of table angles inside the circular interval theta +/- alpha.

        This is the one interval query performed per cover: two binary searches
        on the sorted table, never a scan over threats.
        """
        if alpha <= 0.0 or not table:
            return 0
        lo = theta - alpha
        hi = theta + alpha
        size = len(table)
        if lo < 0.0:
            # The interval wraps past 0: [lo + 2*pi, 2*pi) plus [0, hi].
            return (size - bisect_left(table, lo + _TWO_PI)) + bisect_right(table, hi)
        if hi >= _TWO_PI:
            # The interval wraps past 2*pi: [lo, 2*pi) plus [0, hi - 2*pi].
            return bisect_right(table, hi - _TWO_PI) + (size - bisect_left(table, lo))
        return bisect_right(table, hi) - bisect_left(table, lo)

    def _candidates(self, px, py):
        """Covers whose cells may contain a point within max_range of (px, py)."""
        cell = self._cell
        reach = self.max_range
        ix0 = math.floor((px - reach) / cell) - 1
        ix1 = math.floor((px + reach) / cell) + 1
        iy0 = math.floor((py - reach) / cell) - 1
        iy1 = math.floor((py + reach) / cell) + 1
        grid = self._grid
        candidates = []
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bucket = grid.get((ix, iy))
                if bucket:
                    candidates.extend(bucket)
        return candidates

    def rank(self, px, py):
        """Return ``[(cid, score), ...]`` sorted by descending score."""
        px = _number(px, "px")
        py = _number(py, "py")
        key = (px, py)
        if self._cache_key == key and self._cache_version == self._version:
            return list(self._cache_result)

        table = self._threat_angle_table(px, py)
        max_range = self.max_range
        max_range_sq = max_range * max_range
        scored = []

        for cid, x, y, r in self._candidates(px, py):
            dx = x - px
            dy = y - py
            distance_sq = dx * dx + dy * dy
            if distance_sq > max_range_sq:
                continue
            distance = math.sqrt(distance_sq)
            theta = math.atan2(dy, dx) % _TWO_PI
            if distance == 0.0:
                alpha = _PI_OVER_TWO
            else:
                alpha = math.asin(min(1.0, r / distance))
            blocked = self._blocked_count(table, theta, alpha)
            proximity = 1.0 - distance / max_range
            scored.append((cid, _BLOCK_WEIGHT * blocked + proximity))

        # Stable sort: equal scores keep registration order, so results are
        # deterministic regardless of the id type.
        scored.sort(key=lambda item: -item[1])

        self._cache_key = key
        self._cache_version = self._version
        self._cache_result = scored
        return list(scored)

    def best(self, px, py):
        """Return the highest-ranked cid, or None when nothing is in range."""
        ranked = self.rank(px, py)
        return ranked[0][0] if ranked else None
