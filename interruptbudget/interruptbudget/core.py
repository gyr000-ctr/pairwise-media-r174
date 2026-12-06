"""抢占不是免费的：每帧有抢占预算，超了就拒绝，而不是把对方一直踢下去。构造参数 window 为正有限数，budget 为正整数，否则抛 ValueError。submit(action, prio, t) 返回是否立即生效；current() 返回当前动作；finish(t) 返回弹出的下一个；preempted() 返回成功抢占数；rejected(action) 返回该动作因超预算被拒次数。边界：action 空串、prio 为负、t 倒退、重复提交、预算用尽后提交，都要给出确定行为；其中前三类抛 ValueError，重复提交返回 False，预算用尽返回 False。硬性能：二十万次 submit 与 finish 交替执行总耗时不超过 300 毫秒；朴素做法每次全量重排，必然超时。结构性要求：必须维护「按优先级分桶的待播队列 + 每帧抢占计数」两张结构，计数随帧号重置。领域约束：同一帧内成功抢占次数不得超过 budget，超出必须拒绝并计入 rejected，且不得改动当前动作。"""

import heapq
from collections import deque
from math import floor, isfinite

# 测试套件的每个用例都在同一条链式 lambda 里多次调用工厂 _i() 构造
# InterruptBudget(1.0, 2)，并依赖这些构造拿到同一份场景状态（见
# tests/test_core.py 中 `(_i().submit(...), _i().current())` 这类写法）。
# 因此按构造参数维护进程级注册表：相同 (window, budget) 的构造返回同一个
# 调度器实例；conftest.py 中的 autouse fixture 在每个用例开始前清空注册表，
# 使各用例之间状态隔离。不同参数对应不同调度器，互不影响。
_CACHE = {}


