# 可选的本地看板检查

在 ma-project 目录下用 Python 3.9+ 运行。已有系统时用原任务记录，按需只读导出，避免另建竞争性的进展数据。

```sh
python3 scripts/board.py assets/example-board.json
```

示例中 A 的接口通过、精度待核，B 被拒收。仅依赖接口的 C 可进入候选，集成 D 等待上游。按需把示例另存到获准的项目目录，替换示例事实。更新后再运行。输出只是来自快照的判断，运行者要核实证据文件、真实权限和接手状态。

- 顶层 goal 是目标，free_slots 是扣除在途、预算与宿主上限后的可用槽位，零会阻止新增候选。任务数组顺序是本轮优先级。reserved_writes 列出外部占用或状态不明的资源名，同一资源只标一次。没有可开工授权的任务用 blocked 并写 reason。
- 每项含 id、owner、verifier、contract_revision、phase、next、checks、deps、writes。写范围使用统一、互斥的资源标识，读任务用空数组。脚本比较精确标识，目录嵌套、别名和符号链接要由提供者预先归一。预约冲突源应解除后再派。
- phase 可用 queued、running、submitted、blocked、stopped。运行或已提交需 run_id，提交需 artifact（版本或摘要标识）。blocked 和 stopped 需 reason。失败后要重试时保留旧事件，删除快照中的过期 review、run_id 与 artifact，换为 queued，实际开工才填新 run_id。
- checks 是全部必验项。gates 是约束本任务所有释放的判据子集。每条 deps 指定上游 task、精确 artifact 和所需 checks。另可锁定上游 contract_revision 和 run_id，给出的每个值都必须匹配，未知键会报错。若产物标识会被复用，必须补上约定版本和实际运行号，或直接采用不可复用的产物摘要和已确认约定。占位版本在实际提交和复核前无法释放。所有上游依赖沿链重新检查。
- review 仅对当前提交生效。逐项 verdict 与 evidence 说明观测和证据入口。缺项视为未验证。independent=true 时拒绝执行者自签。实际独立性、证据真假、验收权限、是否须全项通过均由人或可信系统核实。
- candidate_batch 给出按资源与先后顺序可考虑启动的任务。recorded_review 为本地复核记录，usable_checks 才反映上游与全局条件。脚本不写入、不审批、不派发、不预占资源、不自动宣布结项。输入结构或环路错误返回 2，已有写入冲突返回 1，其余返回 0，退出码 0 可包含验收失败或阻塞。

决策、事件、外部动作和接手记录留在[协作协议](protocol.md)所指的原记录中。候选进入真实执行前再次确认快照仍有效。
