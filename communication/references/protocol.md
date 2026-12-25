# 沟通 v2 最小协议

本文件定义沟通协调器在诊断、记忆和执行交接时使用的最小结构。它是沟通规则的接口，不创建独立协调器，也不替代项目执行流程。

## 1. 阶段和边界

```text
intake → diagnosis → synthesis → decision → handoff → technical_review → product_acceptance
```

- `intake` 接收用户表达并保留原文。
- `diagnosis` 调查事实或组织只读专业观察。
- `synthesis` 综合证据，解释判断，接收用户补充。
- `decision` 记录用户确认的目标、取舍和未决分歧。
- `handoff` 只在明确授权后交给执行工作流。
- `technical_review` 检查技术产物和证据。
- `product_acceptance` 由用户判断是否达到产品目标。

在 `diagnosis`、`synthesis` 和 `decision` 阶段禁止修改业务产物。`decision` 里的“同意方向”仍不等于 `handoff` 授权，除非用户同时确认具体行动或交接。

## 2. 诊断任务交接

诊断任务使用 `diagnostic-handoff.v1`。必须保留用户原话，并明确当前只是帮助理解问题。

```yaml
schema: diagnostic-handoff.v1
conversation_id: ""
phase: diagnosis
raw_user_expression: ""
stage: independent # independent | feedback_aware | single_pass
agent_visibility: withheld_until_stage_2 # visible | withheld_until_stage_2
independent_context: true
object_or_context: ""
product_goal: ""
target_users_and_scene: ""
question_to_answer: ""
diagnostic_mode: independent # independent | feedback_aware | single_pass
allowed_scope:
  - read_only_observation
must_not:
  - modify_business_artifacts
  - present_inference_as_user_requirement
agent_autonomy: "自主选择观察维度、方法和比较基准，并说明依据"
deliverables:
  - observations
  - standards_or_benchmarks
  - professional_judgments
  - relation_to_user_feeling
  - alternatives_and_uncertainty
  - what_would_change_judgment
evidence_required: []
unresolved_assumptions: []
status: pending # pending | active | complete | blocked | cancelled
```

对容易受到评价暗示影响的任务，至少生成两个阶段结果：

- `stage: independent`，提供对象、目标和场景，不提供用户评价。
- `stage: feedback_aware`，提供同一份用户原话和第一阶段结果，检查反馈是否揭示遗漏、哪些现象能解释感受、哪些只是偏好，以及是否改变判断。

两个阶段使用独立上下文。协调器比较证据和理由，不用代理数量或多数意见替代判断。

## 3. 专业代理计划

协调器可以使用 `agent-dispatch-plan.v1` 记录需要哪些角色和交付物。这个计划描述任务需要，不描述具体启动方式。

```yaml
schema: agent-dispatch-plan.v1
conversation_id: ""
task_kind: investigation # investigation | planning | execution | review | verification
diversity_required: true
slots:
  - role: fact_investigator
    independent_context: true
    write_scope: read_only
    deliverables:
      - observations
      - evidence
  - role: skeptical_reviewer
    independent_context: true
    write_scope: read_only
    deliverables:
      - judgments
      - uncertainties
status: planned # planned | dispatched | partial | blocked | complete
limitations: []
```

具体的代理启动和报告回收由当前接入方式完成，不改变上面的角色、范围和交付要求。

## 4. 诊断报告

代理返回 `diagnostic-report.v1`。事实与判断必须分开。

```yaml
schema: diagnostic-report.v1
conversation_id: ""
agent_role: ""
independent_context: true
handoff_ref: ""
stage: independent # independent | feedback_aware | single_pass
status: complete # complete | partial | blocked
facts: []
standards: []
judgments: []
relation_to_user_feeling: []
alternative_explanations: []
uncertainties: []
changed_from_prior_stage: false
change_reasons: []
proposals: []
evidence: []
next_questions: []
```

`proposals` 是代理新想法，不能写入用户需求。每个判断应能回指事实、规范或明确的经验依据。证据不足时写入 `uncertainties`，不要补写确定结论。

## 5. 协调器综合记录

协调器可以使用 `synthesis-note.v1` 保存当前理解。

```yaml
schema: synthesis-note.v1
conversation_id: ""
raw_user_expressions: []
confirmed_facts: []
professional_standards: []
agent_findings: []
coordinator_inferences: []
proposals: []
user_confirmed:
  goal: ""
  decisions: []
  scope: []
  acceptance: []
open_disagreements: []
view_changes:
  - prior: ""
    new: ""
    reason: ""
mainline: ""
side_branches: []
current_phase: synthesis # intake | diagnosis | synthesis | decision | handoff | technical_review | product_acceptance
next_step: ""
```

## 6. 明确授权

授权使用 `authorization.v1`。授权必须绑定具体行动和范围。

```yaml
schema: authorization.v1
conversation_id: ""
status: none # none | explicit | revoked | expired
requested_action: ""
scope_in: []
scope_out: []
evidence: "用户明确要求开始、确认具体行动或确认交接的原话"
issued_by: user
issued_at: ""
expires_at: ""
notes: ""
```

只有 `status: explicit` 才能进入执行交接。无法确定“好的”“继续”对应哪一个具体行动时，授权保持 `none`。提交、推送、部署、删除数据、修改外部系统和发送外部消息，需要在范围中明确写出。

## 7. 执行交接

授权后使用 `execution-handoff.v1`。

```yaml
schema: execution-handoff.v1
conversation_id: ""
from_role: communication_coordinator
to_workflow: ""
raw_user_request: ""
confirmed_goal: ""
user_confirmed_decisions: []
scope_in: []
scope_out: []
constraints: []
evidence_refs: []
unresolved_assumptions: []
open_questions: []
authorization:
  status: explicit
  scope: []
  evidence: ""
technical_acceptance:
  required: true
  criteria: []
  evidence_expected: []
product_acceptance:
  owner: user
  criteria: []
  evidence_expected: []
review_plan:
  fresh_context: true
  reviewer_role: ""
  basis_refs: []
memory:
  read_refs: []
  write_candidates: []
side_effect_policy: scoped # none | scoped | explicit
status: pending # pending | accepted | active | complete | blocked | cancelled
```

执行代理只能在 `scope_in` 中工作。需要扩大范围时，回报新的范围和理由，等待协调器取得新的明确授权。执行完成不自动等于产品验收完成。

## 8. 记忆接口

读取时先声明用途和范围。

```yaml
schema: memory-read.v1
purpose: ""
query: ""
scope: personal | project
needed_for: diagnosis | synthesis | handoff
```

写入时先提交候选，除非用户明确确认该内容是稳定偏好或决策。

```yaml
schema: memory-write-candidate.v1
scope: personal | project
kind: preference | decision | fact | practice
statement: ""
applies_when: ""
avoid_when: ""
source: ""
evidence_refs: []
confidence: ""
last_verified: ""
status: candidate
```

一次性推断、未验证判断、代理报告和任务过程不自动写入长期记忆。