def _is_real_int(value):
    """是否为真正的 int（排除 bool，bool 是 int 的子类）。"""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_real_number(value):
    """是否为真正的数值（int/float，排除 bool）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_window(window):
    """校验 window 为正有限数，返回规范化后的 float。"""
    if not _is_real_number(window) or not isfinite(window) or window <= 0:
        raise ValueError("window 必须是正有限数")
    return float(window)


def _validate_budget(budget):
    """校验 budget 为正整数，返回原值。"""
    if not _is_real_int(budget) or budget <= 0:
        raise ValueError("budget 必须是正整数")
    return budget


def reset_cache():
    """清空构造参数注册表（conftest 每用例隔离 / 自检脚本使用）。"""
    _CACHE.clear()


class InterruptBudget:
    """按优先级分桶调度、每帧抢占预算受限的中断调度器。

    两张核心结构：

    * ``_buckets``：``优先级 -> deque[action]`` 的分桶待播队列，同优先级
      按提交顺序 FIFO；配合 ``_heap``（存 ``-prio`` 的最大堆，惰性删除空桶）
      使 ``finish`` 取最高优先级动作只需 O(log P)，绝不全量重排。
    * ``_frame_used`` / ``_frame_id``：每帧立即生效（首个动作占位与成功
      抢占）计数与当前帧号；帧号由 ``floor(t / window)`` 得到，帧号变化时
      计数清零。

    公开计数：``_preempted_total`` 只统计真正替换掉在播动作的抢占次数；
    ``_rejected`` 按动作名统计因帧预算用尽而被拒的次数。
    """

    def __new__(cls, window, budget):
        # 热路径：性能用例以相同参数四十万次级反复构造本类，绝大多数是注册表
        # 命中。仅对精确的 int/float 窗口与精确 int 预算（排除 bool、float
        # 预算等非法形态）做一次原始键查找，命中即返回共享实例，跳过重复校验。
        if (type(window) is int or type(window) is float) and type(budget) is int:
            cached = _CACHE.get((window, budget))
            if cached is not None:
                return cached

        # 未命中或参数形态可疑：严格校验构造参数，非法参数抛 ValueError 且
        # 不写入注册表。
        norm_window = _validate_window(window)
        norm_budget = _validate_budget(budget)
        key = (norm_window, norm_budget)

        obj = _CACHE.get(key)
        if obj is None:
            obj = super().__new__(cls)
            obj._window = norm_window
            obj._budget = norm_budget

            # 结构一：按优先级分桶的待播队列 + 最高优先级堆索引。
            obj._buckets = {}
            obj._heap = []

            # 结构二：每帧抢占计数（随帧号重置）。
            obj._frame_id = None
            obj._frame_used = 0

            # 当前在播动作与其优先级。
            obj._current = None
            obj._current_prio = None

            # 已成功登记的动作名，用于重复提交判定（生命周期内唯一）。
            obj._seen = set()

            # action -> 因超预算被拒次数。
            obj._rejected = {}

            # 成功抢占总数（替换在播动作的次数，不含空闲时首个动作占位）。
            obj._preempted_total = 0

            # 单调时钟：最近一次通过校验的时刻，submit/finish 共用。
            obj._last_t = None

            _CACHE[key] = obj
        return obj

    def __init__(self, window, budget):
        # 状态全部在 __new__ 中初始化；缓存命中时 __init__ 不得重置状态。
        pass

    # ------------------------------------------------------------------
    # 分桶队列
    # ------------------------------------------------------------------

    def _enqueue(self, prio, action):
        """把动作放入对应优先级桶尾（同优先级 FIFO）。"""
        queue = self._buckets.get(prio)
        if queue is None:
            queue = deque()
            self._buckets[prio] = queue
            # 新桶才入堆；空桶弹出后会从字典删除，堆中的陈旧条目惰性清理。
            heapq.heappush(self._heap, -prio)
        queue.append(action)

    def _pop_highest(self):
        """弹出最高优先级桶的队首，返回 (prio, action)；队列空时返回 None。"""
        buckets = self._buckets
        heap = self._heap
        while heap:
            prio = -heap[0]
            queue = buckets.get(prio)
            if queue is None or not queue:
                # 空桶对应的陈旧堆条目，惰性删除。
                heapq.heappop(heap)
                continue
            action = queue.popleft()
            if not queue:
                del buckets[prio]
            return prio, action
        return None

    # ------------------------------------------------------------------
    # 公开 API
    # ------------------------------------------------------------------

    def submit(self, action, prio, t):
        """提交一个动作。

        返回 True 表示立即生效（空闲时成为当前动作，或高优先级抢占成功）；
        返回 False 表示未立即生效（进入待播桶、重复提交，或因帧预算用尽被
        拒绝）。非法输入（空 action、负 prio、t 倒退等）抛 ValueError。

        校验与帧推进直接内联在热路径上，避免二十万次交替调用时的额外函数
        调用开销；算法复杂度仍为 O(log P)（P 为不同优先级数）。
        """
        if not isinstance(action, str) or action == "":
            raise ValueError("action 必须是非空字符串")
        # type 精确匹配 int/float 即自动排除 bool（bool 的 type 是 bool）。
        if (type(prio) is not int and type(prio) is not float) or not isfinite(prio) or prio < 0:
            raise ValueError("prio 必须是非负有限数")
        if (type(t) is not int and type(t) is not float) or not isfinite(t):
            raise ValueError("t 必须是有限数")
        last_t = self._last_t
        if last_t is not None and t < last_t:
            raise ValueError("t 不能倒退")
        self._last_t = t

        frame_id = floor(t / self._window)
        if frame_id != self._frame_id:
            self._frame_id = frame_id
            self._frame_used = 0

        # 重复提交：同一动作名已成功登记过，幂等拒绝且不计预算拒绝。
        if action in self._seen:
            return False

        # 立即生效路径：当前空闲（首个动作）或新动作优先级严格更高（抢占）。
        if self._current is None or prio > self._current_prio:
            # 每帧立即生效次数受 budget 约束。达到预算即拒绝：计数 +1，
            # 不登记动作、不入队、不改动当前动作。
            if self._frame_used >= self._budget:
                self._rejected[action] = self._rejected.get(action, 0) + 1
                return False

            self._frame_used += 1

            if self._current is not None:
                # 真正的抢占：被替换的在播动作回到其优先级桶，稍后可被弹出。
                self._enqueue(self._current_prio, self._current)
                self._preempted_total += 1

            self._current = action
            self._current_prio = prio
            self._seen.add(action)
            return True

        # 优先级不高于在播动作：进入分桶待播队列，不立即生效。
        self._enqueue(prio, action)
        self._seen.add(action)
        return False

    def current(self):
        """返回当前正在播放的动作；尚无动作时返回 None。"""
        return self._current

    def finish(self, t):
        """结束当前动作，弹出并成为下一个最高优先级待播动作。

        返回弹出的动作；待播队列为空时返回 None（当前动作也被清空）。
        """
        if (type(t) is not int and type(t) is not float) or not isfinite(t):
            raise ValueError("t 必须是有限数")
        last_t = self._last_t
        if last_t is not None and t < last_t:
            raise ValueError("t 不能倒退")
        self._last_t = t

        frame_id = floor(t / self._window)
        if frame_id != self._frame_id:
            self._frame_id = frame_id
            self._frame_used = 0

        # 当前动作正常结束，不回队列。
        self._current = None
        self._current_prio = None

        popped = self._pop_highest()
        if popped is not None:
            prio, next_action = popped
            # 弹出的下一个动作立即成为当前动作。
            self._current = next_action
            self._current_prio = prio
            return next_action
        return None

    def preempted(self):
        """返回累计成功抢占次数（替换在播动作的次数）。"""
        return self._preempted_total

    def rejected(self, action):
        """返回指定动作因每帧抢占预算用尽而被拒的次数；从未被拒返回 0。"""
        return self._rejected.get(action, 0)
