"""按维度维护有序索引的积分榜。

每个维度持有一个 :class:`_OrderedIndex`：分块的升序序列，块内用
:mod:`bisect` 定位，块间用每块首键组成的边界数组二分定位。
``update`` 只在索引内做局部删除/插入，``top`` 只读索引头部，
``rank`` 由块位置推算名次——任何查询都不会重排整张表。
"""

from bisect import bisect_left, bisect_right

# 单块目标容量；超过两倍容量时分裂，删除后过小则与邻块合并。
_BLOCK_SIZE = 750
_MAX_BLOCK = _BLOCK_SIZE * 2
_MIN_BLOCK = _BLOCK_SIZE // 2


class _OrderedIndex:
    """单维度有序索引（升序），键为 ``(score, seq)``，seq 唯一保证键不重复。

    分数严格有序；seq 仅用于在同分时给出确定且稳定的次序。
    名次按分数稠密排名，与 seq 无关（见 :meth:`rank_of`）。

    块结构：``blocks`` 中每块是 ``[keys, players]`` 两个平行列表，
    ``bounds`` 保存每块首键，块间键域互不相交。
    """

    __slots__ = ("blocks", "bounds")

    def __init__(self):
        self.blocks = []
        self.bounds = []

    def _locate(self, key):
        """返回键所属块的下标与块（最后一个首键 <= key 的块）。"""
        i = bisect_right(self.bounds, key) - 1
        if i < 0:
            i = 0
        return i, self.blocks[i]

    def insert(self, key, player):
        blocks = self.blocks
        if not blocks:
            blocks.append([[key], [player]])
            self.bounds.append(key)
            return
        i, block = self._locate(key)
        keys, players = block
        old_first = keys[0]
        pos = bisect_left(keys, key)
        keys.insert(pos, key)
        players.insert(pos, player)
        if len(keys) > _MAX_BLOCK:
            half = len(keys) // 2
            blocks[i:i + 1] = [
                [keys[:half], players[:half]],
                [keys[half:], players[half:]],
            ]
            # 增量替换两块的首键，避免 O(块数) 重建边界。
            self.bounds[i:i + 1] = [blocks[i][0][0], blocks[i + 1][0][0]]
        elif keys[0] != old_first:
            # 新键成为块首，局部校正该块边界。
            self.bounds[i] = key

    def remove(self, key, player):
        blocks = self.blocks
        i, block = self._locate(key)
        keys, players = block
        pos = bisect_left(keys, key)
        if pos >= len(keys) or keys[pos] != key or players[pos] != player:
            return False
        old_first = keys[0]
        keys.pop(pos)
        players.pop(pos)
        bounds = self.bounds
        if not keys:
            # 整块清空：块与边界一起删除。
            blocks.pop(i)
            bounds.pop(i)
        elif len(keys) < _MIN_BLOCK and len(blocks) > 1:
            # 块过小：与相邻块合并（相邻块键域不相交，按序拼接即有序），
            # 合并后超大则重新对半分裂，避免长期更新导致块碎片化。
            j = i + 1 if i + 1 < len(blocks) else i - 1
            other = blocks[j]
            if j < i:
                mk, mp = other[0] + keys, other[1] + players
                lo = j
            else:
                mk, mp = keys + other[0], players + other[1]
                lo = i
            if len(mk) > _MAX_BLOCK:
                half = len(mk) // 2
                blocks[lo:lo + 2] = [
                    [mk[:half], mp[:half]],
                    [mk[half:], mp[half:]],
                ]
                bounds[lo:lo + 2] = [
                    blocks[lo][0][0], blocks[lo + 1][0][0],
                ]
            else:
                blocks[lo:lo + 2] = [[mk, mp]]
                bounds[lo:lo + 2] = [mk[0]]
        elif keys[0] != old_first:
            # 块未合并但首键漂移（删的恰是原块首，或同分段整体左移），
            # 局部校正该块边界即可。
            bounds[i] = keys[0]
        return True

    def head(self, k):
        """只读索引头部，返回分数最高的前 k 个 ``(player, score)``。

        全部块按 ``(score, seq)`` 升序首尾相接，故块间从高分块向低分块
        推进、块内逆序扫描即得降序榜。全程只读，不移动、不重排任何条目。
        """
        out = []
        blocks = self.blocks
        b = len(blocks) - 1
        while b >= 0 and len(out) < k:
            keys, players = blocks[b]
            take = min(len(keys), k - len(out))
            base = len(keys)
            for t in range(base - 1, base - 1 - take, -1):
                out.append((players[t], keys[t][0]))
            b -= 1
        return out

    def rank_of(self, key):
        """返回 key 的稠密名次（1 起算；同分并列，后续名次紧随：1,1,2）。

        名次 = 分数严格更高的**不同分数**个数 + 1。从 key 所在位置沿
        全局升序序列向后扫描（含后续各块），用前一条目的分数去重——
        同分段即使跨越块边界也只计一次。
        """
        i, block = self._locate(key)
        keys = block[0]
        score = key[0]
        pos = bisect_right(keys, (score, float("inf"))) - 1
        distinct = 1
        prev = score
        j = pos + 1
        nk = len(keys)
        while j < nk:
            sc = keys[j][0]
            if sc != prev:
                distinct += 1
                prev = sc
            j += 1
        b = i + 1
        blocks = self.blocks
        nblocks = len(blocks)
        while b < nblocks:
            for k in blocks[b][0]:
                sc = k[0]
                if sc != prev:
                    distinct += 1
                    prev = sc
            b += 1
        return distinct


