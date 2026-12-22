# 项目协调协议 v1

## 1. 任务状态

会话模式和任务状态分开保存。

会话模式可以是：

```text
DISCUSS → PLAN → EXECUTE → VERIFY → REPORT
```

任务状态可以是：

```text
intake
clarifying
brief_ready
authorized
planning
executing
reviewing
verifying
reported
rework
blocked
cancelled
closed
```

标准流程是：

```text
intake → clarifying → brief_ready → authorized → planning
  → executing → reviewing → verifying → reported → closed
```

审查失败时进入 `rework`，修复后回到 `executing`。环境问题进入 `blocked`。用户取消时进入 `cancelled`。未完成的任务不得从 `executing` 直接进入 `reported`。

只有协调器可以改变任务状态。每次状态变化追加到 `events.log`，记录时间、原状态、新状态、操作者、原因、证据和下一步。

## 2. 授权

授权必须绑定范围。用户明确要求“修复代码”时，不自动包含提交、推送、部署、删除数据、修改外部系统或发送外部消息。

任务简报中的授权字段使用以下结构：

```yaml
authorization:
  status: none # none, explicit, or inherited
  scope: []
  evidence: ""
```

没有明确授权时，状态只能停留在 `brief_ready` 或 `planning`。compact 后无法恢复授权范围时，恢复为等待授权。

## 3. 任务文件

任务目录建议使用以下结构：

```text
.codex/work/<task-id>/
  brief.md
  plan.md
  ledger.md
  events.log
  memory-slice.md
  handoffs/
  reports/
  reviews/
  evidence/
```

协调器独占写入 `brief.md`、`plan.md`、`ledger.md` 和 `events.log`。

规划代理写入自己的 report。实现代理写入自己的 result。审查代理写入 review。验证代理写入 evidence 或 verification report。其他代理只能读取这些文件，或者追加自己拥有的文件。

## 4. 任务简报

`brief.md` 使用 `task-brief.v1`：

```yaml
schema: task-brief.v1
task_id: task-001
project: project-name
title: ""
raw_request: ""
intent: ""
goal: ""
scope_in: []
scope_out: []
constraints: []
acceptance: []
acceptance_required: true
authorization:
  status: none
  scope: []
  evidence: ""
roles:
  planner: ""
  implementer: ""
  reviewer: ""
  verifier: ""
inputs: []
open_questions: []
created_at: ""
updated_at: ""
```

每个 handoff 必须带任务目标、输入、允许范围、禁止事项、交付物、验收标准、证据要求和未解决假设。

`handoffs/<role>.md` 使用 `handoff.v1`：

```yaml
schema: handoff.v1
task_id: task-001
from_role: coordinator
to_role: implementer
purpose: ""
brief_ref: "brief.md"
allowed_scope: []
must_not: []
inputs: []
deliverables: []
acceptance: []
evidence_required: []
unresolved_assumptions: []
commands_allowed: []
side_effect_policy: none | scoped | explicit
status: pending # pending, active, complete, blocked, or cancelled
created_at: ""
```

## 5. 账本和报告

`ledger.md` 使用 `task-ledger.v1`：

```yaml
schema: task-ledger.v1
task_id: task-001
phase: executing
status: executing
current_goal: ""
authorization: explicit
constraints: []
decisions: []
completed: []
evidence_refs: []
active_assignments: []
pending: []
blockers: []
risks: []
memory_candidates: []
next_action: ""
last_updated: ""
```

代理报告使用 `result.v1`，必须包含状态、摘要、变更文件、产物、测试或证据、未验证项、风险和记忆候选。`done` 不能作为唯一结果。

```yaml
schema: result.v1
task_id: task-001
role: implementer
status: complete # complete, partial, blocked, or failed
summary: ""
changed_files: []
artifacts: []
tests: []
evidence: []
unverified: []
risks: []
memory_candidates: []
next_recommendation: ""
created_at: ""
```

## 6. 独立审查

审查代理使用 fresh context，至少接收：

- 当前任务简报或规格
- 验收标准
- 代码差异或产物差异
- 测试、截图、日志或测量证据

审查代理不默认读取实现者的完整叙述。review 使用 `review.v1`：

```yaml
schema: review.v1
task_id: task-001
reviewer: reviewer
basis_refs:
  brief: ""
  diff: ""
  evidence: ""
decision: pass # pass, pass_with_risks, rework, or blocked
findings: []
coverage: ""
unverified: []
created_at: ""
```

每条 finding 至少说明严重程度、对应验收标准、证据和建议动作。

## 7. 项目记忆

项目记忆使用一份 canonical store，再按角色生成 `memory-slice.md`。代理不能直接覆盖 canonical memory，只能提交候选。

记忆记录使用 `memory-record.v1`：

```yaml
schema: memory-record.v1
id: memory-001
scope: global | project
status: candidate # candidate, confirmed, superseded, or rejected
kind: preference | decision | fact | practice
statement: ""
source: user | test | review | inference
evidence_refs: []
applies_to: ""
confidence: low | medium | high
confirmed_by: ""
last_verified: ""
supersedes: ""
```

用户明确确认的偏好或决策可以直接进入 `confirmed`。单次推断只能进入 `candidate`。被纠正的记录标记为 `superseded`，并指向新记录。`ledger`、原始 transcript、一次性测试结果和未验证猜测不能自动晋级长期记忆。

## 8. Compact 和恢复

40%～50% 是软快照阈值。以下事件也应更新 `ledger.md`：

- 重要决策完成
- 派发代理之前
- 子代理交接之后
- 阶段完成
- 工具输出明显变长
- 对话重复或失焦
- 会话结束或平台即将压缩

账本至少保留当前目标、模式、授权、约束、已确认决策、完成项和证据、活动派发、未决问题、阻塞项、风险、记忆候选和下一步。

恢复时先读取 `ledger.md`、项目记忆索引、当前 brief 和最近相关的 report、review、evidence。检查已有派发，避免重复执行。授权不清时回到等待授权。

## 9. 最终汇报

最终汇报固定包含：

- 当前状态
- 已完成内容
- 变更文件或产物
- 测试和验证证据
- 未验证内容
- 剩余风险
- 需要用户决定的事项
- 是否需要返工

只有验收标准满足、证据完整、未决事项已经处理，任务才进入 `closed`。
