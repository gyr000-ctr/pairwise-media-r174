# interruptbudget

## 题面（可直接粘贴）

抢占不是免费的：每帧有抢占预算，超了就拒绝，而不是把对方一直踢下去。构造参数 window 为正有限数，budget 为正整数，否则抛 ValueError。submit(action, prio, t) 返回是否立即生效；current() 返回当前动作；finish(t) 返回弹出的下一个；preempted() 返回成功抢占数；rejected(action) 返回该动作因超预算被拒次数。边界：action 空串、prio 为负、t 倒退、重复提交、预算用尽后提交，都要给出确定行为；其中前三类抛 ValueError，重复提交返回 False，预算用尽返回 False。硬性能：二十万次 submit 与 finish 交替执行总耗时不超过 300 毫秒；朴素做法每次全量重排，必然超时。结构性要求：必须维护「按优先级分桶的待播队列 + 每帧抢占计数」两张结构，计数随帧号重置。领域约束：同一帧内成功抢占次数不得超过 budget，超出必须拒绝并计入 rejected，且不得改动当前动作。 工作目录为仓库内的 interruptbudget/。 验收：cd interruptbudget && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd interruptbudget && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
