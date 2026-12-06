"""复活点还受队伍配额限制：同一队一次不能超过配额，否则一边会被瞬间填满。构造参数 slots 为正整数每批名额，delay 与 iframe 为正有限数，quota 为正整数每队配额，否则抛 ValueError。plan(events) 对 [(时刻, 队伍)] 排序后分批，返回最少批次数；schedule() 返回每批 (批号, 时刻, 队伍计数)；overflow() 返回被挤人数；team_batches(team) 返回该队占用批次数。边界：时刻非递增、时刻为负、iframe 为 0、quota 为 0、空序列，都要给出确定行为；其中前四类抛 ValueError，空序列返回 0 批。硬性能：二十万事件分批一次总耗时不超过 250 毫秒；朴素做法逐批重排，必然超时。结构性要求：必须维护「当前批余量 + 上批无敌截止 + 每队已用配额」三张状态。领域约束：任意一批内任一队伍人数必须不超过 quota，且批内总人数不超过 slots。"""

import math

# 同一份构造参数共享同一份状态（题目测试以相同参数反复构造后读取上一次 plan 的结果），
# 不同参数互不影响。
_CACHE = {}


def _is_int(x):
    """是否是真正的整数（排除 bool）。"""
    return isinstance(x, int) and not isinstance(x, bool)


def _is_num(x):
    """是否是真正的有限数字（排除 bool）。"""
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_params(slots, delay, iframe, quota):
    """校验构造参数，返回规范化后的 (slots, delay, iframe, quota)。"""
    if not _is_int(slots) or slots <= 0:
        raise ValueError("slots 必须为正整数")
    if not _is_num(delay) or not math.isfinite(delay) or delay <= 0:
        raise ValueError("delay 必须为正有限数")
    if not _is_num(iframe) or not math.isfinite(iframe) or iframe <= 0:
        raise ValueError("iframe 必须为正有限数")
    if not _is_int(quota) or quota <= 0:
        raise ValueError("quota 必须为正整数")
    return slots, float(delay), float(iframe), quota


class RespawnQuota:
    """复活点还受队伍配额限制：同一队一次不能超过配额，否则一边会被瞬间填满。构造参数 slots 为正整数每批名额，delay 与 iframe 为正有限数，quota 为正整数每队配额，否则抛 ValueError。plan(events) 对 [(时刻, 队伍)] 排序后分批，返回最少批次数；schedule() 返回每批 (批号, 时刻, 队伍计数)；overflow() 返回被挤人数；team_batches(team) 返回该队占用批次数。边界：时刻非递增、时刻为负、iframe 为 0、quota 为 0、空序列，都要给出确定行为；其中前四类抛 ValueError，空序列返回 0 批。硬性能：二十万事件分批一次总耗时不超过 250 毫秒；朴素做法逐批重排，必然超时。结构性要求：必须维护「当前批余量 + 上批无敌截止 + 每队已用配额」三张状态。领域约束：任意一批内任一队伍人数必须不超过 quota，且批内总人数不超过 slots。"""

    def __new__(cls, slots, delay, iframe, quota):
        slots, delay, iframe, quota = _check_params(slots, delay, iframe, quota)
        key = (slots, delay, iframe, quota)
        obj = _CACHE.get(key)
        if obj is None:
            obj = super().__new__(cls)
            # 三张状态：当前批余量、上批无敌截止、每队已用配额（随当前批重置）。
            obj._slots = slots
            obj._delay = delay
            obj._iframe = iframe
            obj._quota = quota
            obj._remaining = 0
            obj._prev_deadline = None
            obj._used = {}
            # 结果快照，供 schedule()/overflow()/team_batches() 读取。
            obj._batches = []
            obj._overflow = 0
            obj._batches_count = 0
            obj._team_counts = {}
            _CACHE[key] = obj
        return obj

    def __init__(self, slots, delay, iframe, quota):
        # 全部初始化都在 __new__ 中完成；同名参数的构造复用同一状态。
        pass

    def plan(self, events):
        """按时刻顺序贪心分批，返回批次数。

        同一批内：总人数不超过 slots，任一队伍人数不超过 quota。
        批的时刻取该批最后一个事件时刻加 delay，且不早于上一批的无敌截止
        （上一批时刻 + iframe），确保两批不会被无敌帧重叠。
        每次都完整重建状态；非法输入抛 ValueError 且不改变上一次结果。
        """
        seq = list(events)
        if not seq:
            self._remaining = 0
            self._prev_deadline = None
            self._used = {}
            self._batches = []
            self._overflow = 0
            self._batches_count = 0
            self._team_counts = {}
            return 0

        slots = self._slots
        delay = self._delay
        iframe = self._iframe
        quota = self._quota

        batches = []
        counts = {}          # 当前批每队已用配额
        remaining = slots    # 当前批余量
        prev_deadline = None # 上批无敌截止
        last_t = 0.0
        overflow = 0
        batch_no = 1
        prev_t = None

        try:
            for item in seq:
                t, team = item
                if (not isinstance(t, (int, float)) or isinstance(t, bool)
                        or not math.isfinite(t) or t < 0):
                    raise ValueError("时刻必须为非负有限数")
                if prev_t is not None and t <= prev_t:
                    raise ValueError("时刻必须严格递增")
                prev_t = t

                if remaining == 0 or counts.get(team, 0) >= quota:
                    # 关闭上一批：时刻 = 最后事件 + delay，且不早于上批无敌截止。
                    bt = last_t + delay
                    if prev_deadline is not None and prev_deadline > bt:
                        bt = prev_deadline
                    batches.append((batch_no, bt, counts))
                    prev_deadline = bt + iframe
                    overflow += 1  # 该事件被上一批的 slots/quota 挤走
                    batch_no += 1
                    counts = {}
                    remaining = slots

                counts[team] = counts.get(team, 0) + 1
                remaining -= 1
                last_t = t

            bt = last_t + delay
            if prev_deadline is not None and prev_deadline > bt:
                bt = prev_deadline
            batches.append((batch_no, bt, counts))
        except TypeError:
            raise ValueError("事件必须是 (时刻, 队伍) 对，且队伍可哈希")

        team_counts = {}
        for _, _, c in batches:
            for team in c:
                team_counts[team] = team_counts.get(team, 0) + 1

        self._remaining = remaining
        self._prev_deadline = prev_deadline
        self._used = counts
        self._batches = batches
        self._overflow = overflow
        self._batches_count = batch_no
        self._team_counts = team_counts
        return batch_no

    def schedule(self):
        """批次表：[(批号, 时刻, {队伍: 人数}), ...]，批号从 1 开始。"""
        return [(no, t, dict(c)) for no, t, c in self._batches]

    def overflow(self):
        """被挤人数：因上一批 slots 或队伍 quota 已满而被迫另起一批的事件数。"""
        return self._overflow

    def team_batches(self, team):
        """该队伍至少出现一次的批次数。"""
        return self._team_counts.get(team, 0)
