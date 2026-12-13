from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .agent import run_agent
from .context_window import ContextConfig
from .evidence_metrics import summarize_evidence_use
from .execution import DockerExecutionConfig, DockerExecutor, HostExecutor
from .run_store import SQLiteRunStore
from .tools import build_registry
from .trace import TraceLogger
from .trace_viewer import load_trace_events
from .workspace import WorkspaceSession


def _hashes(root: Path) -> dict[str, str]:
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Challenge inputs cannot contain links")
        if path.is_file() and not {"__pycache__", ".pytest_cache"}.intersection(path.parts):
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


class CandidateTrace(TraceLogger):
    """Capture the first successful file edit without revealing acceptance to the model."""

    def __init__(self, folder: Path, candidate: Path, editable: list[str]):
        super().__init__(folder / "trace.jsonl")
        self.candidate = candidate
        self.editable = editable
        self.first = folder / "first-edit"
        self.captured = False

    def log(self, event: str, **data: Any) -> None:
        super().log(event, **data)
        if (self.captured or event != "tool_call" or not data.get("ok")
                or data.get("tool") not in {"write_file", "edit_file"}):
            return
        self.captured = True
        if set(_hashes(self.candidate)) == set(self.editable):
            for name in self.editable:
                (self.first / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.candidate / name, self.first / name)


def load_suite(path: Path) -> dict[str, Any]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    if spec.get("schema_version") != 1 or not spec.get("tasks"):
        raise ValueError("Invalid challenge suite")
    ids = set()
    root = path.resolve().parent
    for task in spec["tasks"]:
        name = task["id"]
        if name in ids or not name.replace("_", "").isalnum():
            raise ValueError("Invalid or duplicate challenge ID")
        ids.add(name)
        if type(task.get("expected_tests")) is not int or task["expected_tests"] <= 0:
            raise ValueError("Expected acceptance test count must be positive")
        for relative in task["editable"]:
            if not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.py", relative):
                raise ValueError("Editable challenge files must be relative Python paths")
            if not (root / "workspaces" / name / relative).is_file():
                raise ValueError("Missing challenge source")
        if not (root / "acceptance" / (name + ".py")).is_file():
            raise ValueError("Missing external acceptance")
    _hashes(root)
    return spec


class AcceptanceDockerExecutor(DockerExecutor):
    def __init__(self, workspace: Path, acceptance: Path):
        super().__init__(workspace, DockerExecutionConfig.from_env())
        self.acceptance = acceptance.resolve()
        if (self.config.network != "none" or int(self.config.user.split(":")[0]) == 0
                or not self.config.read_only_root or self.config.fallback_to_host):
            raise ValueError("Acceptance requires restricted Docker without host fallback")

    def docker_argv(self, argv: Sequence[str], env: Mapping[str, str] | None = None,
                    container_name: str | None = None) -> list[str]:
        command = super().docker_argv(argv, env, container_name)
        if "," in str(self.acceptance):
            raise ValueError("Acceptance mount cannot contain a comma")
        position = len(command) - len(argv) - 1
        command[position:position] = ["--mount", f"type=bind,source={self.acceptance},target=/acceptance,readonly"]
        return command


