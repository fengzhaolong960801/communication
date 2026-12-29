# Communication runtime protocol

> 本文面向 AI 协调器和维护者，说明任务记录和记忆命令。

`scripts/communication_runtime.py` stores communication v2 coordination state
with the Python standard library. It writes task coordination files under
`.communication` and never edits business source files.

## Memory scopes and lifecycle

Memory has separate personal and project scopes.

1. **Personal memory** lives in `~/.communication/memory/personal`. It stores
   confirmed personal preferences and practices.
2. **Project memory** lives in `<project>/.communication/memory`. It stores confirmed
   project facts, decisions, and practices.
3. **Task memory slices** live in
   `<project>/.communication/work/<task-id>/memory-slice.md`. A slice names the records
   selected for one task. It is a view and does not create a third memory
   source.
4. **Task history** lives in the task ledger, event log, handoffs, reports,
   reviews, evidence, and candidate records. A task observation does not become
   confirmed memory automatically.

The old `global` scope is accepted as an alias for personal memory and resolves
to `~/.communication/memory/personal`. New records should use `personal` so
their scope is explicit.

The runtime uses these harness-neutral paths directly. It does not read, write,
or move existing records from older host-specific locations. If such records exist,
they remain untouched and must be reviewed and migrated explicitly.

Every candidate and confirmed record contains these fields.

```text
id, scope, status, kind, statement, applies_when, avoid_when, source,
evidence_refs, confidence, last_verified, supersedes
```

`status` is one of `candidate`, `confirmed`, or `superseded`. Candidate
records remain in `candidates/`. Confirmed and superseded records live in
`records/`. The runtime never silently promotes a candidate.

## Directory protocol

`project-init <project-root>` creates missing project coordination paths and
leaves existing files untouched.

```text
<project-root>/.communication/
├── memory/
│   ├── index.md
│   ├── records/
│   ├── candidates/
│   └── events.log
└── work/
    └── <task-id>/
        ├── brief.md
        ├── ledger.md
        ├── events.log
        ├── handoffs/
        ├── reports/
        ├── reviews/
        ├── evidence/
        └── memory-slice.md
```

Personal memory uses the same `index.md`, `records/`, `candidates/`, and
`events.log` layout below `~/.communication/memory/personal`.

Task IDs and memory IDs accept letters, numbers, `.`, `_`, and `-`, and must
begin with a letter or number. Existing symlink destination components are
rejected. New record files use exclusive creation and fail instead of
overwriting an existing ID.

## Commands

```text
python3 scripts/communication_runtime.py project-init <project-root>
python3 scripts/communication_runtime.py task-init <project-root> \
  --task-id <task-id> --title <title>
python3 scripts/communication_runtime.py task-snapshot <project-root> \
  --task-id <task-id> --json-file <snapshot.json>
python3 scripts/communication_runtime.py handoff-write <project-root> \
  --task-id <task-id> --role <role> --json-file <handoff.json>
python3 scripts/communication_runtime.py dispatch-write <project-root> \
  --task-id <task-id> --json-file <dispatch-plan.json>
python3 scripts/communication_runtime.py report-write <project-root> \
  --task-id <task-id> --role <role> --json-file <report.json>
python3 scripts/communication_runtime.py review-write <project-root> \
  --task-id <task-id> --json-file <review.json>
```

`dispatch-write`、`report-write` 和 `review-write` 负责把派发计划、专业报告、独立审查和事件记录写入任务目录。协调器在相应阶段调用这些命令，保持任务记录完整。

### Candidate and confirmation

```text
python3 scripts/communication_runtime.py memory-candidate personal \
  --json-file <candidate.json>
python3 scripts/communication_runtime.py memory-candidate project \
  --project-root <project-root> --json-file <candidate.json>
python3 scripts/communication_runtime.py memory-confirm project \
  --project-root <project-root> --id <candidate-id> \
  --evidence <evidence> --confirmed-by <person-or-role>
```

