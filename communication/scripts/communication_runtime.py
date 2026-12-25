#!/usr/bin/env python3
"""Small standard-library runtime for the communication v2 protocol.

The runtime owns only coordination records under ``.communication``. It never edits
business artifacts.  All writes are explicit and are intended to be performed
by the communication coordinator as the single writer for a task ledger.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SINGLE_WRITER_NOTE = (
    "Single writer: the communication coordinator owns updates to this "
    "coordination record. Execution agents report results and do not rewrite "
    "the ledger, events, or memory records directly."
)


class RuntimeErrorMessage(Exception):
    """An expected user-facing runtime error."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def absolute_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.absolute()


def safe_id(value: str, label: str) -> str:
    if not isinstance(value, str) or not SAFE_ID_RE.fullmatch(value):
        raise RuntimeErrorMessage(
            f"{label} must contain only letters, numbers, '.', '_' or '-' "
            "and must start with a letter or number"
        )
    return value


def ensure_no_symlink_components(root: Path, path: Path) -> None:
    """Reject an existing symlink in a destination path below root."""

    root = root.absolute()
    path = path.absolute()
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise RuntimeErrorMessage(f"destination escapes root: {path}") from exc

    if root.is_symlink():
        raise RuntimeErrorMessage(f"refusing symlink destination component: {root}")
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise RuntimeErrorMessage(f"refusing symlink destination component: {current}")


def project_path(project_root: Path, *parts: str) -> Path:
    root = absolute_path(project_root)
    candidate = root.joinpath(*parts)
    ensure_no_symlink_components(root, candidate)
    return candidate


def ensure_project_layout(project_root: Path) -> dict[str, Path]:
    root = absolute_path(project_root)
    root.mkdir(parents=True, exist_ok=True)
    coordination = project_path(root, ".communication")
    memory = project_path(root, ".communication", "memory")
    work = project_path(root, ".communication", "work")
    records = project_path(root, ".communication", "memory", "records")
    candidates = project_path(root, ".communication", "memory", "candidates")
    for directory in (coordination, memory, work, records, candidates):
        directory.mkdir(parents=True, exist_ok=True)
    return {
        "root": root,
        "coordination": coordination,
        "memory": memory,
        "work": work,
        "records": records,
        "candidates": candidates,
    }


