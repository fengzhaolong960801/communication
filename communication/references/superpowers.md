# Superpowers 执行工作流适配器

> 本文面向 AI 协调器和维护者，说明可选执行工作流适配。

这个适配器连接 communication 的执行交接和 Superpowers 工作流。它只负责推荐、校验和格式转换，不替用户授权，不修改业务代码，也不判断产品是否验收通过。

## 命令

```sh
python3 scripts/superpowers_adapter.py select <task-json>
python3 scripts/superpowers_adapter.py handoff <execution-handoff.json> --out <task-package.md>
python3 scripts/superpowers_adapter.py result <result-json> --out <report.md>
```

三个 JSON 参数都可以是 JSON 文件路径，也可以是命令行内联 JSON 对象。输出文件的父目录会自动创建。

## 工作流选择

`select` 只返回建议，不执行工作流，也不授予授权。它根据任务的类型、复杂度、风险、是否需要设计、是否需要调试和是否存在独立任务，推荐适合的执行顺序。

常见建议包括：

- 设计和问题建模
- 编写实施计划
- 分解独立任务
- 系统化调试
- 完成前验证

推荐结果不等于用户授权。协调器仍然负责判断当前阶段、确认范围并记录授权。

## 任务交接

`handoff` 要求输入至少包含：

- `raw_user_request`，保留用户原始表达
- `confirmed_goal`，只写用户已经确认的目标
- 非空的范围
- `authorization.status: explicit`
- 技术或产品验收标准
- 非空的审查计划

校验通过后，命令输出执行任务包。任务包会分别呈现原始表达、已确认目标、范围内外、约束、证据、未决假设、验收标准和审查计划，并提醒执行方不能从任务包推断额外授权。

范围需要扩大时，执行方应回到 communication 请求新的明确授权。

## 结果报告

`result` 会生成结构化报告，固定区分：

- 技术状态
- 测试和证据
- 未验证内容
- 风险
- 产品验收是否仍待用户决定

执行完成不自动等于产品验收完成。只有输入中明确记录用户接受产品，报告才会清除待验收标记。

## 回到 communication

执行工作流完成后，把结果报告、测试和其他证据交回 communication 协调器。协调器负责把结果写入任务记录，区分已完成、已验证和未验证内容，并安排独立审查。

技术审查通过不等于产品验收通过。用户保留产品目标、体验取舍和最终产品验收权。