class ScoreKeep:
    """查榜不能每次全表重排，要按维度分别维护有序索引。"""

    def __init__(self, dimensions):
        try:
            raw = list(dimensions)
        except TypeError:
            raise ValueError("dimensions 必须是非空维度名序列")
        if not raw:
            raise ValueError("dimensions 必须是非空维度名序列")
        seen = set()
        dims = []
        for name in raw:  # 防御性去重，保持声明顺序
            if name not in seen:
                seen.add(name)
                dims.append(name)
        self._dims = tuple(dims)
        self._pos = {name: i for i, name in enumerate(dims)}
        self._index = {name: _OrderedIndex() for name in dims}
        self._data = {}   # player -> [seq, [每维度分数]]
        self._seq = 0

    def _check_dim(self, dim):
        idx = self._index.get(dim)
        if idx is None:
            raise ValueError("未声明的维度: %r" % (dim,))
        return idx

    def add(self, player, scores):
        """登记玩家；成功返回 True，重复登记返回 False。"""
        if not isinstance(player, str) or player == "":
            raise ValueError("player 必须是非空字符串")
        try:
            length = len(scores)
        except TypeError:
            raise ValueError("scores 长度必须与维度数一致")
        if length != len(self._dims):
            raise ValueError("scores 长度必须与维度数一致")
        if player in self._data:
            return False
        seq = self._seq
        self._seq += 1
        vals = list(scores)
        self._data[player] = [seq, vals]
        for dim, val in zip(self._dims, vals):
            self._index[dim].insert((val, seq), player)
        return True

    def update(self, player, dim, delta):
        """在指定维度累加 delta，返回累加后的新值。"""
        idx = self._check_dim(dim)
        rec = self._data.get(player)
        if rec is None:
            # 未登记玩家：先以全零分登记，保证各维度索引始终一致。
            self.add(player, [0] * len(self._dims))
            rec = self._data[player]
        seq, vals = rec
        d = self._pos[dim]
        old = vals[d]
        idx.remove((old, seq), player)
        new = old + delta
        vals[d] = new
        idx.insert((new, seq), player)
        return new

    def top(self, dim, k):
        """返回该维度前 k 名 ``(player, score)``，只读索引头部、不重排。"""
        idx = self._check_dim(dim)
        if k <= 0:
            return []
        return idx.head(k)

    def rank(self, player, dim):
        """返回玩家在该维度的名次（1 起算）。"""
        idx = self._check_dim(dim)
        rec = self._data.get(player)
        if rec is None:
            raise ValueError("未登记的玩家: %r" % (player,))
        seq, vals = rec
        return idx.rank_of((vals[self._pos[dim]], seq))
