# respawnquota

## 题面（可直接粘贴）

复活点还受队伍配额限制：同一队一次不能超过配额，否则一边会被瞬间填满。构造参数 slots 为正整数每批名额，delay 与 iframe 为正有限数，quota 为正整数每队配额，否则抛 ValueError。plan(events) 对 [(时刻, 队伍)] 排序后分批，返回最少批次数；schedule() 返回每批 (批号, 时刻, 队伍计数)；overflow() 返回被挤人数；team_batches(team) 返回该队占用批次数。边界：时刻非递增、时刻为负、iframe 为 0、quota 为 0、空序列，都要给出确定行为；其中前四类抛 ValueError，空序列返回 0 批。硬性能：二十万事件分批一次总耗时不超过 250 毫秒；朴素做法逐批重排，必然超时。结构性要求：必须维护「当前批余量 + 上批无敌截止 + 每队已用配额」三张状态。领域约束：任意一批内任一队伍人数必须不超过 quota，且批内总人数不超过 slots。 工作目录为仓库内的 respawnquota/。 验收：cd respawnquota && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd respawnquota && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
