# Communication

Communication 是一个面向用户的沟通协调 skill。

它处理的是需求形成阶段的问题。用户可以带着直觉、感受、困惑或还没有说清楚的想法开始，协调器负责理解表达、组织专业观察、解释判断、继续探索，并在用户明确授权后交接执行。

用户负责目标、感受、优先级、取舍、授权和最终产品验收。协调器负责中间的专业过程。

## 核心流程

```text
用户表达感受或想法
        ↓
协调器判断当前需要什么帮助
        ↓
一个或多个专业代理独立观察、分析和诊断
        ↓
协调器理解并解释给用户
        ↓
用户补充、纠正或继续追问
        ↺ 继续探索
        ↓
形成用户确认的需求
        ↓
用户明确授权实施
        ↓
进入执行、技术审查和产品验收
```

协调器不会要求用户先把模糊感受翻译成专业术语。用户说“这个页面感觉怪怪的”“看起来不高级”，可以直接作为诊断起点。

## 这个 skill 解决什么问题

- 用户知道自己有问题，但暂时说不清原因
- 用户自己也还不知道最终想要什么
- 专业判断需要参与需求形成，而不是只参与最后执行
- 多个专业代理需要保持独立观察，避免互相影响
- 专业判断和用户主观感受需要同时保留
- 讨论、授权、执行、技术审查和产品验收需要明确分开
- 长任务需要可恢复的任务账本和记忆边界

## 安装

把 `communication/` 目录安装到你的 skill 目录，并让会话能够发现它。

例如：

```sh
cp -R communication <skills-root>/communication
```

如果使用环境支持 skill 元数据，可以一起使用：

- `communication/SKILL.md` 是核心规则
- `communication/agents/openai.yaml` 是可选的技能展示和默认提示元数据

安装后，协调器需要能够读取两份正式文件：

```text
<shared-skills-root>/communication/SKILL.md
<shared-rules-root>/agent-roles.md
```

不同使用环境可以把这两份文件放在各自的共享规则目录。多个会话应读取同一份正式内容。

## 快速接入项目

先定义变量：

```sh
COMMUNICATION_SKILL=<communication 技能目录>
PROJECT_ROOT=<项目根目录>
TASK_ID=<任务标识>
RUNTIME="$COMMUNICATION_SKILL/scripts/communication_runtime.py"
```

初始化项目协调目录和任务账本：

```sh
python3 "$RUNTIME" project-init "$PROJECT_ROOT"
python3 "$RUNTIME" task-init "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --title "<任务标题>"
```

读取记忆并生成当前任务摘要：

```sh
python3 "$RUNTIME" memory-list personal --status confirmed
python3 "$RUNTIME" memory-list project \
  --project-root "$PROJECT_ROOT" \
  --status confirmed
python3 "$RUNTIME" memory-slice "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --role coordinator
```

需求尚未形成时，协调器创建诊断交接，组织专业代理独立观察。代理报告归档到任务目录：

```sh
python3 "$RUNTIME" dispatch-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --json-file dispatch-plan.json

python3 "$RUNTIME" report-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --role <role> \
  --json-file report.json
```

用户明确授权后，创建执行交接：

```sh
python3 "$RUNTIME" handoff-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --role <role> \
  --json-file execution-handoff.json
```

执行完成后归档独立审查：

```sh
python3 "$RUNTIME" review-write "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --json-file review.json
```

在 compact 或中断前保存任务快照：

```sh
python3 "$RUNTIME" task-snapshot "$PROJECT_ROOT" \
  --task-id "$TASK_ID" \
  --json-file snapshot.json
```

## 项目目录

```text
<project>/
├── AGENTS.md
└── .communication/
    ├── memory/
    │   ├── index.md
    │   ├── records/
    │   ├── candidates/
    │   └── events.log
    └── work/
        └── <task-id>/
            ├── brief.md
            ├── ledger.md
            ├── memory-slice.md
            ├── events.log
            ├── handoffs/
            ├── reports/
            ├── reviews/
            └── evidence/
```

## 记忆边界

- 个人记忆保存已确认的稳定偏好和工作习惯
- 项目记忆保存已确认的项目事实、决策和实践
- 任务目录保存当前任务的过程记录和证据
- 新发现先进入候选记录，不会自动升级为长期记忆
- 新事实推翻旧记录时创建新记录，并保留替代关系
- 用户要求遗忘时删除选中记录，只保留最小审计事件

## 授权边界

讨论、诊断和需求形成阶段不修改业务产物。

执行交接必须包含：

- 用户原始表达
- 已确认目标
- 范围内和范围外
- 约束
- 明确授权及其原文
- 技术验收标准
- 产品验收标准
- 独立审查计划

执行代理只能在授权范围内工作。技术完成和产品验收是两个不同状态，技术审查通过不等于用户已经接受产品。

## 执行工作流适配

`communication` 负责沟通、诊断、授权、任务记录、结果汇总和验收交接。

仓库还提供一个可选的执行工作流适配器：

```sh
python3 communication/scripts/superpowers_adapter.py select <task-json>
python3 communication/scripts/superpowers_adapter.py handoff <execution-handoff.json> --out <task-package.md>
python3 communication/scripts/superpowers_adapter.py result <result-json> --out <report.md>
```

适配器只做工作流建议、交接校验和结果格式转换，不替用户授权，也不替用户做产品验收。

## 文档索引

- [架构图](communication/architecture.html)
- [核心 skill](communication/SKILL.md)
- [最小协议](communication/references/protocol.md)
- [运行记录协议](communication/references/runtime.md)
- [项目接入说明](communication/references/project-integration.md)
- [执行工作流适配器](communication/references/superpowers.md)

## 验证

本地已验证：

- Python 脚本可以编译
- 项目和任务目录可以初始化
- 派发计划、代理报告和独立审查可以归档
- 记忆候选可以确认并生成任务摘要
- 执行交接可以校验并生成任务包
- 结果报告可以区分技术完成和产品待验收
- 任务快照可以写入 compact 事件
- 源 skill 与共享安装目录保持一致

运行基础检查：

```sh
python3 -m py_compile communication/scripts/communication_runtime.py \
  communication/scripts/superpowers_adapter.py
git diff --check
```

## 当前范围

这个仓库提供沟通协议、任务记录、记忆接口、交接格式和执行工作流适配器。专业代理的具体运行由当前会话负责，代理返回的结果通过任务目录归档并交回协调器。

具体模型和使用环境通过角色、任务交接和报告接口接入，项目本身保持领域无关。

## 贡献

如果你发现协议不清楚、任务恢复失败、记忆边界不一致或实际使用中出现新的协作问题，欢迎提交 issue 或 pull request，并附上：

- 当前使用场景
- 用户原始表达
- 任务目录中的相关记录
- 实际结果和未验证项
- 你认为应该改变的行为

请优先修改规范来源和协议接口，再同步更新示例与文档。

## 许可证

仓库尚未选择开源许可证。正式公开前，请补充适合项目需求的许可证文件。