def verify_submission(root: Path, task: dict[str, Any], candidate: Path, *, backend: str) -> dict[str, Any]:
    if backend not in {"host", "docker"}:
        raise ValueError("Unknown acceptance backend")
    if set(_hashes(candidate)) != set(task["editable"]):
        return {"passed": False, "reason": "submission contains missing or unauthorized files"}
    protected = _hashes(root / "acceptance")
    with tempfile.TemporaryDirectory(prefix="mini-agent-acceptance-") as folder:
        submission = Path(folder)
        results = submission / "results"
        results.mkdir()
        for name in task["editable"]:
            (submission / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(candidate / name, submission / name)
        if backend == "docker":
            submission.chmod(0o755)
            results.chmod(0o777)
            for name in task["editable"]:
                for parent in (submission / name).parents:
                    if parent == submission:
                        break
                    parent.chmod(0o755)
                (submission / name).chmod(0o644)
        executor = (AcceptanceDockerExecutor(submission, root / "acceptance")
                    if backend == "docker" else HostExecutor(submission))
        acceptance = "/acceptance" if backend == "docker" else str(root / "acceptance")
        target = executor.workspace_path.replace("\\", "/")
        wrapper = ("import os,runpy;os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1';"
                   "os.environ['PYTEST_ADDOPTS']='';runpy.run_module('pytest',run_name='__main__')")
        result = executor.run([
            executor.python_executable, "-I", "-c", wrapper, "-c", acceptance + "/pytest.ini",
            "--confcutdir=" + acceptance, "-p", "no:cacheprovider", "-o", "pythonpath=" + target,
            "--junitxml=" + target + "/results/result.xml", acceptance + "/" + task["id"] + ".py",
        ], timeout=60, env={"PYTHONDONTWRITEBYTECODE": "1"})
        cases = []
        try:
            cases = list(ET.parse(results / "result.xml").iter("testcase"))
        except (OSError, ET.ParseError):
            pass
        clean = all(not list(case) for case in cases)
        unchanged = protected == _hashes(root / "acceptance")
        passed = result.returncode == 0 and len(cases) == task["expected_tests"] and clean and unchanged
        return {"passed": passed, "returncode": result.returncode, "test_cases": len(cases),
                "acceptance_unchanged": unchanged, "timed_out": result.timed_out,
                "output": result.output[-6000:], "backend": backend}


def run_challenges(suite_path: Path, output: Path, *, mode: str = "validate",
                   backend: str = "host", compare_backends: bool = False,
                   max_turns: int = 12, context_enabled: bool = True,
                   context_budget: int = 24000) -> dict[str, Any]:
    spec = load_suite(suite_path)
    root = suite_path.resolve().parent
    if mode not in {"validate", "agent"}:
        raise ValueError("Challenge mode must be validate or agent")
    if mode == "agent" and (backend != "docker" or shutil.which("docker") is None):
        raise ValueError("Model-driven challenges require Docker; host mode is trusted validation only")
    if compare_backends and mode != "agent":
        raise ValueError("Backend comparison requires actual agent mode")
    output = output.resolve()
    if output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("Challenge output must be outside the suite")
    output.mkdir(parents=True, exist_ok=False)
    protected = _hashes(root)
    rows = []
    order = ["lexical", "hybrid", "hybrid", "lexical"] if compare_backends else ["lexical"]
    for trial, retrieval in enumerate(order):
        for task in spec["tasks"]:
            folder = output / f"{trial}-{retrieval}" / task["id"]
            candidate = folder / "workspace"
            source = root / "workspaces" / task["id"]
            if mode == "agent":
                # A frozen package has no Git history. Diff only against its own starting files.
                session = WorkspaceSession.create(source, folder)
                if _hashes(candidate) != _hashes(source):
                    raise ValueError("Challenge workspace copy omitted source files")
            else:
                shutil.copytree(source, candidate,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            baseline = verify_submission(root, task, candidate, backend=backend)
            if (baseline.get("returncode") != 1 or baseline.get("test_cases") != task["expected_tests"]
                    or not baseline.get("acceptance_unchanged")):
                raise ValueError("Baseline acceptance did not execute correctly; no model request is allowed")
            if mode == "validate":
                for name in task["editable"]:
                    shutil.copyfile(root / "reference" / task["id"] / name, candidate / name)
            else:
                trace = CandidateTrace(folder, candidate, task["editable"])
                executor = DockerExecutor(candidate)
                policy = executor.describe()
                if (policy["network"] != "none" or int(str(policy["user"]).split(":")[0]) == 0
                        or policy["fallback_to_host"] or not policy["read_only_root"]):
                    raise ValueError("Agent requires restricted Docker")
                registry = build_registry(candidate, trace, allow_write=True,
                                          retrieval_backend=retrieval, executor=executor)
                registry.baseline_workspace = session.baseline
                prompt = (task["prompt"] + "\nSubmission scope: only these files may remain: "
                          + ", ".join(task["editable"]) + ". External acceptance is not available in this workspace.")
                store = SQLiteRunStore(folder / "runs.sqlite3")
                started = time.monotonic()
                run_agent(prompt, registry, max_turns=max_turns, run_store=store,
                          context_config=ContextConfig(enabled=context_enabled, max_input_tokens=context_budget))
                elapsed = time.monotonic() - started
                runs = store.list_runs()
                state = store.load(runs[0]["id"]) if len(runs) == 1 else {}
            verdict = verify_submission(root, task, candidate, backend=backend)
            row = {"task_id": task["id"], "trial": trial, "retrieval_backend": retrieval,
                   "baseline": baseline, "verdict": verdict}
            if mode == "agent":
                row["normal_end"] = state.get("status") == "completed"
                row["stop_reason"] = state.get("stop_reason")
                row["normal_and_accepted"] = row["normal_end"] and verdict["passed"]
                events, _ = load_trace_events(folder / "trace.jsonl")
                row["seconds"] = round(elapsed, 3)
                row["tool_calls"] = sum(e["event"] == "tool_call" for e in events)
                row["model_responses"] = sum(e["event"] == "agent_response" for e in events)
                row["truncation_retries"] = sum(e["event"] == "truncation_retry" for e in events)
                row["final_only"] = any(e["event"] == "agent_turn_budget" and e["data"].get("final_only")
                                        for e in events)
                row["context_enabled"] = context_enabled
                row["context_budget"] = context_budget
                row["model"] = state.get("model")
                row["first_file_edit_passed"] = (
                    verify_submission(root, task, trace.first, backend=backend)["passed"]
                    if trace.first.exists() else False if trace.captured else None
                )
                before = _hashes(root / "workspaces" / task["id"])
                reference = _hashes(root / "reference" / task["id"])
                submitted = _hashes(candidate)
                row["outside_reference_paths"] = sorted(
                    name for name in before.keys() | submitted.keys()
                    if before.get(name) != submitted.get(name) and reference.get(name) == before.get(name)
                )
                usage = [e["data"].get("usage") for e in events if e["event"] == "agent_response"]
                row["reported_tokens"] = (sum(u["input_tokens"] + u["output_tokens"] for u in usage)
                                          if usage and all(u and any(u.values()) for u in usage) else None)
                row["input_bytes_estimate"] = sum(e["data"]["after_estimated_tokens"] for e in events
                                                  if e["event"] == "context_request")
                row["evidence_use"] = summarize_evidence_use(events)
            rows.append(row)
    unchanged = protected == _hashes(root)
    result = {"schema_version": 1, "mode": mode, "split": spec["split"], "backend": backend,
              "execution_order": order, "protected_inputs_unchanged": unchanged,
              "rows": rows, "passed": sum(bool(row["verdict"]["passed"]) for row in rows),
              "interpretation": ("Reference validation, not an agent score" if mode == "validate"
                                 else "Public author-known challenge performance; not blind generalization")}
    if mode == "agent":
        result["normal_and_accepted"] = sum(row["normal_and_accepted"] for row in rows)
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not unchanged:
        raise ValueError("Protected challenge inputs changed")
    return result
