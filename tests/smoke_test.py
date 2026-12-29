from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "communication" / "scripts" / "communication_runtime.py"
ADAPTER = ROOT / "communication" / "scripts" / "superpowers_adapter.py"


def run(*args: object) -> dict:
    result = subprocess.run(
        ["python3", *[str(arg) for arg in args]],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout) if result.stdout.strip().startswith("{") else {}


def main() -> None:
    project_root = Path(tempfile.mkdtemp(prefix="communication-smoke-"))
    try:
        run(RUNTIME, "project-init", project_root)
        run(RUNTIME, "task-init", project_root, "--task-id", "smoke", "--title", "Smoke test")

        dispatch = project_root / "dispatch.json"
        dispatch.write_text(json.dumps({
            "schema": "agent-dispatch-plan.v1",
            "task_kind": "verification",
            "slots": [{
                "role": "investigator",
                "independent_context": True,
                "write_scope": "read_only",
                "deliverables": ["observations"],
            }],
        }))
        run(RUNTIME, "dispatch-write", project_root, "--task-id", "smoke", "--json-file", dispatch)

        report = project_root / "report.json"
        report.write_text(json.dumps({
            "schema": "diagnostic-report.v1",
            "status": "complete",
            "facts": ["smoke passed"],
            "judgments": [],
            "uncertainties": [],
            "evidence": ["smoke"],
        }))
        run(RUNTIME, "report-write", project_root, "--task-id", "smoke", "--role", "investigator", "--json-file", report)

        review = project_root / "review.json"
        review.write_text(json.dumps({
            "schema": "independent-review.v1",
            "status": "complete",
            "findings": [],
            "evidence": ["smoke"],
        }))
        run(RUNTIME, "review-write", project_root, "--task-id", "smoke", "--json-file", review)

        candidate = project_root / "memory.json"
        candidate.write_text(json.dumps({
            "id": "smoke-memory",
            "kind": "fact",
            "statement": "Smoke memory",
            "source": "test",
        }))
        run(RUNTIME, "memory-candidate", "project", "--project-root", project_root, "--json-file", candidate)
        run(RUNTIME, "memory-confirm", "project", "--project-root", project_root, "--id", "smoke-memory", "--evidence", "Smoke evidence", "--confirmed-by", "test")
        run(RUNTIME, "memory-slice", project_root, "--task-id", "smoke", "--role", "coordinator")

        handoff = project_root / "handoff.json"
        handoff.write_text(json.dumps({
            "raw_user_request": "Smoke handoff",
            "confirmed_goal": "Smoke handoff",
            "scope": ["coordination records"],
            "scope_out": ["business artifacts"],
            "authorization": {"status": "explicit", "scope": ["coordination records"], "evidence": "Explicit smoke authorization"},
            "acceptance": {"technical": ["record exists"], "product": ["user review"]},
            "review_plan": {"fresh_context": True, "reviewer_role": "reviewer"},
        }))
        run(RUNTIME, "handoff-write", project_root, "--task-id", "smoke", "--role", "implementer", "--json-file", handoff)

        package = project_root / "package.md"
        subprocess.run(["python3", str(ADAPTER), "handoff", str(handoff), "--out", str(package)], check=True, capture_output=True, text=True)
        assert package.exists()

        result = project_root / "result.json"
        result.write_text(json.dumps({"status": "done", "tests": ["smoke"], "unverified": ["product acceptance pending"]}))
        result_report = project_root / "result.md"
        subprocess.run(["python3", str(ADAPTER), "result", str(result), "--out", str(result_report)], check=True, capture_output=True, text=True)
        assert result_report.exists()

        snapshot = project_root / "snapshot.json"
        snapshot.write_text(json.dumps({"goal": "smoke", "phase": "technical_review", "authorization": {"status": "none"}, "completed": ["all"], "next_step": "done", "compact": True}))
        run(RUNTIME, "task-snapshot", project_root, "--task-id", "smoke", "--json-file", snapshot)

        task_dir = project_root / ".communication" / "work" / "smoke"
        assert list((task_dir / "handoffs").glob("*.json"))
        assert list((task_dir / "reports").glob("*.json"))
        assert list((task_dir / "reviews").glob("*.json"))
        assert (task_dir / "memory-slice.md").exists()
        assert "context_compact" in (task_dir / "events.log").read_text()
        print("communication smoke test passed")
    finally:
        shutil.rmtree(project_root, ignore_errors=True)


if __name__ == "__main__":
    main()
