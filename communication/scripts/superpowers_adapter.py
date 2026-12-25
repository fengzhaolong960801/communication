#!/usr/bin/env python3
"""Small standard-library adapter between communication v2 and Superpowers.

The adapter is deliberately narrow.  ``select`` recommends a workflow, while
``handoff`` and ``result`` format coordination records.  None of the commands
grant authorization, change business artifacts, or decide product acceptance.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


class AdapterError(Exception):
    """An expected user-facing adapter error."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(value: str, label: str) -> dict[str, Any]:
    """Load an object from a JSON file path or an inline JSON argument."""

    if value == "-":
        text = sys.stdin.read()
        return parse_json_text(text, label)
    candidate = Path(value).expanduser()
    try:
        candidate_exists = candidate.exists()
    except OSError:
        candidate_exists = False
    if candidate_exists:
        if not candidate.is_file():
            raise AdapterError(f"{label} path is not a file: {candidate}")
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError as exc:
            raise AdapterError(f"cannot read {label} {candidate}: {exc}") from exc
    else:
        text = value
    return parse_json_text(text, label)


def parse_json_text(text: str, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AdapterError(
            f"invalid {label} JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    if not isinstance(parsed, dict):
        raise AdapterError(f"{label} JSON root must be an object")
    return parsed


def write_text(path_value: str, content: str) -> Path:
    path = Path(path_value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    path = path.resolve()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise AdapterError(f"cannot write {path}: {exc}") from exc
    return path


def first(data: dict[str, Any], names: Iterable[str], default: Any = "") -> Any:
    for name in names:
        if name in data and data[name] not in (None, ""):
            return data[name]
    return default


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def normalized_token(value: Any) -> str:
    return str(value or "").strip().lower().replace("_", "-").replace(" ", "-")


def normalized_task(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize selection inputs without turning unknown values into facts."""

    return {
        "kind": normalized_token(first(data, ("kind", "task_kind", "type"), "task")),
        "complexity": normalized_token(first(data, ("complexity", "size"), "medium")),
        "risk": normalized_token(first(data, ("risk", "risk_level"), "medium")),
        "needs_design": as_bool(first(data, ("needs_design", "design"), False)),
        "needs_debugging": as_bool(first(data, ("needs_debugging", "debugging", "debug"), False)),
        "independent_tasks": as_bool(
            first(data, ("independent_tasks", "parallel_tasks", "needs_subagents"), False)
        ),
    }


def choose_skills(task: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return a deterministic recommendation and the reasons for each step."""

    normalized = normalized_task(task)
    kind = normalized["kind"]
    complexity = normalized["complexity"]
    risk = normalized["risk"]
    needs_design = normalized["needs_design"]
    needs_debugging = normalized["needs_debugging"]
    independent_tasks = normalized["independent_tasks"]

    skills: list[str] = []
    reasons: list[str] = []

    debugging_kind = kind in {"debug", "bug", "fix", "incident", "regression", "repair"}
    if needs_debugging or debugging_kind:
        skills.append("systematic-debugging")
        reasons.append("debugging is requested or the task kind describes a defect/incident")

    if needs_design:
        skills.append("brainstorming")
        reasons.append("the task needs design or problem framing before implementation")

    planning_needed = (
        complexity in {"high", "large", "complex", "multi-step", "multi"}
        or risk in {"high", "critical", "safety-critical"}
        or independent_tasks
        or kind in {"feature", "refactor", "migration", "change", "implementation"}
    )
    if planning_needed:
        skills.append("writing-plans")
        reasons.append("the task has enough scope, risk, or coordination needs to benefit from a plan")

    if independent_tasks:
        skills.append("subagent-driven-development")
        reasons.append("independent tasks can be delegated and reviewed separately")

    if "verification-before-completion" not in skills:
        skills.append("verification-before-completion")
        reasons.append("completion should be supported by fresh evidence before it is reported")

    # Keep the sequence useful if an input combines debugging and design.  The
    # selected names are recommendations only and never imply authorization.
    ordered: list[str] = []
    for skill in skills:
        if skill not in ordered:
            ordered.append(skill)
    return ordered, reasons


def command_select(args: argparse.Namespace) -> dict[str, Any]:
    task = load_json(args.task_json, "task")
    skills, reasons = choose_skills(task)
    return {
        "command": "select",
        "recommended_skills": skills,
        "skill_sequence": skills,
        "recommendation_only": True,
        "authorization_granted": False,
        "inputs": normalized_task(task),
        "rationale": reasons,
    }


def nonempty(value: Any) -> bool:
    if value is None or value == "":
        return False
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def ensure_object(data: dict[str, Any], field: str) -> dict[str, Any]:
    value = data.get(field)
    if not isinstance(value, dict) or not value:
        raise AdapterError(f"handoff field '{field}' must be a non-empty object")
    return value


def canonical_scope(data: dict[str, Any]) -> tuple[Any, Any, Any]:
    scope_in = first(data, ("scope_in", "scope"), [])
    scope_out = data.get("scope_out", [])
    if not nonempty(scope_in):
        raise AdapterError("handoff requires a non-empty 'scope' or 'scope_in'")
    return scope_in, scope_out, data.get("scope", scope_in)


def canonical_acceptance(data: dict[str, Any]) -> Any:
    acceptance = data.get("acceptance")
    if nonempty(acceptance):
        return acceptance
    nested: dict[str, Any] = {}
    for key in ("technical_acceptance", "product_acceptance"):
        if nonempty(data.get(key)):
            nested[key] = data[key]
    if nested:
        return nested
    raise AdapterError(
        "handoff requires 'acceptance' (or technical_acceptance/product_acceptance)"
    )


def validate_handoff(data: dict[str, Any]) -> dict[str, Any]:
    schema = data.get("schema")
    if schema and schema != "execution-handoff.v1":
        raise AdapterError(f"unsupported handoff schema: {schema}")
    raw_request = first(data, ("raw_user_request", "raw_request", "request"), "")
    if not nonempty(raw_request):
        raise AdapterError("handoff requires a non-empty 'raw_user_request'")
    confirmed_goal = first(data, ("confirmed_goal", "goal"), "")
    if not nonempty(confirmed_goal):
        raise AdapterError("handoff requires a non-empty 'confirmed_goal'")
    scope_in, scope_out, scope = canonical_scope(data)
    authorization = ensure_object(data, "authorization")
    if authorization.get("status") != "explicit":
        raise AdapterError("handoff authorization.status must be 'explicit'")
    acceptance = canonical_acceptance(data)
    review_plan = ensure_object(data, "review_plan")
    return {
        "schema": schema or "execution-handoff.v1",
        "raw_user_request": raw_request,
        "confirmed_goal": confirmed_goal,
        "scope": scope,
        "scope_in": scope_in,
        "scope_out": scope_out,
        "constraints": data.get("constraints", []),
        "evidence_refs": first(data, ("evidence_refs", "evidence", "evidence_expected"), []),
        "unresolved_assumptions": first(data, ("unresolved_assumptions", "unresolved"), []),
        "open_questions": first(data, ("open_questions", "pending_questions"), []),
        "authorization": authorization,
        "acceptance": acceptance,
        "review_plan": review_plan,
        "product_acceptance": data.get("product_acceptance", {}),
        "side_effect_policy": data.get("side_effect_policy", "scoped"),
        "status": data.get("status", "pending"),
        "source": data,
    }


def markdown_value(value: Any, *, empty: str = "（未提供）") -> str:
    if value is None or value == "" or value == [] or value == {}:
        return empty
    if isinstance(value, list):
        return "\n".join(f"- {markdown_value(item, empty='').strip()}" for item in value)
    if isinstance(value, dict):
        return "```json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n```"
    return str(value)


def render_handoff(record: dict[str, Any], original: dict[str, Any]) -> str:
    task_fields = {
        key: original[key]
        for key in (
            "kind",
            "task_kind",
            "complexity",
            "risk",
            "needs_design",
            "needs_debugging",
            "independent_tasks",
        )
        if key in original
    }
    skills, reasons = choose_skills(task_fields)
    return (
        "# Superpowers execution task package\n\n"
        "This package was generated from a communication `execution-handoff.v1` record. "
        "It preserves the confirmed boundary and does not grant new authorization.\n\n"
        "## Authorization boundary\n\n"
        f"- authorization.status: `{record['authorization'].get('status')}`\n"
        f"- requested scope: {markdown_value(record['authorization'].get('scope', record['scope_in']))}\n"
        f"- side effect policy: `{record['side_effect_policy']}`\n"
        "- The adapter validates an existing explicit authorization. The execution workflow must not infer permission for work outside this scope.\n\n"
        "## Original user expression\n\n"
        f"{markdown_value(record['raw_user_request'])}\n\n"
        "## Confirmed goal\n\n"
        f"{markdown_value(record['confirmed_goal'])}\n\n"
        "## Scope\n\n"
        "### In scope\n\n"
        f"{markdown_value(record['scope_in'])}\n\n"
        "### Out of scope\n\n"
        f"{markdown_value(record['scope_out'])}\n\n"
        "## Constraints\n\n"
        f"{markdown_value(record['constraints'])}\n\n"
        "## Evidence references\n\n"
        f"{markdown_value(record['evidence_refs'])}\n\n"
        "## Unresolved assumptions and open questions\n\n"
        f"{markdown_value(record['unresolved_assumptions'])}\n\n"
        f"{markdown_value(record['open_questions'])}\n\n"
        "## Acceptance\n\n"
        f"{markdown_value(record['acceptance'])}\n\n"
        "Product acceptance remains owned by the user. Technical evidence and review findings support that decision but do not replace it.\n\n"
        "## Review plan\n\n"
        f"{markdown_value(record['review_plan'])}\n\n"
        "Use a fresh reviewer context when the review plan requests it.\n\n"
        "## Recommended Superpowers sequence\n\n"
        f"`{' → '.join(skills)}`\n\n"
        f"{markdown_value(reasons)}\n\n"
        "## Handoff notes\n\n"
        "- Execution status must be reported separately from product acceptance.\n"
        "- If the requested work expands beyond the listed scope, pause and return to communication for a new explicit authorization.\n"
    )


def command_handoff(args: argparse.Namespace) -> dict[str, Any]:
    source = load_json(args.execution_handoff, "execution handoff")
    record = validate_handoff(source)
    content = render_handoff(record, source)
    output = write_text(args.out, content)
    return {
        "command": "handoff",
        "output": str(output),
        "schema": "superpowers-task-package.v1",
        "authorization_validated": True,
        "product_acceptance_owner": "user",
    }


def derive_technical_status(data: dict[str, Any]) -> Any:
    explicit = first(data, ("technical_status", "technical_state"), None)
    if explicit is not None:
        return explicit
    status = normalized_token(first(data, ("status", "state", "outcome"), "unknown"))
    if status in {"done", "complete", "completed", "success", "passed"} or as_bool(data.get("done")):
        return "reported_complete"
    return status


def product_acceptance_is_pending(data: dict[str, Any]) -> bool:
    if "product_acceptance_pending" in data:
        explicit_pending = as_bool(data["product_acceptance_pending"])
        if explicit_pending:
            return True
    product = data.get("product_acceptance")
    if isinstance(product, dict):
        state = normalized_token(product.get("status", product.get("state", "")))
        owner = normalized_token(product.get("owner", "user"))
        if state in {"accepted", "approved", "complete", "completed"} and owner == "user":
            return False
    return True


def canonical_result(data: dict[str, Any]) -> dict[str, Any]:
    if "tests_evidence" in data:
        tests = data["tests_evidence"]
    else:
        tests_and_evidence: dict[str, Any] = {}
        if "tests" in data:
            tests_and_evidence["tests"] = data["tests"]
        if "evidence" in data:
            tests_and_evidence["evidence"] = data["evidence"]
        tests = tests_and_evidence or []
    unverified = data.get("unverified", data.get("not_verified", []))
    risks = data.get("risks", data.get("risk", []))
    return {
        "schema": "superpowers-result-report.v1",
        "technical_status": derive_technical_status(data),
        "tests_evidence": tests,
        "unverified": unverified,
        "risks": risks,
        "product_acceptance_pending": product_acceptance_is_pending(data),
        "product_acceptance": data.get("product_acceptance", {}),
        "source_status": data.get("status", data.get("state", "")),
        "source": data,
    }


def render_result(record: dict[str, Any]) -> str:
    return (
        "# Superpowers execution result report\n\n"
        "This report archives execution evidence for communication. Technical status and product acceptance are tracked separately.\n\n"
        "## technical_status\n\n"
        f"{markdown_value(record['technical_status'])}\n\n"
        "## tests/evidence\n\n"
        f"{markdown_value(record['tests_evidence'])}\n\n"
        "## unverified\n\n"
        f"{markdown_value(record['unverified'])}\n\n"
        "## risks\n\n"
        f"{markdown_value(record['risks'])}\n\n"
        "## product_acceptance_pending\n\n"
        f"`{str(record['product_acceptance_pending']).lower()}`\n\n"
        "Product acceptance is owned by the user. A `done` or technically complete result does not change this field unless an explicit user acceptance record is present.\n\n"
        "## product_acceptance\n\n"
        f"{markdown_value(record['product_acceptance'])}\n\n"
        "## Structured record\n\n"
        "```json\n"
        + json.dumps(
            {key: value for key, value in record.items() if key != "source"},
            ensure_ascii=False,
            indent=2,
        )
        + "\n```\n\n"
        "## Raw result\n\n"
        "```json\n"
        + json.dumps(record["source"], ensure_ascii=False, indent=2)
        + "\n```\n"
    )


def command_result(args: argparse.Namespace) -> dict[str, Any]:
    source = load_json(args.result_json, "result")
    record = canonical_result(source)
    output = write_text(args.out, render_result(record))
    return {
        "command": "result",
        "output": str(output),
        "schema": record["schema"],
        "technical_status": record["technical_status"],
        "product_acceptance_pending": record["product_acceptance_pending"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Communication v2 to Superpowers adapter")
    commands = parser.add_subparsers(dest="command", required=True)

    select = commands.add_parser("select", help="recommend a Superpowers skill sequence")
    select.add_argument("task_json", help="task JSON file or inline JSON object")
    select.set_defaults(handler=command_select)

    handoff = commands.add_parser("handoff", help="validate and render an execution handoff")
    handoff.add_argument("execution_handoff", help="execution-handoff.v1 JSON file or inline JSON object")
    handoff.add_argument("--out", required=True, help="Markdown task package output path")
    handoff.set_defaults(handler=command_handoff)

    result = commands.add_parser("result", help="archive an execution result")
    result.add_argument("result_json", help="result JSON file or inline JSON object")
    result.add_argument("--out", required=True, help="structured Markdown report output path")
    result.set_defaults(handler=command_result)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = args.handler(args)
    except AdapterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
