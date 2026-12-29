# Contributing

感谢你帮助改进 Communication。

## 适合提交什么

- 模糊需求和需求形成场景中的实际问题
- 协调器判断、收敛或授权边界的问题
- 记忆、任务恢复和证据记录的问题
- 文档错误、示例改进和可复现的运行问题

## 提交问题前

请尽量提供：

- 使用场景
- 用户原始表达
- 预期行为
- 实际行为
- 相关任务记录或最小复现
- 未验证的部分和可能风险

不要在 issue 中粘贴个人敏感记忆、访问凭据或业务机密。

## 修改原则

- 先更新规范来源，再同步示例和说明
- 保持用户面对的语言简单清楚
- 不把一次故障临时措施写成普遍规则
- 保持事实、专业判断、用户确认和授权边界分开
- 不让实现细节转嫁给用户

## 本地检查

```sh
python3 -m py_compile \
  communication/scripts/communication_runtime.py \
  communication/scripts/superpowers_adapter.py
python3 tests/smoke_test.py
git diff --check
```

## Pull request

Pull request 请说明：

- 修改的用户场景
- 规范或实现的变化
- 验证方式
- 尚未验证的内容
- 是否需要更新 README、AI_GUIDE 或 CHANGELOG
