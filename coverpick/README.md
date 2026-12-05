# coverpick

## 题面（可直接粘贴）

找掩体不能只看距离，要先看挡不挡得住威胁方向，再看退路够不够近。构造参数 max_range 为正有限数评估半径，否则抛 ValueError。add_cover(cid, x, y, r) 登记掩体并返回是否成功；add_threat(tid, x, y) 登记威胁；rank(px, py) 返回 (cid, score) 按得分降序；best(px, py) 返回最优 cid 或 None。边界：cid 或 tid 空串、半径非正、坐标 NaN、重复登记，都要给出确定行为；其中前三者抛 ValueError，重复登记返回 False。硬性能：一万掩体、一百威胁下连续一千次 rank 总耗时不超过 300 毫秒；朴素做法每掩体再遍历全部威胁，必然超时。结构性要求：必须维护「威胁角度区间表」，评分只做一次区间查询，不得双层循环。 工作目录为仓库内的 coverpick/。 验收：cd coverpick && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd coverpick && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