def create_file_if_missing(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError:
        return False
    return True


def read_json_object(path_value: str | Path) -> dict[str, Any]:
    path = absolute_path(path_value)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot read JSON file {path}: {exc}") from exc
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeErrorMessage(
            f"invalid JSON in {path} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    if not isinstance(value, dict):
        raise RuntimeErrorMessage(f"JSON root in {path} must be an object")
    return value


def write_json(path: Path, value: dict[str, Any], *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "x" if exclusive else "w"
    try:
        with path.open(mode, encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except FileExistsError as exc:
        raise RuntimeErrorMessage(f"refusing to overwrite existing file: {path}") from exc
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot write {path}: {exc}") from exc


def append_json_line(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")))
            handle.write("\n")
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot append {path}: {exc}") from exc


def json_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2)


def first_value(data: dict[str, Any], names: Iterable[str], default: Any = "") -> Any:
    for name in names:
        if name in data:
            return data[name]
    return default


def render_section(title: str, value: Any) -> str:
    rendered = json_text(value)
    return f"## {title}\n\n{rendered}\n"


def command_project_init(args: argparse.Namespace) -> dict[str, Any]:
    root = absolute_path(args.project_root)
    root.mkdir(parents=True, exist_ok=True)
    paths = {
        "root": root,
        "coordination": project_path(root, ".communication"),
        "memory": project_path(root, ".communication", "memory"),
        "work": project_path(root, ".communication", "work"),
        "records": project_path(root, ".communication", "memory", "records"),
        "candidates": project_path(root, ".communication", "memory", "candidates"),
    }
    index = paths["memory"] / "index.md"
    index_content = (
        "# Communication memory index\n\n"
        f"{SINGLE_WRITER_NOTE}\n\n"
        "Memory is read by declared scope. Candidate records live in "
        "`candidates/` and are never promoted silently. Usage observations "
        "are appended to `usage.log`.\n"
    )
    created = []
    existing = []
    for directory in (
        paths["coordination"],
        paths["memory"],
        paths["records"],
        paths["candidates"],
        paths["work"],
    ):
        if directory.exists():
            if directory.is_symlink() or not directory.is_dir():
                raise RuntimeErrorMessage(f"expected directory, found unsafe path: {directory}")
            existing.append(str(directory))
        else:
            directory.mkdir()
            created.append(str(directory))
    if create_file_if_missing(index, index_content):
        created.append(str(index))
    else:
        existing.append(str(index))
    return {
        "command": "project-init",
        "project_root": str(paths["root"]),
        "created": created,
        "existing": existing,
    }


def task_directory(project_root: str | Path, task_id: str) -> tuple[Path, dict[str, Path]]:
    task_id = safe_id(task_id, "task id")
    paths = ensure_project_layout(absolute_path(project_root))
    candidate = paths["work"] / task_id
    ensure_no_symlink_components(paths["work"], candidate)
    resolved = candidate.resolve()
    try:
        resolved.relative_to(paths["work"].resolve())
    except ValueError as exc:
        raise RuntimeErrorMessage("task id resolves outside .communication/work") from exc
    return resolved, paths


def command_task_init(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    title = args.title.strip()
    if not title:
        raise RuntimeErrorMessage("title must not be empty")
    task_dir, _ = task_directory(args.project_root, task_id)
    task_dir.mkdir(parents=True, exist_ok=True)
    now = utc_now()
    files: dict[str, str] = {
        "brief.md": (
            f"# {title}\n\n"
            f"- task_id: `{task_id}`\n"
            f"- created_at: `{now}`\n\n"
            f"{SINGLE_WRITER_NOTE}\n\n"
            "## Confirmed goal\n\n\n"
            "## Scope\n\n\n"
            "## Acceptance\n\n\n"
        ),
        "ledger.md": (
            "# Task ledger\n\n"
            f"{SINGLE_WRITER_NOTE}\n\n"
            f"- task_id: `{task_id}`\n"
            f"- updated_at: `{now}`\n\n"
            "## 目标 / Goal\n\n\n"
            "## 阶段 / Phase\n\n\n"
            "## 授权 / Authorization\n\n\n"
            "## 已完成 / Completed\n\n\n"
            "## 证据 / Evidence\n\n\n"
            "## 未决 / Unresolved\n\n\n"
            "## 阻塞 / Blockers\n\n\n"
            "## 下一步 / Next step\n\n\n"
        ),
        "memory-slice.md": (
            "# Memory slice\n\n"
            f"{SINGLE_WRITER_NOTE}\n\n"
            "Declare memory reads here. Keep confirmed records separate from "
            "candidate inferences.\n"
        ),
    }
    created: list[str] = []
    existing: list[str] = []
    for filename, content in files.items():
        path = task_dir / filename
        if create_file_if_missing(path, content):
            created.append(str(path))
        else:
            existing.append(str(path))

    for dirname in ("handoffs", "reports", "reviews", "evidence"):
        path = task_dir / dirname
        if path.exists():
            if path.is_symlink() or not path.is_dir():
                raise RuntimeErrorMessage(f"expected task directory, found unsafe path: {path}")
            existing.append(str(path))
        else:
            path.mkdir()
            created.append(str(path))

    events_path = task_dir / "events.log"
    if create_file_if_missing(
        events_path,
        json.dumps(
            {
                "event": "task_initialized",
                "task_id": task_id,
                "at": now,
                "single_writer": SINGLE_WRITER_NOTE,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
    ):
        created.append(str(events_path))
    else:
        existing.append(str(events_path))

    return {
        "command": "task-init",
        "task_id": task_id,
        "task_dir": str(task_dir),
        "created": created,
        "existing": existing,
    }


def canonical_snapshot(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "goal": first_value(data, ("goal", "target", "confirmed_goal"), ""),
        "phase": first_value(data, ("phase", "stage"), ""),
        "authorization": first_value(data, ("authorization",), {}),
        "completed": first_value(data, ("completed", "done", "completed_items"), []),
        "evidence": first_value(data, ("evidence", "evidence_refs"), []),
        "unresolved": first_value(data, ("unresolved", "open_questions", "pending"), []),
        "blockers": first_value(data, ("blockers", "blocked"), []),
        "next_step": first_value(data, ("next_step", "next"), ""),
    }


def render_ledger(task_id: str, snapshot: dict[str, Any], now: str) -> str:
    return (
        "# Task ledger\n\n"
        f"{SINGLE_WRITER_NOTE}\n\n"
        f"- task_id: `{task_id}`\n"
        f"- updated_at: `{now}`\n\n"
        + render_section("目标 / Goal", snapshot["goal"])
        + "\n"
        + render_section("阶段 / Phase", snapshot["phase"])
        + "\n"
        + render_section("授权 / Authorization", snapshot["authorization"])
        + "\n"
        + render_section("已完成 / Completed", snapshot["completed"])
        + "\n"
        + render_section("证据 / Evidence", snapshot["evidence"])
        + "\n"
        + render_section("未决 / Unresolved", snapshot["unresolved"])
        + "\n"
        + render_section("阻塞 / Blockers", snapshot["blockers"])
        + "\n"
        + render_section("下一步 / Next step", snapshot["next_step"])
    )


def command_task_snapshot(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    data = read_json_object(args.json_file)
    snapshot = canonical_snapshot(data)
    now = utc_now()
    ledger_path = task_dir / "ledger.md"
    event_path = task_dir / "events.log"
    ensure_no_symlink_components(task_dir, ledger_path)
    ensure_no_symlink_components(task_dir, event_path)
    try:
        ledger_path.write_text(render_ledger(task_id, snapshot, now), encoding="utf-8")
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot update {ledger_path}: {exc}") from exc
    compact_requested = data.get("compact") is True or data.get("event") in (
        "compact",
        "context_compact",
    )
    event = {
        "event": "context_compact" if compact_requested else "task_snapshot",
        "task_id": task_id,
        "at": now,
        "snapshot": snapshot,
        "input": data,
        "single_writer": SINGLE_WRITER_NOTE,
    }
    append_json_line(event_path, event)
    return {
        "command": "task-snapshot",
        "task_id": task_id,
        "ledger": str(ledger_path),
        "events": str(task_dir / "events.log"),
        "at": now,
    }


def _scope_values(data: dict[str, Any]) -> tuple[Any, Any, Any]:
    scope = data.get("scope", [])
    scope_in = data.get("scope_in", scope)
    scope_out = data.get("scope_out", [])
    return scope, scope_in, scope_out


def command_handoff_write(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    role = safe_id(args.role, "role")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    data = read_json_object(args.json_file)
    scope, scope_in, scope_out = _scope_values(data)
    acceptance = data.get("acceptance")
    if acceptance is None:
        acceptance = {}
        if "technical_acceptance" in data:
            acceptance["technical_acceptance"] = data["technical_acceptance"]
        if "product_acceptance" in data:
            acceptance["product_acceptance"] = data["product_acceptance"]
    evidence_expected = data.get("evidence_expected", [])
    if not evidence_expected and isinstance(acceptance, dict):
        nested: list[Any] = []
        for value in acceptance.values():
            if isinstance(value, dict) and value.get("evidence_expected"):
                nested.extend(value["evidence_expected"])
        evidence_expected = nested
    now = utc_now()
    handoff = {
        "schema": "execution-handoff.v1",
        "task_id": task_id,
        "from_role": "communication_coordinator",
        "to_role": role,
        "created_at": now,
        "raw_user_request": first_value(data, ("raw_user_request", "raw_request", "request"), ""),
        "confirmed_goal": first_value(data, ("confirmed_goal", "goal"), ""),
        "scope": scope,
        "scope_in": scope_in,
        "scope_out": scope_out,
        "authorization": data.get("authorization", {}),
        "acceptance": acceptance,
        "evidence_expected": evidence_expected,
        "status": data.get("status", "pending"),
        "payload": data,
        "single_writer": SINGLE_WRITER_NOTE,
    }
    handoff_dir = task_dir / "handoffs"
    ensure_no_symlink_components(task_dir, handoff_dir)
    handoff_dir.mkdir(parents=True, exist_ok=True)
    base = f"{now.replace(':', '').replace('-', '')}-{role}"
    path = handoff_dir / f"{base}.json"
    sequence = 2
    while path.exists():
        path = handoff_dir / f"{base}-{sequence}.json"
        sequence += 1
    write_json(path, handoff, exclusive=True)
    return {
        "command": "handoff-write",
        "task_id": task_id,
        "role": role,
        "handoff": str(path),
    }


def timestamped_record_path(directory: Path, prefix: str, suffix: str = "json") -> Path:
    now = utc_now()
    base = f"{now.replace(':', '').replace('-', '')}-{prefix}"
    path = directory / f"{base}.{suffix}"
    sequence = 2
    while path.exists():
        path = directory / f"{base}-{sequence}.{suffix}"
        sequence += 1
    return path


def command_dispatch_write(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    data = read_json_object(args.json_file)
    slots = data.get("slots", [])
    if not isinstance(slots, list) or not slots:
        raise RuntimeErrorMessage("dispatch plan requires a non-empty 'slots' list")
    for slot in slots:
        if not isinstance(slot, dict) or not slot.get("role"):
            raise RuntimeErrorMessage("each dispatch slot requires a role")
        if slot.get("write_scope") not in ("read_only", "authorized"):
            raise RuntimeErrorMessage("each dispatch slot write_scope must be 'read_only' or 'authorized'")
    now = utc_now()
    record = {
        "schema": data.get("schema", "agent-dispatch-plan.v1"),
        "task_id": task_id,
        "created_at": now,
        "status": data.get("status", "planned"),
        "payload": data,
        "single_writer": SINGLE_WRITER_NOTE,
    }
    directory = task_dir / "handoffs"
    ensure_no_symlink_components(task_dir, directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = timestamped_record_path(directory, "dispatch-plan")
    write_json(path, record, exclusive=True)
    append_json_line(task_dir / "events.log", {
        "event": "dispatch_plan_written",
        "task_id": task_id,
        "at": now,
        "record": str(path),
        "status": record["status"],
        "single_writer": SINGLE_WRITER_NOTE,
    })
    return {"command": "dispatch-write", "task_id": task_id, "dispatch_plan": str(path)}


def command_report_write(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    role = safe_id(args.role, "role")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    data = read_json_object(args.json_file)
    now = utc_now()
    record = {
        "schema": data.get("schema", "agent-report.v1"),
        "task_id": task_id,
        "agent_role": role,
        "created_at": now,
        "status": data.get("status", "complete"),
        "payload": data,
    }
    directory = task_dir / "reports"
    ensure_no_symlink_components(task_dir, directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = timestamped_record_path(directory, role)
    write_json(path, record, exclusive=True)
    append_json_line(task_dir / "events.log", {
        "event": "agent_report_written",
        "task_id": task_id,
        "at": now,
        "role": role,
        "record": str(path),
        "status": record["status"],
        "single_writer": SINGLE_WRITER_NOTE,
    })
    return {"command": "report-write", "task_id": task_id, "role": role, "report": str(path)}


def command_review_write(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    data = read_json_object(args.json_file)
    now = utc_now()
    record = {
        "schema": data.get("schema", "independent-review.v1"),
        "task_id": task_id,
        "created_at": now,
        "status": data.get("status", "complete"),
        "payload": data,
        "single_writer": SINGLE_WRITER_NOTE,
    }
    directory = task_dir / "reviews"
    ensure_no_symlink_components(task_dir, directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = timestamped_record_path(directory, "review")
    write_json(path, record, exclusive=True)
    append_json_line(task_dir / "events.log", {
        "event": "independent_review_written",
        "task_id": task_id,
        "at": now,
        "record": str(path),
        "status": record["status"],
        "single_writer": SINGLE_WRITER_NOTE,
    })
    return {"command": "review-write", "task_id": task_id, "review": str(path)}


def memory_root(scope: str, project_root: str | Path | None) -> Path:
    if scope == "personal":
        root = absolute_path(Path.home() / ".communication" / "memory" / "personal")
    elif scope == "global":
        # Compatibility alias for personal scope. It uses the current runtime
        # root and does not migrate data from previous host-specific locations.
        root = absolute_path(Path.home() / ".communication" / "memory" / "personal")
    elif scope == "project":
        root = project_path(absolute_path(project_root or Path.cwd()), ".communication", "memory")
    else:
        raise RuntimeErrorMessage("scope must be 'personal' or 'project'")
    ensure_no_symlink_components(root, root)
    root.mkdir(parents=True, exist_ok=True)
    records_dir = root / "records"
    candidates_dir = root / "candidates"
    ensure_no_symlink_components(root, records_dir)
    ensure_no_symlink_components(root, candidates_dir)
    records_dir.mkdir(parents=True, exist_ok=True)
    candidates_dir.mkdir(parents=True, exist_ok=True)
    index = root / "index.md"
    ensure_no_symlink_components(root, index)
    create_file_if_missing(
        index,
        "# Communication memory index\n\n"
        f"{SINGLE_WRITER_NOTE}\n\n"
        "Candidate records are append-only proposals. Usage logs record reads "
        "and outcomes without changing memory.\n",
    )
    return root


def candidate_id(data: dict[str, Any], now: str) -> str:
    supplied = data.get("id")
    if supplied is not None:
        return safe_id(str(supplied), "memory candidate id")
    digest = hashlib.sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:10]
    stamp = now.replace("-", "").replace(":", "").replace(".", "")
    return f"candidate-{stamp}-{digest}"


MEMORY_STATUSES = ("candidate", "confirmed", "superseded")


def normalize_memory_scope(scope: str) -> str:
    if scope == "global":
        return "personal"
    if scope in ("personal", "project"):
        return scope
    raise RuntimeErrorMessage("scope must be 'personal' or 'project'")


def memory_record_id(value: Any, label: str = "memory id") -> str:
    return safe_id(str(value), label)


def memory_file(root: Path, directory: str, record_id: str) -> Path:
    record_id = memory_record_id(record_id)
    path = root / directory / f"{record_id}.json"
    ensure_no_symlink_components(root, path)
    return path


def _nonempty_statement(data: dict[str, Any]) -> str:
    statement = first_value(data, ("statement", "content"), "")
    if not isinstance(statement, str) or not statement.strip():
        raise RuntimeErrorMessage("memory statement must not be empty")
    return statement.strip()


def _evidence_refs(data: dict[str, Any]) -> list[Any]:
    evidence = first_value(data, ("evidence_refs", "evidence"), [])
    if evidence is None:
        return []
    if isinstance(evidence, list):
        return evidence
    return [evidence]


def _supersedes(data: dict[str, Any]) -> list[str]:
    values = data.get("supersedes", [])
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        raise RuntimeErrorMessage("supersedes must be a list of memory IDs")
    return [memory_record_id(value, "superseded memory id") for value in values]


def normalize_memory_record(
    data: dict[str, Any], *, scope: str, record_id: str, status: str, now: str
) -> dict[str, Any]:
    if status not in MEMORY_STATUSES:
        raise RuntimeErrorMessage(f"invalid memory status: {status}")
    record = {
        "schema": "memory-record.v1",
        "id": memory_record_id(record_id),
        "scope": normalize_memory_scope(scope),
        "status": status,
        "kind": data.get("kind", "fact"),
        "statement": _nonempty_statement(data),
        "applies_when": first_value(data, ("applies_when", "applies_to"), ""),
        "avoid_when": data.get("avoid_when", ""),
        "source": data.get("source", "unknown"),
        "evidence_refs": _evidence_refs(data),
        "confidence": data.get("confidence", "medium"),
        "last_verified": data.get("last_verified", now),
        "supersedes": _supersedes(data),
        "created_at": data.get("created_at", now),
        "single_writer": SINGLE_WRITER_NOTE,
    }
    for optional in ("confirmed_by", "confirmed_at", "confirmation_evidence", "superseded_by", "superseded_at"):
        if optional in data:
            record[optional] = data[optional]
    if "payload" in data:
        record["payload"] = data["payload"]
    return record


def read_memory_file(path: Path, *, expected_scope: str | None = None, expected_id: str | None = None) -> dict[str, Any]:
    ensure_no_symlink_components(path.parent.parent, path)
    record = read_json_object(path)
    if expected_id is not None and record.get("id") != expected_id:
        raise RuntimeErrorMessage(f"memory record ID does not match filename: {path}")
    if expected_scope is not None and record.get("scope") != expected_scope:
        raise RuntimeErrorMessage(f"memory record scope does not match requested scope: {path}")
    status = record.get("status")
    if status not in MEMORY_STATUSES:
        raise RuntimeErrorMessage(f"invalid memory status in {path}: {status}")
    required = ("id", "scope", "kind", "statement", "applies_when", "avoid_when", "source", "evidence_refs", "confidence", "last_verified", "supersedes")
    missing = [key for key in required if key not in record]
    if missing:
        raise RuntimeErrorMessage(f"memory record missing fields in {path}: {', '.join(missing)}")
    return record


def iter_memory_records(root: Path, scope: str, *, include_candidates: bool = True) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    directories = ["records"] + (["candidates"] if include_candidates else [])
    for directory in directories:
        folder = root / directory
        ensure_no_symlink_components(root, folder)
        if not folder.exists():
            continue
        if folder.is_symlink() or not folder.is_dir():
            raise RuntimeErrorMessage(f"unsafe memory directory: {folder}")
        for path in sorted(folder.glob("*.json")):
            ensure_no_symlink_components(root, path)
            record = read_memory_file(path, expected_scope=scope, expected_id=path.stem)
            records.append(record)
    return sorted(records, key=lambda record: (record.get("status", ""), record["id"]))


def memory_summary(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": record["id"],
        "scope": record["scope"],
        "status": record["status"],
        "kind": record["kind"],
        "statement": record["statement"],
        "applies_when": record["applies_when"],
        "last_verified": record["last_verified"],
    }


def rebuild_memory_index(root: Path, scope: str) -> Path:
    index = root / "index.md"
    ensure_no_symlink_components(root, index)
    records = iter_memory_records(root, scope, include_candidates=True)
    lines = [
        "# Communication memory index",
        "",
        SINGLE_WRITER_NOTE,
        "",
        f"- scope: `{scope}`",
        "- candidate records remain proposals until explicitly confirmed",
        "",
        "| id | status | kind | statement | last_verified |",
        "| --- | --- | --- | --- | --- |",
    ]
    for record in records:
        statement = str(record["statement"]).replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{record['id']}` | `{record['status']}` | `{record['kind']}` | "
            f"{statement} | `{record['last_verified']}` |"
        )
    try:
        index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot update {index}: {exc}") from exc
    return index


def append_memory_audit(root: Path, event: str, *, scope: str, record_id: str, **extra: Any) -> Path:
    path = root / "events.log"
    ensure_no_symlink_components(root, path)
    value = {"event": event, "at": utc_now(), "scope": scope, "id": record_id}
    value.update({key: extra_value for key, extra_value in extra.items() if key in {"supersedes", "new_id", "confirmed_by"}})
    append_json_line(path, value)
    return path


def command_memory_candidate(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    data = read_json_object(args.json_file)
    root = memory_root(scope, args.project_root)
    now = utc_now()
    record_id = candidate_id(data, now)
    record = normalize_memory_record(
        {**data, "payload": data}, scope=scope, record_id=record_id, status="candidate", now=now
    )
    path = memory_file(root, "candidates", record_id)
    if memory_file(root, "records", record_id).exists() or path.exists():
        raise RuntimeErrorMessage(f"refusing to overwrite existing memory ID: {record_id}")
    write_json(path, record, exclusive=True)
    rebuild_memory_index(root, scope)
    return {
        "command": "memory-candidate",
        "scope": scope,
        "id": record_id,
        "candidate": str(path),
        "status": "candidate",
    }


def _find_memory_record(root: Path, scope: str, record_id: str) -> tuple[Path, dict[str, Any], str]:
    candidates: list[tuple[Path, str]] = [
        (memory_file(root, "records", record_id), "records"),
        (memory_file(root, "candidates", record_id), "candidates"),
    ]
    found: list[tuple[Path, str]] = []
    for path, directory in candidates:
        if path.exists():
            if path.is_symlink():
                raise RuntimeErrorMessage(f"refusing symlink memory record: {path}")
            found.append((path, directory))
    if not found:
        raise RuntimeErrorMessage(f"memory record not found: {record_id}")
    if len(found) > 1:
        raise RuntimeErrorMessage(f"memory record exists in both records and candidates: {record_id}")
    path, directory = found[0]
    return path, read_memory_file(path, expected_scope=scope, expected_id=record_id), directory


def command_memory_list(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    root = memory_root(scope, args.project_root)
    records = iter_memory_records(root, scope, include_candidates=True)
    if args.status != "all":
        records = [record for record in records if record["status"] == args.status]
    index = rebuild_memory_index(root, scope)
    return {
        "command": "memory-list",
        "scope": scope,
        "index": str(index),
        "records": [memory_summary(record) for record in records],
    }


def command_memory_read(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    record_id = memory_record_id(args.id)
    root = memory_root(scope, args.project_root)
    index = rebuild_memory_index(root, scope)
    _, record, _ = _find_memory_record(root, scope, record_id)
    return {
        "command": "memory-read",
        "scope": scope,
        "index": str(index),
        "id": record_id,
        "record": record,
    }


def command_memory_confirm(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    if not args.evidence.strip():
        raise RuntimeErrorMessage("--evidence must not be empty")
    if not args.confirmed_by.strip():
        raise RuntimeErrorMessage("--confirmed-by must not be empty")
    root = memory_root(scope, args.project_root)
    source_path: Path | None = None
    if args.json_file:
        data = read_json_object(args.json_file)
        record_id = candidate_id(data, utc_now())
        candidate = normalize_memory_record(
            {**data, "payload": data}, scope=scope, record_id=record_id, status="candidate", now=utc_now()
        )
    else:
        record_id = memory_record_id(args.id, "candidate id")
        source_path, candidate, directory = _find_memory_record(root, scope, record_id)
        if directory != "candidates" or candidate["status"] != "candidate":
            raise RuntimeErrorMessage("memory-confirm requires a candidate record")
    target = memory_file(root, "records", record_id)
    if target.exists():
        raise RuntimeErrorMessage(f"refusing to overwrite existing memory record: {target}")
    if args.json_file and memory_file(root, "candidates", record_id).exists():
        raise RuntimeErrorMessage(f"refusing to reuse existing candidate ID: {record_id}")
    now = utc_now()
    record = normalize_memory_record(
        {
            **candidate,
            "scope": scope,
            "status": "confirmed",
            "evidence_refs": [*candidate.get("evidence_refs", []), args.evidence],
            "confirmed_by": args.confirmed_by,
            "confirmed_at": now,
            "confirmation_evidence": args.evidence,
            "last_verified": now,
            "payload": candidate.get("payload", candidate),
        },
        scope=scope,
        record_id=record_id,
        status="confirmed",
        now=now,
    )
    write_json(target, record, exclusive=True)
    if source_path is not None:
        source_path.unlink()
    rebuild_memory_index(root, scope)
    audit = append_memory_audit(root, "memory_confirmed", scope=scope, record_id=record_id, confirmed_by=args.confirmed_by)
    return {"command": "memory-confirm", "scope": scope, "id": record_id, "record": str(target), "audit": str(audit)}


def command_memory_supersede(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    old_id = memory_record_id(args.id, "memory id")
    data = read_json_object(args.json_file)
    if not args.evidence.strip() or not args.confirmed_by.strip():
        raise RuntimeErrorMessage("memory-correct requires non-empty --evidence and --confirmed-by")
    root = memory_root(scope, args.project_root)
    old_path, old_record, old_directory = _find_memory_record(root, scope, old_id)
    if old_directory != "records" or old_record["status"] != "confirmed":
        raise RuntimeErrorMessage("memory-correct requires a confirmed record")
    new_id = candidate_id(data, utc_now())
    if new_id == old_id:
        raise RuntimeErrorMessage("corrected memory must have a new ID")
    new_path = memory_file(root, "records", new_id)
    if new_path.exists() or memory_file(root, "candidates", new_id).exists():
        raise RuntimeErrorMessage(f"refusing to overwrite existing memory ID: {new_id}")
    now = utc_now()
    new_record = normalize_memory_record(
        {
            **data,
            "scope": scope,
            "status": "confirmed",
            "supersedes": [old_id],
            "evidence_refs": [*_evidence_refs(data), args.evidence],
            "confirmed_by": args.confirmed_by,
            "confirmed_at": now,
            "confirmation_evidence": args.evidence,
            "last_verified": now,
            "payload": data,
        },
        scope=scope,
        record_id=new_id,
        status="confirmed",
        now=now,
    )
    write_json(new_path, new_record, exclusive=True)
    old_record["status"] = "superseded"
    old_record["superseded_by"] = new_id
    old_record["superseded_at"] = now
    write_json(old_path, old_record)
    rebuild_memory_index(root, scope)
    audit = append_memory_audit(root, "memory_superseded", scope=scope, record_id=old_id, new_id=new_id, supersedes=old_id)
    return {"command": "memory-correct", "scope": scope, "id": new_id, "supersedes": old_id, "record": str(new_path), "audit": str(audit)}


def command_memory_forget(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    record_id = memory_record_id(args.id)
    root = memory_root(scope, args.project_root)
    path, record, directory = _find_memory_record(root, scope, record_id)
    path.unlink()
    rebuild_memory_index(root, scope)
    audit = append_memory_audit(root, "memory_forgotten", scope=scope, record_id=record_id)
    return {"command": "memory-forget", "scope": scope, "id": record_id, "removed": str(path), "audit": str(audit)}


def _matches_context(value: Any, context: dict[str, str]) -> bool:
    if value is None or value == "":
        return True
    if isinstance(value, dict):
        for key, expected in value.items():
            actual = context.get(str(key), "")
            values = expected if isinstance(expected, list) else [expected]
            if not any(str(item).lower() in {actual.lower(), "*", "all", "any"} for item in values):
                return False
        return True
    values = value if isinstance(value, list) else [value]
    haystack = " ".join(context.values()).lower()
    return any(str(item).lower() in ("*", "all", "any") or str(item).lower() in haystack for item in values)


def command_memory_slice(args: argparse.Namespace) -> dict[str, Any]:
    task_id = safe_id(args.task_id, "task id")
    role = safe_id(args.role, "role")
    if args.include_candidates and role not in {"coordinator", "communication_coordinator", "planner"}:
        raise RuntimeErrorMessage("--include-candidates is allowed only for coordinator or planner")
    task_dir, _ = task_directory(args.project_root, task_id)
    if not task_dir.is_dir():
        raise RuntimeErrorMessage(f"task does not exist: {task_dir}")
    scopes = args.scope or ["personal", "project"]
    records: list[dict[str, Any]] = []
    context = {"task_id": task_id, "role": role, "project": absolute_path(args.project_root).name}
    for raw_scope in scopes:
        scope = normalize_memory_scope(raw_scope)
        root = memory_root(scope, args.project_root)
        for record in iter_memory_records(root, scope, include_candidates=args.include_candidates):
            if record["status"] == "candidate" and not args.include_candidates:
                continue
            if record["status"] == "superseded":
                continue
            if not _matches_context(record.get("applies_when"), context):
                continue
            if record.get("avoid_when") and _matches_context(record.get("avoid_when"), context):
                continue
            records.append(record)
    records.sort(key=lambda record: (record["scope"], record["id"]))
    path = task_dir / "memory-slice.md"
    ensure_no_symlink_components(task_dir, path)
    lines = [
        "# Memory slice",
        "",
        f"- task_id: `{task_id}`",
        f"- role: `{role}`",
        f"- statuses: `{'confirmed,candidate' if args.include_candidates else 'confirmed'}`",
        "",
    ]
    for record in records:
        lines.extend([
            f"## `{record['scope']}` / `{record['id']}`",
            "",
            f"- status: `{record['status']}`",
            f"- kind: `{record['kind']}`",
            f"- statement: {record['statement']}",
            f"- last_verified: `{record['last_verified']}`",
            "",
        ])
    try:
        path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        raise RuntimeErrorMessage(f"cannot write {path}: {exc}") from exc
    return {"command": "memory-slice", "task_id": task_id, "role": role, "slice": str(path), "records": [memory_summary(record) for record in records]}


def command_memory_use(args: argparse.Namespace) -> dict[str, Any]:
    scope = normalize_memory_scope(args.scope)
    record_id = memory_record_id(args.id)
    root = memory_root(scope, args.project_root)
    now = utc_now()
    usage = {
        "event": "memory_use",
        "at": now,
        "scope": scope,
        "id": record_id,
        "outcome": args.outcome,
        "single_writer": SINGLE_WRITER_NOTE,
    }
    path = root / "usage.log"
    ensure_no_symlink_components(root, path)
    append_json_line(path, usage)
    return {
        "command": "memory-use",
        "scope": scope,
        "id": record_id,
        "usage_log": str(path),
        "at": now,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Communication v2 runtime records")
    commands = parser.add_subparsers(dest="command", required=True)

    project_init = commands.add_parser("project-init", help="initialize project coordination directories")
    project_init.add_argument("project_root")
    project_init.set_defaults(handler=command_project_init)

    task_init = commands.add_parser("task-init", help="initialize a task ledger")
    task_init.add_argument("project_root")
    task_init.add_argument("--task-id", required=True)
    task_init.add_argument("--title", required=True)
    task_init.set_defaults(handler=command_task_init)

    task_snapshot = commands.add_parser("task-snapshot", help="update a task ledger and append an event")
    task_snapshot.add_argument("project_root")
    task_snapshot.add_argument("--task-id", required=True)
    task_snapshot.add_argument("--json-file", required=True)
    task_snapshot.set_defaults(handler=command_task_snapshot)

    handoff = commands.add_parser("handoff-write", help="write a structured execution handoff")
    handoff.add_argument("project_root")
    handoff.add_argument("--task-id", required=True)
    handoff.add_argument("--role", required=True)
    handoff.add_argument("--json-file", required=True)
    handoff.set_defaults(handler=command_handoff_write)

    dispatch = commands.add_parser("dispatch-write", help="write a platform-neutral agent dispatch plan")
    dispatch.add_argument("project_root")
    dispatch.add_argument("--task-id", required=True)
    dispatch.add_argument("--json-file", required=True)
    dispatch.set_defaults(handler=command_dispatch_write)

    report = commands.add_parser("report-write", help="archive a professional agent report")
    report.add_argument("project_root")
    report.add_argument("--task-id", required=True)
    report.add_argument("--role", required=True)
    report.add_argument("--json-file", required=True)
    report.set_defaults(handler=command_report_write)

    review = commands.add_parser("review-write", help="archive an independent review")
    review.add_argument("project_root")
    review.add_argument("--task-id", required=True)
    review.add_argument("--json-file", required=True)
    review.set_defaults(handler=command_review_write)

    memory_scopes = ("personal", "project", "global")

    memory_candidate = commands.add_parser("memory-candidate", help="write a candidate memory record")
    memory_candidate.add_argument("scope", choices=memory_scopes)
    memory_candidate.add_argument("--json-file", required=True)
    memory_candidate.add_argument("--project-root")
    memory_candidate.set_defaults(handler=command_memory_candidate)

    memory_list = commands.add_parser("memory-list", help="list short memory record summaries")
    memory_list.add_argument("scope", choices=memory_scopes)
    memory_list.add_argument("--status", choices=("all", *MEMORY_STATUSES), default="all")
    memory_list.add_argument("--project-root")
    memory_list.set_defaults(handler=command_memory_list)

    memory_read = commands.add_parser("memory-read", help="read one memory record by ID")
    memory_read.add_argument("scope", choices=memory_scopes)
    memory_read.add_argument("--id", required=True)
    memory_read.add_argument("--project-root")
    memory_read.set_defaults(handler=command_memory_read)

    memory_confirm = commands.add_parser("memory-confirm", help="promote a candidate with explicit evidence")
    memory_confirm.add_argument("scope", choices=memory_scopes)
    memory_confirm_group = memory_confirm.add_mutually_exclusive_group(required=True)
    memory_confirm_group.add_argument("--id", help="candidate ID")
    memory_confirm_group.add_argument("--json-file", help="direct record input for explicit confirmation")
    memory_confirm.add_argument("--evidence", required=True)
    memory_confirm.add_argument("--confirmed-by", required=True)
    memory_confirm.add_argument("--project-root")
    memory_confirm.set_defaults(handler=command_memory_confirm)

    memory_correct = commands.add_parser("memory-correct", aliases=("memory-supersede",), help="write a corrected record linked to an old record")
    memory_correct.add_argument("scope", choices=memory_scopes)
    memory_correct.add_argument("--id", required=True, help="old confirmed memory ID")
    memory_correct.add_argument("--json-file", required=True)
    memory_correct.add_argument("--evidence", required=True)
    memory_correct.add_argument("--confirmed-by", required=True)
    memory_correct.add_argument("--project-root")
    memory_correct.set_defaults(handler=command_memory_supersede)

    memory_forget = commands.add_parser("memory-forget", help="remove a memory record and retain a minimal audit event")
    memory_forget.add_argument("scope", choices=memory_scopes)
    memory_forget.add_argument("--id", required=True)
    memory_forget.add_argument("--project-root")
    memory_forget.set_defaults(handler=command_memory_forget)

    memory_slice = commands.add_parser("memory-slice", help="select memory for a task and role")
    memory_slice.add_argument("project_root")
    memory_slice.add_argument("--task-id", required=True)
    memory_slice.add_argument("--role", required=True)
    memory_slice.add_argument("--scope", action="append", choices=memory_scopes)
    memory_slice.add_argument("--include-candidates", action="store_true")
    memory_slice.set_defaults(handler=command_memory_slice)

    memory_use = commands.add_parser("memory-use", help="append a memory usage outcome")
    memory_use.add_argument("scope", choices=memory_scopes)
    memory_use.add_argument("--id", required=True)
    memory_use.add_argument("--outcome", required=True)
    memory_use.add_argument("--project-root")
    memory_use.set_defaults(handler=command_memory_use)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = args.handler(args)
    except RuntimeErrorMessage as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
