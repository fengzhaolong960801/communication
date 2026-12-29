# Communication AI / Maintainer Guide

这份文档面向 AI 协调器、维护者和接入开发者，不是普通用户操作说明。

普通用户请先阅读 [README.md](README.md)。

## 读取顺序

用户面对的主会话开始调查、设计、实现、评审或测试前，读取：

1. `~/.agents/skills/communication/SKILL.md`
2. `~/.agents/rules/agent-roles.md`
3. 当前项目的 `AGENTS.md`
4. 任务对应的 `.communication/work/<task-id>/` 记录

`SKILL.md` 定义协调行为，`agent-roles.md` 定义专业角色，项目 `AGENTS.md` 只定义项目约束和质量命令。

## 协调器职责

协调器负责：

- 保留用户原始表达
- 判断当前阶段和需要的帮助
- 组织一个或多个专业代理
- 综合事实、规范、判断和不确定性
- 和用户共同形成目标、范围和验收方式
- 记录明确授权
- 交接执行工作
- 归档报告、证据和独立审查
- 把中间复杂度留在协调器内部

用户只负责目标、感受、优先级、取舍、授权和最终产品验收。

## 任务生命周期

```text
intake
  → diagnosis
  → synthesis
  → decision
  → handoff
  → technical_review
  → product_acceptance
```

在 `diagnosis`、`synthesis` 和 `decision` 阶段不修改业务产物。`handoff` 必须绑定明确授权和范围。

## 项目接入

定义：

```sh
COMMUNICATION_SKILL=<communication 技能目录>
PROJECT_ROOT=<项目根目录>
TASK_ID=<任务标识>
RUNTIME="$COMMUNICATION_SKILL/scripts/communication_runtime.py"
```

初始化：

```sh
python3 "$RUNTIME" project-init "$PROJECT_ROOT"
python3 "$RUNTIME" task-init "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --title "<任务标题>"
```

生成任务记忆摘要：

```sh
python3 "$RUNTIME" memory-list personal --status confirmed
python3 "$RUNTIME" memory-list project --project-root "$PROJECT_ROOT" --status confirmed
python3 "$RUNTIME" memory-slice "$PROJECT_ROOT" --task-id "$TASK_ID" --role coordinator
```

## 诊断与报告

诊断交接使用 `diagnostic-handoff.v1`，代理报告使用 `diagnostic-report.v1`。

派发计划、报告和独立审查写入任务目录：

```sh
python3 "$RUNTIME" dispatch-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" --json-file dispatch-plan.json

python3 "$RUNTIME" report-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" --role <role> --json-file report.json

python3 "$RUNTIME" review-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" --json-file review.json
```

代理报告必须把事实、专业规范、判断、感受关系、替代解释、不确定性和证据分开。协调器比较证据和推理，不使用多数意见替代判断。

## 授权与执行交接

执行交接使用 `execution-handoff.v1`，至少包含：

- 用户原始表达
- 已确认目标
- 范围内和范围外
- 约束
- 明确授权及其原文
- 技术验收标准
- 产品验收标准
- 独立审查计划

执行工作流适配器是可选的：

```sh
python3 communication/scripts/superpowers_adapter.py select <task-json>
python3 communication/scripts/superpowers_adapter.py handoff <execution-handoff.json> --out <task-package.md>
python3 communication/scripts/superpowers_adapter.py result <result-json> --out <report.md>
```

适配器只推荐、校验和格式转换，不授予授权，也不替用户验收产品。

## 恢复与 compact

compact 或中断前写入快照：

```sh
python3 "$RUNTIME" task-snapshot "$PROJECT_ROOT" \
  --task-id "$TASK_ID" --json-file snapshot.json
```

恢复时依次读取：

1. `brief.md`
2. 最新 `ledger.md`
3. `events.log` 尾部
4. `memory-slice.md`
5. 下一步需要的已确认记忆

状态不清楚时记录不确定性，不从压缩后的对话片段推断授权。

## 详细文档

- [核心协调规则](communication/SKILL.md)
- 角色规则：`~/.agents/rules/agent-roles.md`
- [最小协议](communication/references/protocol.md)
- [运行记录协议](communication/references/runtime.md)
- [项目接入协议](communication/references/project-integration.md)
- [执行工作流适配器](communication/references/superpowers.md)
