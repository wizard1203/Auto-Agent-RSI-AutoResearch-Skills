# Multi-Agent 项目协作 Skills

这套 18 个 Skill 用于从立项、分工、执行、验收到交付与复盘的项目协作。日常从 [ma-project](skills/ma-project/SKILL.md) 进入，按任务依赖、风险和可用资源选择单 Agent、扁平协作或分层管理。

[阅读 20 页设计报告](output/pdf/multi-agent-project-design.pdf) · [下载完整 Skill 包](output/multi-agent-project-skills.zip) · [浏览所有角色](skills/) · [查看协作协议](skills/ma-project/references/protocol.md)

## 使用

将 `skills/` 下的 `ma-*` 文件夹一起放入宿主的技能目录，保持同级关系。也可以让 Agent 直接读取仓库中的 `skills/ma-project/SKILL.md`。

> 用 $ma-project 接管当前项目。先核对已有成果和未决事项，再按需要安排并行工作。通过真实入口验证交付，汇报已通过的范围、剩余风险和需要我决定的事项。

| 项目阶段 | 可按需调用的 Skill |
|---|---|
| 统筹、立项与规划 | `ma-project`、`ma-portfolio`、`ma-product`、`ma-plan`、`ma-lead` |
| 调研、设计与执行 | `ma-research`、`ma-architect`、`ma-execute` |
| 评审、验收与运营 | `ma-review`、`ma-verify`、`ma-release`、`ma-ops` |
| 沟通、决策与接续 | `ma-comms`、`ma-decide`、`ma-memory`、`ma-recover` |
| 绩效与改进 | `ma-evaluate`、`ma-improve` |

真实并行、权限隔离和跨会话唤醒取决于执行宿主的能力。[宿主衔接说明](skills/ma-project/references/runtime.md)

## 本地工具与测试

用 Python 3.9 或更高版本运行。三个只读工具分别用于[检查任务依赖](skills/ma-project/references/board.md)、[检索项目记忆](skills/ma-memory/references/records.md)和[计算批次指标](skills/ma-evaluate/references/cohort.md)。

```sh
python3 -B skills/ma-project/scripts/board.py skills/ma-project/assets/example-board.json
python3 -B skills/ma-memory/scripts/recall.py skills/ma-memory/assets/example-memory.jsonl --project demo --version export-v2 --as-of 2026-12-13 --term 零值
python3 -B skills/ma-evaluate/scripts/metrics.py skills/ma-evaluate/assets/example-cohort.json
python3 -B -m unittest discover -s tests
```
