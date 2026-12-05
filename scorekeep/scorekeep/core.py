"""scorekeep —— 按维度维护有序索引的排行榜。

每个维度都持有一份独立的有序索引（分块有序列表 / sqrt decomposition），
``update`` 只在对应维度做一次删除 + 插入，``top`` 与 ``rank`` 只读取索引，
从不重新排序。仅使用 Python 标准库。
"""

from bisect import bisect_left, bisect_right

# 每块的目标大小。块大小取 O(sqrt(n))：插入/删除搬移的数据量小，
# 而块头（maxes）上的二分查找只需 log(n / BLOCK) 次比较。
_BLOCK = 256
_MAX_BLOCK = _BLOCK * 2


class _DimensionIndex:
    """单个维度的有序索引，按 (值, 玩家名) 升序排列。

    结构：
    - ``blocks``：若干有序 list，整体按块递增；
    - ``maxes``：每块的最大元素（与 blocks 一一对应），供二分定位；
    - ``size``：元素总数。
    这些成员只在内部使用，查询不会重排任何数据。
    """

    __slots__ = ("blocks", "maxes", "size")

    def __init__(self):
        self.blocks = []
        self.maxes = []
        self.size = 0

    def insert(self, value, player):
        key = (value, player)
        blocks = self.blocks
        if not blocks:
            blocks.append([key])
            self.maxes.append(key)
            self.size = 1
            return

        maxes = self.maxes
        pos = bisect_right(maxes, key)
        if pos == len(blocks):
            pos = len(blocks) - 1
        block = blocks[pos]
        block.insert(bisect_right(block, key), key)
        maxes[pos] = block[-1]

        if len(block) > _MAX_BLOCK:
            mid = len(block) >> 1
            right = block[mid:]
            del block[mid:]
            blocks.insert(pos + 1, right)
            maxes[pos] = block[-1]
            maxes.insert(pos + 1, right[-1])

        self.size += 1

    def remove(self, value, player):
        key = (value, player)
        blocks = self.blocks
        maxes = self.maxes
        pos = bisect_left(maxes, key)
        block = blocks[pos]
        i = bisect_left(block, key)
        if i >= len(block) or block[i] != key:  # 内部一致性保护
            raise KeyError(key)
        del block[i]
        self.size -= 1
        if block:
            maxes[pos] = block[-1]
        else:
            del blocks[pos]
            del maxes[pos]

    def top(self, k):
        """返回按名次升序（分数从高到低）的前 k 个 (player, value)。"""
        out = []
        for block in reversed(self.blocks):
            for value, player in reversed(block):
                out.append((player, value))
                if len(out) >= k:
                    return out
        return out

    def position(self, value, player):
        """返回该元素在升序索引中的 0 基位置（不存在则抛 KeyError）。"""
        key = (value, player)
        blocks = self.blocks
        pos = bisect_left(self.maxes, key)
        if pos >= len(blocks):
            raise KeyError(key)
        block = blocks[pos]
        i = bisect_left(block, key)
        if i >= len(block) or block[i] != key:
            raise KeyError(key)
        offset = 0
        for j in range(pos):
            offset += len(blocks[j])
        return offset + i


class ScoreKeep:
    """按维度维护有序索引的记分板。

    - ``dimensions``：非空维度名序列；为空、含非字符串/空名或重复名时抛 ValueError。
    - ``add(player, scores)``：登记玩家；成功返回 True，重复登记返回 False。
    - ``update(player, dim, delta)``：累加并返回新值；未知玩家按全 0 分登记后累加。
    - ``top(dim, k)``：返回前 k 名 ``[(player, value), ...]``（分数从高到低）。
    - ``rank(player, dim)``：返回 1 基名次；未知玩家抛 ValueError。

    同分时按玩家名升序决定先后（名次因此完全确定）。
    """

    __slots__ = ("_dims", "_dim_index", "_dim_indexes", "_scores")

    def __init__(self, dimensions):
        if isinstance(dimensions, (str, bytes)):
            raise ValueError("dimensions must be a sequence of dimension names")
        try:
            dims = tuple(dimensions)
        except TypeError:
            raise ValueError("dimensions must be a non-empty sequence") from None
        if not dims:
            raise ValueError("dimensions must not be empty")
        if any(not isinstance(d, str) or not d for d in dims):
            raise ValueError("dimension names must be non-empty strings")
        if len(set(dims)) != len(dims):
            raise ValueError("dimension names must be unique")

        self._dims = dims
        self._dim_index = {name: i for i, name in enumerate(dims)}
        # 每维度一份有序索引
        self._dim_indexes = [_DimensionIndex() for _ in dims]
        # player -> 与 _dims 对齐的分数列表
        self._scores = {}

    # ------------------------------------------------------------------ 工具

    def _dim_index_of(self, dim):
        try:
            return self._dim_index[dim]
        except (KeyError, TypeError):
            raise ValueError("unknown dimension: %r" % (dim,)) from None

    @staticmethod
    def _check_player(player):
        if not isinstance(player, str) or not player:
            raise ValueError("player must be a non-empty string")

    # ------------------------------------------------------------------ API

    def add(self, player, scores):
        """登记玩家。重复登记返回 False，其余成功返回 True。"""
        self._check_player(player)
        if player in self._scores:
            return False
        try:
            n = len(scores)
        except TypeError:
            raise ValueError("scores must be a sized sequence") from None
        if n != len(self._dims):
            raise ValueError(
                "scores length %d does not match %d dimensions"
                % (n, len(self._dims))
            )
        values = list(scores)
        self._scores[player] = values
        for index, value in zip(self._dim_indexes, values):
            index.insert(value, player)
        return True

    def update(self, player, dim, delta):
        """将该玩家在 dim 上的分数累加 delta，并返回新值。

        未知玩家按各维度 0 分登记后再累加，因此不会抛错。
        """
        self._check_player(player)
        di = self._dim_index_of(dim)

        values = self._scores.get(player)
        new_value = delta
        if values is None:
            # 未知玩家：以 0 为基线登记，当前维度直接带入 delta。
            values = [0] * len(self._dims)
            values[di] = delta
            self._scores[player] = values
            for i, index in enumerate(self._dim_indexes):
                index.insert(values[i], player)
            return new_value

        old_value = values[di]
        index = self._dim_indexes[di]
        index.remove(old_value, player)
        new_value = old_value + delta
        values[di] = new_value
        index.insert(new_value, player)
        return new_value

    def top(self, dim, k):
        """返回 dim 维度前 k 名：``[(player, value), ...]``，分数从高到低。

        k 小于等于 0 时返回空列表；k 超过人数时返回全部。
        只读取索引尾部（即高分一端），不排序。
        """
        di = self._dim_index_of(dim)
        if k <= 0:
            return []
        return self._dim_indexes[di].top(k)

    def rank(self, player, dim):
        """返回该玩家在 dim 上的 1 基名次（分数从高到低）。"""
        di = self._dim_index_of(dim)
        self._check_player(player)
        values = self._scores.get(player)
        if values is None:
            raise ValueError("unknown player: %r" % (player,))
        index = self._dim_indexes[di]
        position = index.position(values[di], player)
        return index.size - position
