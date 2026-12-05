"""巡逻覆盖率要看时间：没待够就走的点等于没巡到。构造参数 waypoints 是非空坐标序列，branches 是 点下标 -> {条件: 目标下标} 映射，dwell 为正有限数停留时长，否则抛 ValueError。step(cond, dt) 推进 dt 秒返回新下标，停留未满 dwell 时下标不变；time_at(idx) 返回该点累计时长；coverage() 返回按时长加权的覆盖率；current() 返回当前下标。边界：路点为空、坐标为 NaN、分支越界、dwell 为 0、dt 为负，都要给出确定行为；全部抛 ValueError。硬性能：二十万次 step 总耗时不超过 200 毫秒；朴素做法每次重建环，必然超时。结构性要求：必须维护「环形下标 + 分支表 + 每点累计时长」三张结构，推进只做一次查表与一次加法。领域约束：某点停留未满 dwell 前下标不得改变；coverage 必须等于满足 time_at ≥ dwell 的点数除以总点数。"""


class PatrolTime:
    """巡逻覆盖率要看时间：没待够就走的点等于没巡到。构造参数 waypoints 是非空坐标序列，branches 是 点下标 -> {条件: 目标下标} 映射，dwell 为正有限数停留时长，否则抛 ValueError。step(cond, dt) 推进 dt 秒返回新下标，停留未满 dwell 时下标不变；time_at(idx) 返回该点累计时长；coverage() 返回按时长加权的覆盖率；current() 返回当前下标。边界：路点为空、坐标为 NaN、分支越界、dwell 为 0、dt 为负，都要给出确定行为；全部抛 ValueError。硬性能：二十万次 step 总耗时不超过 200 毫秒；朴素做法每次重建环，必然超时。结构性要求：必须维护「环形下标 + 分支表 + 每点累计时长」三张结构，推进只做一次查表与一次加法。领域约束：某点停留未满 dwell 前下标不得改变；coverage 必须等于满足 time_at ≥ dwell 的点数除以总点数。"""

    def __init__(self, waypoints, branches, dwell):
        """构造"""
        raise NotImplementedError

    def step(self, cond, dt):
        """推进"""
        raise NotImplementedError

    def time_at(self, idx):
        """累计时长"""
        raise NotImplementedError

    def coverage(self):
        """覆盖率"""
        raise NotImplementedError

    def current(self):
        """当前点"""
        raise NotImplementedError
