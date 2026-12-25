# communication 项目接入说明

本文说明如何把 communication 接入一个项目，并按固定顺序启动和恢复任务。项目记录统一存放在 <project>/.communication/，个人记忆存放在 ~/.communication/memory/personal/。

## 正式文件

开始工作前读取：

- ~/.agents/skills/communication/SKILL.md
- ~/.agents/rules/agent-roles.md

它们是沟通协议和角色边界的唯一正式来源。项目根目录的 AGENTS.md 只保存项目约束、质量命令和协调目录路径，不复制沟通协议。

## 项目约束模板

项目 AGENTS.md 可以声明：

```text
## communication

memory_path: .communication/memory
work_path: .communication/work
quality_commands:
  - <项目格式化或静态检查命令>
  - <项目测试命令>
  - <项目构建命令>
```

项目约束只说明项目自己的事实和命令。沟通规则、代理角色、授权边界和记忆协议由正式文件提供。

## 任务接入顺序

### 1. 初始化项目协调目录

```sh
python3 scripts/communication_runtime.py project-init <project-root>
```

这个命令创建缺失的项目记忆目录、记忆索引和任务工作根目录，不修改业务源码，也不搬迁或删除旧记录。

### 2. 初始化任务账本

```sh
python3 scripts/communication_runtime.py task-init <project-root> \
  --task-id <task-id> \
  --title "<任务标题>"
```

任务目录包含：

```text
.communication/work/<task-id>/
├── brief.md
├── ledger.md
├── memory-slice.md
├── events.log
├── handoffs/
├── reports/
├── reviews/
└── evidence/
```

协调器把已确认目标、范围和验收标准写入 brief.md，把阶段、授权、证据、未决项和下一步写入 ledger.md。

### 3. 读取记忆并生成任务摘要

```sh
python3 scripts/communication_runtime.py memory-list personal --status confirmed
python3 scripts/communication_runtime.py memory-list project \
  --project-root <project-root> --status confirmed

python3 scripts/communication_runtime.py memory-slice <project-root> \
  --task-id <task-id> --role coordinator
```

先读索引摘要，再按任务需要读取具体记录。任务摘要只包含本任务需要的记录，不把全部个人记忆或项目记忆发送给所有代理。

### 4. 组织诊断

需求尚未形成或用户只表达感受时，创建 diagnostic-handoff.v1，保留用户原话，要求专业代理只读观察并返回 diagnostic-report.v1。

对容易受到评价暗示影响的任务，先做独立评估，再做反馈后复评。两个阶段的结果分开保存，协调器比较证据和理由。

诊断任务的具体启动方式由当前会话接入完成。communication 规定任务内容、只读边界、交付字段和报告格式，不把某种启动方式写成协议本身。

接入层把协调器生成的计划写入任务目录：

```sh
python3 scripts/communication_runtime.py dispatch-write <project-root> \
  --task-id <task-id> \
  --json-file <dispatch-plan.json>
```

专业代理完成观察后，把报告交回协调器，由协调器归档：

```sh
python3 scripts/communication_runtime.py report-write <project-root> \
  --task-id <task-id> \
  --role <role> \
  --json-file <report.json>
```

### 5. 综合和形成需求

协调器向用户解释事实、规范、判断、感受关系和不确定性，接收用户补充，持续更新综合记录。用户确认目标、范围、取舍和验收方式后，写入 brief 和 ledger。

确认一个方向不自动产生执行授权。

### 6. 记录明确授权

创建 authorization.v1，把用户明确要求的行动、范围和原话写清楚。只有 status: explicit 才能继续执行交接。

### 7. 生成执行交接

```sh
python3 scripts/communication_runtime.py handoff-write <project-root> \
  --task-id <task-id> \
  --role <role> \
  --json-file <execution-handoff.json>
```

执行交接必须包含用户原始表达、已确认目标、范围内外、约束、证据、授权、技术验收、产品验收和审查计划。

如果项目使用执行工作流适配器，可以再把 execution-handoff 转成该工作流的任务包。适配器只能校验和格式转换，不能替用户授予授权。

### 8. 执行、审查和验收

执行代理只能在授权范围内工作，返回代码差异、测试、日志、截图、证据和未验证项。

协调器安排独立审查，区分已完成、已验证、未验证、风险和产品待验收内容。用户最终决定是否接受产品。

独立审查结果由协调器归档：

```sh
python3 scripts/communication_runtime.py review-write <project-root> \
  --task-id <task-id> \
  --json-file <review.json>
```

### 9. compact 前快照和恢复

compact 或中断前写入任务快照：

```sh
python3 scripts/communication_runtime.py task-snapshot <project-root> \
  --task-id <task-id> \
  --json-file <snapshot.json>
```

恢复时按以下顺序读取：

1. brief.md
2. 最新的 ledger.md
3. events.log 尾部
4. memory-slice.md
5. 下一步实际需要的已确认记忆

状态不清楚时先记录不确定性，不从压缩后的对话片段推断授权。

## 旧会话接手

已经打开的旧会话不会自动获得后来新增的规则。接手任务时，先让当前会话重新读取两个正式文件，再读取：

- .communication/work/<task-id>/brief.md
- .communication/work/<task-id>/ledger.md
- .communication/work/<task-id>/memory-slice.md
- .communication/work/<task-id>/events.log

如果已有授权，再读取对应的执行交接文件。账本缺少任务 ID、授权原文或范围时，暂停执行并报告缺少的证据。

## 脚本和执行工作流的边界

| 能力 | communication 脚本负责 | 需要当前会话和专业代理负责 |
| --- | --- | --- |
| 项目和任务目录 | 创建目录、索引、brief、ledger、事件和交接目录 | 选择项目根和任务标识 |
| 记忆 | 列出、读取、确认、替代、遗忘和生成任务摘要 | 决定本次需要哪些记录 |
| 诊断 | 保存任务交接结构 | 启动专业代理、提供对象和场景、回收报告 |
| 综合 | 保存报告和任务快照 | 与用户沟通并形成共同理解 |
| 授权 | 校验和保存明确授权 | 用户提供授权，协调器判断范围 |
| 执行交接 | 校验结构并生成任务包 | 执行工作流和专业代理完成实际工作 |
| 审查和证据 | 保存报告、证据路径和审查记录 | 执行质量命令、重新检查结果并判断证据是否充分 |
| 产品验收 | 保存验收字段 | 用户决定接受、拒绝或继续修改 |

脚本负责记录和边界校验。协调器负责用户沟通主线、状态写入和结果解释。专业代理结果先回到协调器，再交给用户。

## 接入完成检查

- 正式文件已读取
- 项目 AGENTS.md 已声明项目路径和质量命令
- project-init 已创建项目协调目录
- task-init 已创建当前任务账本
- 个人和项目记忆索引已读取
- 诊断交接保留用户原话并保持只读范围
- 用户确认的目标、范围和验收标准已进入 brief 和 ledger
- 执行交接包含明确授权
- 执行结果包含证据、未验证项和风险
- 技术审查与产品验收分开记录
