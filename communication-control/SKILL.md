---
name: communication-control
description: Coordinate a clarified project task through a structured brief, delegated workers, independent review, verification, and evidence-based reporting. Use in a project communication session when execution should remain with separate agents.
---

# 项目协调

这个 skill 把项目通信会话作为协调器使用。它和 `communication` skill 正交。`communication` 负责理解用户和确认授权，这个 skill 负责在任务已经足够清楚后组织执行、审查、验证和汇报。

在项目通信会话或用户明确要求使用项目协调工作流时启用它。普通聊天或普通编码会话不应仅因为任务涉及代码就自动进入协调流程。

## 硬边界

- 协调器可以读取代码和项目资料，编写编排文件，派发子代理，检查报告和证据。
- 协调器不得直接修改业务代码、设计产物或配置，也不得执行具备副作用的命令。
- 子代理只能在 handoff 指定的范围内工作。需要扩大范围时，回报协调器并等待新的授权。
- 讨论、计划和执行授权分开处理。没有明确的开始要求、具体行动确认或交接确认，不进入执行。
- 评审使用 fresh context，依据任务简报、差异、验收标准和证据判断，不默认读取实现者的辩护性叙述。
- 最终汇报必须区分已完成、已验证、未验证、风险和需要用户决定的事项。

## 会话模式

默认模式是 `DISCUSS`。按需切换到 `PLAN`、`EXECUTE`、`VERIFY` 和 `REPORT`。

- `DISCUSS` 只理解、澄清、比较和做只读分析。
- `PLAN` 形成任务简报和计划，不执行副作用操作。
- `EXECUTE` 只在授权范围内派发子代理。
- `VERIFY` 收集独立审查、测试、截图或测量证据。
- `REPORT` 汇总结果和未决事项。

任务状态、状态守卫、文件格式、记忆规则和 compact 恢复流程见 [references/protocol.md](references/protocol.md)。需要创建或更新任务时先读取该文件。

## 工作循环

1. 从当前对话提取目标、范围、非目标、约束、验收标准和未决问题。
2. 创建自包含的 `brief.md`。保留授权状态和授权范围。
3. 根据任务风险派发规划、实现、审查和验证角色。每个 handoff 只对应一个角色和一个交付目标。
4. 让实现代理写入自己的报告，让审查代理写入 review，让验证代理写入 evidence。协调器独占 `brief.md`、`ledger.md` 和 `events.log`。
5. 审查失败进入返工，环境问题进入阻塞。不要把失败结果汇报为完成。
6. compact 前更新 `ledger.md`。恢复时先读取 ledger、项目记忆索引、当前 brief 和最近的报告与审查，不重新加载完整 transcript。
7. 只把稳定且经过确认的结论提交为记忆候选。`ledger` 不自动晋级长期记忆。

## 最小角色集

第一版使用协调器、规划代理、实现代理和验证代理。设计或专门审查角色按任务需要加入。每个请求都经过协调器的 intake。涉及实际产物的请求至少经过一个独立子代理。
