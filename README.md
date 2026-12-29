# Communication

[English](README.en.md)

仓库：<https://github.com/fengzhaolong960801/communication>

Communication 是一个帮助用户和 AI 共同形成需求的沟通协调 skill。

用户可以从直觉、感受、困惑或还没有说清楚的想法开始。协调器负责理解表达、组织专业观察、解释判断、继续探索，并在用户明确授权后交接执行。

用户负责目标、感受、优先级、取舍、授权和最终产品验收。中间的专业过程由协调器承担。

## 架构图

```mermaid
flowchart TD
    A[用户表达感受或想法] --> B[沟通协调器判断当前需要什么帮助]
    B --> C[一个或多个专业代理独立观察 分析和诊断]
    C --> D[协调器理解并解释给用户]
    D --> E[用户补充 纠正或继续追问]
    E --> B
    D --> F[逐渐形成用户确认的需求]
    F --> G[用户明确授权实施]
    G --> H[进入执行工作流]
    H --> I[技术审查]
    I --> J[用户产品验收]
```

[架构图源文件](communication/architecture.html) · [查看 AI/维护者指南](AI_GUIDE.md)

## 它解决什么问题

- 用户知道有问题，但暂时说不清原因
- 用户自己也还不知道最终想要什么
- 专业判断需要参与需求形成，而不是只参与最后执行
- 多个专业代理需要保持独立观察
- 专业判断和用户主观感受需要同时保留
- 讨论、授权、执行、技术审查和产品验收需要分开
- 长任务需要可恢复的任务记录和记忆边界

协调器不会要求用户先把模糊感受翻译成专业术语。比如“这个页面感觉怪怪的”“看起来不高级”，都可以直接作为诊断起点。

## 安装

从仓库获取 `communication/` 目录，并安装到你的 skill 目录：

```sh
git clone https://github.com/fengzhaolong960801/communication.git
cd communication
cp -R communication <skills-root>/communication
```

安装后，协调器需要能够读取：

```text
<shared-skills-root>/communication/SKILL.md
<shared-rules-root>/agent-roles.md
```

`communication/agents/openai.yaml` 是可选的技能展示和默认提示元数据。

## 项目接入

项目接入、任务恢复、记忆和执行交接由协调器自动处理。人类使用者通常只需要提供当前任务原话，并在目标、取舍、授权和最终验收处做决定。

项目状态保存在：

```text
<project>/.communication/
├── memory/
└── work/<task-id>/
```

## 记忆边界

- 个人记忆保存已确认的稳定偏好和工作习惯
- 项目记忆保存已确认的项目事实、决策和实践
- 任务目录保存当前任务的过程记录和证据
- 新发现先作为候选，不会自动升级为长期记忆
- 新事实推翻旧记录时创建新记录，并保留替代关系
- 用户要求遗忘时删除选中记录，只保留最小审计事件

## 授权边界

讨论、诊断和需求形成阶段不修改业务产物。

执行交接必须包含已确认目标、范围、约束、明确授权、验收标准和独立审查计划。技术完成不等于产品验收完成。

## 示例和贡献

- [需求形成示例](examples/requirement-formation.md)
- [执行交接示例](examples/explicit-execution-handoff.json)
- [贡献指南](CONTRIBUTING.md)
- [变更记录](CHANGELOG.md)

仓库包含 GitHub Actions CI，会检查脚本编译、运行 smoke test 和文档链接。

## 文档入口

- [AI/维护者指南](AI_GUIDE.md)
- [核心协调规则](communication/SKILL.md)
- [架构图源文件](communication/architecture.html)
- [最小协议](communication/references/protocol.md)
- [运行记录协议](communication/references/runtime.md)
- [项目接入协议](communication/references/project-integration.md)
- [执行工作流适配器](communication/references/superpowers.md)

## 当前状态

本项目已包含沟通规则、角色边界、诊断交接、任务记录、记忆接口、执行交接、报告归档和独立审查记录。当前使用环境负责启动专业代理，协调器负责组织过程并归档结果。

## 许可证

本项目使用 [MIT License](LICENSE)。
