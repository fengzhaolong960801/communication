# Communication

[中文](README.md)

Repository: <https://github.com/fengzhaolong960801/communication>

Communication is a coordination skill for forming requirements through conversation.

A user can start with an intuition, a feeling, a concern, or an incomplete idea. The coordinator helps understand the expression, organizes professional observation, explains the reasoning, continues exploration, and hands work to an execution workflow only after explicit authorization.

The user owns the goal, priorities, tradeoffs, authorization, and final product acceptance. The coordinator owns the professional work in between.

## Architecture

```mermaid
flowchart TD
    A[User expresses a feeling or idea] --> B[Coordinator decides what help is needed]
    B --> C[One or more professional agents observe analyze and diagnose independently]
    C --> D[Coordinator explains the findings to the user]
    D --> E[User adds feedback corrections or questions]
    E --> B
    D --> F[An agreed requirement takes shape]
    F --> G[User explicitly authorizes implementation]
    G --> H[Execution workflow starts]
    H --> I[Technical review]
    I --> J[User product acceptance]
```

[Architecture source file](communication/architecture.html) · [Read the AI and maintainer guide](AI_GUIDE.md)

## What it is for

- The user knows something is wrong but cannot explain why yet
- The user does not know the final target yet
- Professional judgment needs to participate in requirement formation
- Multiple agents need to observe independently
- Professional judgment and the user's subjective experience both matter
- Discussion, authorization, execution, review, and product acceptance need clear boundaries
- Long tasks need recoverable records and memory boundaries

The coordinator does not require the user to translate a vague feeling into professional terminology first. “This page feels strange” can be a valid starting point for diagnosis.

## Install

Get the repository and copy the `communication/` directory into a skill directory:

```sh
git clone https://github.com/fengzhaolong960801/communication.git
cd communication
cp -R communication <skills-root>/communication
```

The coordinator must be able to read:

```text
<shared-skills-root>/communication/SKILL.md
<shared-rules-root>/agent-roles.md
```

`communication/agents/openai.yaml` is optional display and default prompt metadata.

## Project integration

The coordinator handles project integration, task recovery, memory, and execution handoff. Human users normally provide the task in their own words and make decisions about goals, tradeoffs, authorization, and final acceptance.

Project state lives under:

```text
<project>/.communication/
├── memory/
└── work/<task-id>/
```

## Memory boundaries

- Personal memory stores confirmed stable preferences and practices
- Project memory stores confirmed project facts, decisions, and practices
- Task directories store process records and evidence
- New findings start as candidates and are not promoted automatically
- A corrected fact creates a new record and preserves the replacement relation
- Forgetting removes the selected record and keeps only a minimal audit event

## Authorization boundary

Discussion, diagnosis, and requirement formation do not modify business artifacts.

An execution handoff must include the confirmed goal, scope, constraints, explicit authorization, acceptance criteria, and an independent review plan. Technical completion is separate from product acceptance.

## Examples and contribution

- [Requirement formation example](examples/requirement-formation.md)
- [Execution handoff example](examples/explicit-execution-handoff.json)
- [Contributing guide](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

The repository includes GitHub Actions CI for script compilation, the smoke test, and documentation links.

## Documentation

- [AI and maintainer guide](AI_GUIDE.md)
- [Core coordination rules](communication/SKILL.md)
- [Architecture source](communication/architecture.html)
- [Minimal protocol](communication/references/protocol.md)
- [Runtime record protocol](communication/references/runtime.md)
- [Project integration protocol](communication/references/project-integration.md)
- [Execution workflow adapter](communication/references/superpowers.md)

## License

This project is released under the [MIT License](LICENSE).
