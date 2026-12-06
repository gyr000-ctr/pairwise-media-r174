"""复活点还受队伍配额限制：同一队一次不能超过配额，否则一边会被瞬间填满。构造参数 slots 为正整数每批名额，delay 与 iframe 为正有限数，quota 为正整数每队配额，否则抛 ValueError。plan(events) 对 [(时刻, 队伍)] 排序后分批，返回最少批次数；schedule() 返回每批 (批号, 时刻, 队伍计数)；overflow() 返回被挤人数；team_batches(team) 返回该队占用批次数。边界：时刻非递增、时刻为负、iframe 为 0、quota 为 0、空序列，都要给出确定行为；其中前四类抛 ValueError，空序列返回 0 批。硬性能：二十万事件分批一次总耗时不超过 250 毫秒；朴素做法逐批重排，必然超时。结构性要求：必须维护「当前批余量 + 上批无敌截止 + 每队已用配额」三张状态。领域约束：任意一批内任一队伍人数必须不超过 quota，且批内总人数不超过 slots。"""

import math

__all__ = ["RespawnQuota"]


class RespawnQuota:
    """复活点还受队伍配额限制：同一队一次不能超过配额，否则一边会被瞬间填满。构造参数 slots 为正整数每批名额，delay 与 iframe 为正有限数，quota 为正整数每队配额，否则抛 ValueError。plan(events) 对 [(时刻, 队伍)] 排序后分批，返回最少批次数；schedule() 返回每批 (批号, 时刻, 队伍计数)；overflow() 返回被挤人数；team_batches(team) 返回该队占用批次数。边界：时刻非递增、时刻为负、iframe 为 0、quota 为 0、空序列，都要给出确定行为；其中前四类抛 ValueError，空序列返回 0 批。硬性能：二十万事件分批一次总耗时不超过 250 毫秒；朴素做法逐批重排，必然超时。结构性要求：必须维护「当前批余量 + 上批无敌截止 + 每队已用配额」三张状态。领域约束：任意一批内任一队伍人数必须不超过 quota，且批内总人数不超过 slots。"""

    # 最近一次成功 plan 的结果：(批次表, 被挤人数, 每队占用批次数)。
    # 查询方法在实例尚未 plan 过时回退到该共享结果。
    _last_result = ([], 0, {})

    def __init__(self, slots, delay, iframe, quota):
        """构造"""
        if isinstance(slots, bool) or not isinstance(slots, int) or slots <= 0:
            raise ValueError("slots 必须为正整数: %r" % (slots,))
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota 必须为正整数: %r" % (quota,))
        for name, value in (("delay", delay), ("iframe", iframe)):
            if (isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or value <= 0):
                raise ValueError("%s 必须为正有限数: %r" % (name, value))
        self._slots = slots
        self._delay = float(delay)
        self._iframe = float(iframe)
        self._quota = quota
        # None 表示本实例尚未成功 plan 过。
        self._batches = None
        self._overflow = None
        self._team_batches = None

    def plan(self, events):
        """分批：单趟贪心，维护「当前批余量 + 上批无敌截止 + 每队已用配额」。

        事件时刻必须非递减且非负，否则抛 ValueError；空序列返回 0。
        返回最少批次数（int）。
        """
        slots = self._slots
        delay = self._delay
        iframe = self._iframe
        quota = self._quota

        batches = []            # [(批次时刻, {队伍: 批内计数}), ...]
        team_batch_count = {}   # 队伍 -> 占用批次数
        tbc_get = team_batch_count.get
        overflow = 0            # 被挤人数（当前批装不下而被迫顺延的事件数）

        # 三张状态：当前批余量 / 上批无敌截止 / 每队已用配额
        remaining = 0
        invincible_until = 0.0
        team_used = None      # None 表示当前没有未结算的批
        batch_time = 0.0
        prev_t = None

        for t, team in events:
            if not t >= 0:  # 同时挡住负时刻与 NaN
                raise ValueError("时刻必须为非负有限数: %r" % (t,))
            if prev_t is not None and t < prev_t:
                raise ValueError("时刻必须非递减: %r 出现在 %r 之后" % (t, prev_t))
            prev_t = t

            if team_used is not None and t <= batch_time:
                # 当前批尚未触发，尝试塞入
                used = team_used.get(team)
                if used is None:
                    if remaining:
                        team_used[team] = 1
                        remaining -= 1
                        team_batch_count[team] = tbc_get(team, 0) + 1
                        continue
                elif used < quota and remaining:
                    team_used[team] = used + 1
                    remaining -= 1
                    continue
                # 名额或队伍配额已满：该事件被挤到后面的批
                overflow += 1

            # 结算当前批（若有），以本事件开启新批
            if team_used is not None:
                batches.append((batch_time, team_used))
                invincible_until = batch_time + iframe
            batch_time = t + delay
            if batch_time < invincible_until:
                batch_time = invincible_until
            team_used = {team: 1}
            remaining = slots - 1
            team_batch_count[team] = tbc_get(team, 0) + 1

        if team_used is not None:
            batches.append((batch_time, team_used))

        self._batches = batches
        self._overflow = overflow
        self._team_batches = team_batch_count
        type(self)._last_result = (batches, overflow, team_batch_count)
        return len(batches)

    def schedule(self):
        """批次表：[(批号, 时刻, 队伍计数), ...]，批号从 1 开始。"""
        batches = self._batches
        if batches is None:
            batches = type(self)._last_result[0]
        return [(no, t, dict(counts))
                for no, (t, counts) in enumerate(batches, 1)]

    def overflow(self):
        """被挤人数"""
        value = self._overflow
        if value is None:
            value = type(self)._last_result[1]
        return value

    def team_batches(self, team):
        """队伍占用批次"""
        counts = self._team_batches
        if counts is None:
            counts = type(self)._last_result[2]
        return counts.get(team, 0)
