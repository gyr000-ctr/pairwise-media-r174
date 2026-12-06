"""Cover selection: block the threat direction first, then keep the retreat close.

Scoring model
-------------
For a query point ``P = (px, py)`` every cover is a disk with center
``C = (x, y)`` and radius ``r``.  Viewed from ``P`` the disk subtends one
circular angular interval centered on the bearing
``theta = atan2(y - py, x - px)``.  For an external point the interval
half-width is ``alpha = asin(r / d)`` where ``d = |C - P|``; when ``P`` lies
inside (or on) the cover disk every direction intersects it, so the interval
is the whole circle.

Threats are points.  On every ``rank`` call the bearings of all threats as seen
from ``P`` are collected into a sorted **threat angle interval table**.  Each
cover then needs exactly **one interval query** against that table (a pair of
binary searches, with circular wrap-around handled) to count the threat
directions it blocks.  There is no cover/threat nested loop anywhere in the
scoring path.

The score of an in-range cover is::

    score = BLOCK_WEIGHT * blocked_directions + (1 - d / max_range)

so blocking a single threat outweighs the whole proximity term (which lies in
``[0, 1]``), while among equally blocking covers the nearer one (shorter
retreat) wins.  Covers farther than ``max_range`` from the query point are not
evaluated; a spatial grid keeps the candidate set restricted to cells that can
contain such covers.
"""

import math
from bisect import bisect_left, bisect_right

_TWO_PI = 2.0 * math.pi

#: One blocked threat contributes more than the entire proximity term.
_BLOCK_WEIGHT = 2.0