`memory-candidate` writes `status: candidate`. `memory-confirm` requires a
non-empty evidence string and confirmer. It creates an exclusive confirmed
record, removes the candidate file, updates the index, and writes a minimal
promotion event. For a direct explicit confirmation, pass `--json-file` in
place of `--id`; the same evidence and confirmer requirements apply.

### Listing and reading

```text
python3 scripts/communication_runtime.py memory-list personal
python3 scripts/communication_runtime.py memory-list project \
  --project-root <project-root> --status confirmed
python3 scripts/communication_runtime.py memory-read project \
  --project-root <project-root> --id <memory-id>
```

`memory-list` returns short summaries and the stable index path. The summary
contains the ID, scope, status, kind, statement, applicability, and last
verification time. `memory-read` returns the same index path and then expands
exactly the requested ID. A record file must agree with its filename and
requested scope.

### Correction and supersession

```text
python3 scripts/communication_runtime.py memory-correct project \
  --project-root <project-root> --id <old-id> \
  --json-file <corrected.json> --evidence <evidence> \
  --confirmed-by <person-or-role>
```

`memory-supersede` is an alias. The command creates a new confirmed record with
`supersedes: [old-id]`, marks the old record `superseded`, preserves the old
record content, and writes an audit event. The old ID remains readable.

### Forgetting

```text
python3 scripts/communication_runtime.py memory-forget project \
  --project-root <project-root> --id <memory-id>
```

`memory-forget` removes the selected record or candidate and rebuilds the
index. Its audit event keeps only the action, scope, ID, and timestamp. It does
not copy the statement, evidence, payload, or other memory content into the
audit log.

### Task memory slices

```text
python3 scripts/communication_runtime.py memory-slice <project-root> \
  --task-id <task-id> --role <role>
python3 scripts/communication_runtime.py memory-slice <project-root> \
  --task-id <task-id> --role planner --include-candidates
```

Slices read personal and project scopes by default, select confirmed records,
apply `applies_when` and `avoid_when`, and write the selected IDs, scopes, and
statements to the task's `memory-slice.md`. Candidates can be included only
for the `coordinator` or `planner` roles. Use repeated `--scope` arguments to
limit the scopes.

### Usage observations

```text
python3 scripts/communication_runtime.py memory-use project \
  --project-root <project-root> --id <memory-id> --outcome <outcome>
```

`memory-use` appends an observation to `usage.log`. It does not change a
record's status or content.

## Task snapshots and recovery

`task-snapshot` rewrites the coordinator-owned `ledger.md` with the latest
goal, phase, authorization, completed work, evidence, unresolved items,
blockers, and next step. It appends a JSON line to `events.log` containing the
canonical snapshot and original input. Set `compact: true` or
`event: compact` to record a `context_compact` event.

Before compaction, write a snapshot with the current authorization and next
step. On recovery, read `brief.md`, the latest `ledger.md`, the tail of
`events.log`, `memory-slice.md`, and then only the declared memory records
needed for the next action. If state is ambiguous, record that uncertainty in
a new snapshot before continuing. Do not infer authorization from a candidate
or a compacted conversation fragment.

## Execution handoffs

`handoff-write` creates a timestamped `execution-handoff.v1` JSON file in
`handoffs/`. It keeps the raw request, confirmed goal, scope, authorization,
acceptance data, and expected evidence at the top level and retains the full
input under `payload`.

The communication coordinator is the single writer for ledgers, event
history, handoffs, and memory records. Execution agents return reports and
evidence for the coordinator to record.

## Agent reports and independent reviews

`dispatch-write` stores an `agent-dispatch-plan.v1` record under `handoffs/`.
It requires each slot to declare a role and a `read_only` or `authorized`
write scope.

`report-write` stores a `diagnostic-report.v1` or general `agent-report.v1`
record under `reports/` and appends an event to the task log.

`review-write` stores an `independent-review.v1` record under `reviews/` and
appends an event to the task log.

These commands preserve the single writer rule. A professional agent returns
its report, and the coordinator archives it before explaining the result to
the user.
