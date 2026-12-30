# 沟通协调专家

这是一个 WorkBuddy Expert 包，把 `communication` skill 作为底层能力，创建面向用户的“沟通协调专家”。

## 适用场景

- 用户只有模糊感受，还说不清问题原因
- 用户自己也不知道最终想要什么
- 需求需要通过专业观察和多轮讨论共同形成
- 需要在明确授权后才进入执行

## 包结构

```text
.codebuddy-plugin/plugin.json       # WorkBuddy Expert 配置
agents/communication-coordinator.md # 专家提示词
avatars/expert.png                  # 专家头像
skills/communication/               # 底层 communication skill
```

## 设计边界

这个专家先承担需求形成和判断，不会把每个模糊表达直接拆成执行任务。只有需求形成、范围确认和用户授权完成后，才交接执行工作流。

## 上传

将 `communication-expert/` 目录压缩为 zip，上传到 WorkBuddy 开放平台的专家创建页面。上传前请确认压缩包根目录直接包含 `.codebuddy-plugin/`、`avatars/`、`agents/`、`skills/` 和 `README.md`。