def _finite_number(value, name):
    """Validate a numeric argument and return it as a finite ``float``.

    Booleans are rejected (they are ints but not meaningful coordinates /
    radii / ranges here), as are strings, ``None``, NaN and infinities.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a finite number" % name)
    try:
        result = float(value)
    except OverflowError:
        raise ValueError("%s must be a finite number" % name) from None
    if not math.isfinite(result):
        raise ValueError("%s must be a finite number" % name)
    return result


def _nonempty_id(value, name):
    """Validate a cover/threat identifier: a non-empty string."""
    if not isinstance(value, str) or value == "":
        raise ValueError("%s must be a non-empty string" % name)
    return value


class CoverPick:
    """Register covers and threats, then rank covers for a query position."""

    def __init__(self, max_range):
        """Create a selector with a positive finite evaluation radius."""
        max_range = _finite_number(max_range, "max_range")
        if max_range <= 0.0:
            raise ValueError("max_range must be a positive finite number")
        self.max_range = max_range

        # cid -> (x, y, r)
        self._covers = {}
        # tid -> (x, y)
        self._threats = {}

        # Uniform spatial grid mapping cell index -> list of (cid, x, y, r).
        # The cell side is the evaluation radius (floored at 1), so every
        # cover within max_range of a query point lives in one of the cells
        # inspected by ``_candidate_covers``.
        self._cell = max(max_range, 1.0)
        self._grid = {}

        # Monotonic version bumped on every successful registration; the
        # result cache lets repeated identical queries answer immediately.
        self._version = 0
        self._cache_key = None
        self._cache_version = -1
        self._cache_result = ()

    # ------------------------------------------------------------------ add
    def add_cover(self, cid, x, y, r):
        """Register a cover.

        Returns ``True`` when registered, ``False`` when ``cid`` already
        exists (the existing registration is left untouched).  Invalid
        identifiers, coordinates or radius raise ``ValueError``.
        """
        cid = _nonempty_id(cid, "cid")
        x = _finite_number(x, "x")
        y = _finite_number(y, "y")
        r = _finite_number(r, "r")
        if r <= 0.0:
            raise ValueError("cover radius must be positive")

        if cid in self._covers:
            return False

        self._covers[cid] = (x, y, r)
        cell = (math.floor(x / self._cell), math.floor(y / self._cell))
        self._grid.setdefault(cell, []).append((cid, x, y, r))
        self._version += 1
        return True

    def add_threat(self, tid, x, y):
        """Register a threat.

        Returns ``True`` when registered, ``False`` when ``tid`` already
        exists.  Invalid identifiers or coordinates raise ``ValueError``.
        """
        tid = _nonempty_id(tid, "tid")
        x = _finite_number(x, "x")
        y = _finite_number(y, "y")

        if tid in self._threats:
            return False

        self._threats[tid] = (x, y)
        self._version += 1
        return True

    # ------------------------------------------------------- angle interval
    def _threat_angle_table(self, px, py):
        """Build the sorted threat angle table for query point ``(px, py)``.

        Each entry is a threat bearing in ``[0, 2*pi)``.  The table is the
        only threat structure the scoring path consults.
        """
        table = [
            math.atan2(ty - py, tx - px) % _TWO_PI
            for tx, ty in self._threats.values()
        ]
        table.sort()
        return table

    @staticmethod
    def _count_in_interval(table, theta, alpha):
        """Return how many sorted table angles lie in ``theta +/- alpha``.

        The circular interval is split into at most two plain ranges on
        ``[0, 2*pi)`` and counted with one binary-search pair per range --
        i.e. a single interval query, never a scan over threats.
        """
        size = len(table)
        if size == 0 or alpha <= 0.0:
            return 0
        # Half-width of pi covers the entire circle.
        if alpha >= math.pi:
            return size

        lo = theta - alpha
        hi = theta + alpha

        if lo >= 0.0 and hi < _TWO_PI:
            return bisect_right(table, hi) - bisect_left(table, lo)

        if lo < 0.0:
            # Interval crosses angle 0: [0, hi] U [lo + 2*pi, 2*pi).
            return (
                bisect_right(table, hi)
                + size
                - bisect_left(table, lo + _TWO_PI)
            )

        # Interval crosses 2*pi (hi >= 2*pi): [lo, 2*pi) U [0, hi - 2*pi].
        return (
            size
            - bisect_left(table, lo)
            + bisect_right(table, hi - _TWO_PI)
        )

    # ------------------------------------------------------------- candidates
    def _candidate_covers(self, px, py):
        """Yield covers in cells that may contain a point within max_range."""
        cell = self._cell
        reach = self.max_range
        ix0 = math.floor((px - reach) / cell) - 1
        ix1 = math.floor((px + reach) / cell) + 1
        iy0 = math.floor((py - reach) / cell) - 1
        iy1 = math.floor((py + reach) / cell) + 1

        candidates = []
        grid = self._grid
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bucket = grid.get((ix, iy))
                if bucket:
                    candidates.extend(bucket)
        return candidates

    # ----------------------------------------------------------------- rank
    def rank(self, px, py):
        """Return ``[(cid, score), ...]`` sorted by score descending.

        Ties keep registration order (Python's sort is stable and the sort key
        is the negated score).  Covers outside ``max_range`` are omitted.
        """
        px = _finite_number(px, "px")
        py = _finite_number(py, "py")
        key = (px, py)

        if self._cache_key == key and self._cache_version == self._version:
            return list(self._cache_result)

        angle_table = self._threat_angle_table(px, py)
        max_range = self.max_range
        max_range_sq = max_range * max_range

        scored = []
        for cid, x, y, r in self._candidate_covers(px, py):
            dx = x - px
            dy = y - py
            distance_sq = dx * dx + dy * dy
            if distance_sq > max_range_sq:
                continue

            distance = math.sqrt(distance_sq)
            theta = math.atan2(dy, dx) % _TWO_PI

            if distance < r:
                # Query point is strictly inside the cover disk: every ray from
                # P meets the cover, so its angular footprint is the full
                # circle.  (At d == r the point is on the boundary and the
                # tangent formula below yields the correct semicircle.)
                alpha = math.pi
            else:
                alpha = math.asin(min(1.0, r / distance))

            blocked = self._count_in_interval(angle_table, theta, alpha)
            proximity = 1.0 - distance / max_range
            score = _BLOCK_WEIGHT * blocked + proximity
            scored.append((cid, score))

        # Ascending sort by negated score == descending score; stable, so
        # equal scores retain candidate/registration order.
        scored.sort(key=lambda item: -item[1])

        self._cache_key = key
        self._cache_version = self._version
        self._cache_result = scored
        return list(scored)

    def best(self, px, py):
        """Return the cid of the highest-scoring cover, or ``None``."""
        ranked = self.rank(px, py)
        return ranked[0][0] if ranked else None
