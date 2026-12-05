# scorekeep

## 题面（可直接粘贴）

查榜不能每次全表重排，要按维度分别维护有序索引。构造参数 dimensions 是非空维度名序列，否则抛 ValueError。add(player, scores) 登记返回是否成功；update(player, dim, delta) 累加并返回新值；top(dim, k) 返回前 k 名；rank(player, dim) 返回名次。边界：player 空串、scores 长度不符、dim 未声明、重复 add，都要给出确定行为；其中前三者抛 ValueError，重复 add 返回 False。硬性能：两万玩家三维度十万次 update 与 top(10) 总耗时不超过 300 毫秒；朴素做法每次全量排序，必然超时。结构性要求：必须维护「每维度有序索引」，查询只读索引头部，不得重排。 工作目录为仓库内的 scorekeep/。 验收：cd scorekeep && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd scorekeep && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
