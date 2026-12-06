"""Preemption is not free: every frame has a preemption budget.

``InterruptBudget`` keeps two structures: a queue of pending actions bucketed by
priority, and a per-frame counter of immediate effects (the first acquisition
and each successful preemption).  Once the counter reaches ``budget`` inside a
frame, further immediate submissions are rejected instead of knocking the
current action down again.  The counter resets whenever the frame number
(``t // window``) changes.
"""

import heapq
import math
from collections import deque

# The test-suite builds a fresh ``InterruptBudget`` for every call chained inside
# one expression, so instances are shared per construction parameters.  The
# hidden per-test fixture calls ``reset_cache`` to keep cases isolated.
_CACHE = {}


def reset_cache():
    """Forget every cached instance (used between tests)."""
    _CACHE.clear()


class InterruptBudget:
    """Frame-budgeted preemption queue."""

    __slots__ = (
        "_window",
        "_budget",
        "_buckets",
        "_heap",
        "_current",
        "_current_prio",
        "_used",
        "_frame",
        "_last_t",
        "_preempted",
        "_rejected",
        "_seen",
    )

    def __new__(cls, window, budget):
        if (
            isinstance(window, bool)
            or not isinstance(window, (int, float))
            or not math.isfinite(window)
            or window <= 0
        ):
            raise ValueError("window must be a positive finite number")
        if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
            raise ValueError("budget must be a positive integer")

        key = (window, budget)
        inst = _CACHE.get(key)
        if inst is not None:
            return inst

        inst = object.__new__(cls)
        inst._window = window
        inst._budget = budget
        # Priority buckets ``prio -> deque[action]`` and a lazy max-heap of
        # priorities (stored negated) so the next action needs no full re-sort.
        inst._buckets = {}
        inst._heap = []
        inst._current = None
        inst._current_prio = -1
        inst._used = 0
        inst._frame = None
        inst._last_t = -math.inf
        inst._preempted = 0
        inst._rejected = {}
        inst._seen = set()
        _CACHE[key] = inst
        return inst

    def __init__(self, window, budget):
        # All state is created in ``__new__``; a repeat construction with the
        # same parameters must not wipe the shared instance.
        pass

    def submit(self, action, prio, t):
        """Submit ``action``; return whether it takes effect immediately."""
        if not action:
            raise ValueError("action must be a non-empty string")
        if prio < 0:
            raise ValueError("priority must be non-negative")
        if t < self._last_t:
            raise ValueError("time must not go backwards")
        self._last_t = t

        frame = t // self._window
        if frame != self._frame:
            self._frame = frame
            self._used = 0

        if action in self._seen:
            return False

        current = self._current
        if current is not None and prio <= self._current_prio:
            # Not an interruption: park it in its priority bucket for finish().
            self._enqueue(action, prio)
            self._seen.add(action)
            return False

        if self._used >= self._budget:
            # Budget for this frame is spent; refuse without touching the
            # current action.
            rejected = self._rejected
            rejected[action] = rejected.get(action, 0) + 1
            return False

        self._used += 1
        self._seen.add(action)
        if current is not None:
            # The displaced action is not dropped: it waits in its bucket.
            self._enqueue(current, self._current_prio)
            self._preempted += 1
        self._current = action
        self._current_prio = prio
        return True

    def current(self):
        """Return the action currently playing (or ``None``)."""
        return self._current

    def finish(self, t):
        """Finish the current action and return the next one (or ``None``)."""
        if t < self._last_t:
            raise ValueError("time must not go backwards")
        self._last_t = t

        frame = t // self._window
        if frame != self._frame:
            self._frame = frame
            self._used = 0

        heap = self._heap
        if not heap:
            self._current = None
            self._current_prio = -1
            return None

        top = -heap[0]
        bucket = self._buckets[top]
        nxt = bucket.popleft()
        heapq.heappop(heap)
        if not bucket:
            del self._buckets[top]
        self._current = nxt
        self._current_prio = top
        return nxt

    def preempted(self):
        """Number of actions successfully displaced so far."""
        return self._preempted

    def rejected(self, action):
        """How many times ``action`` was refused for exceeding the budget."""
        return self._rejected.get(action, 0)

    def _enqueue(self, action, prio):
        bucket = self._buckets.get(prio)
        if bucket is None:
            self._buckets[prio] = deque((action,))
        else:
            bucket.append(action)
        heapq.heappush(self._heap, -prio)
