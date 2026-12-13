import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from docker.project_image import recipe
from harness.maintenance import delegate, draft, issue_workspace, retry_copy
from harness.search_snapshot import SearchSnapshot
from harness.tools import build_registry
from harness.trace import TraceLogger
from harness.verification import repair_plan


class Encoder:
    model_name = "fixture"

    def encode_documents(self, texts):
        return [[1., 0.] for _ in texts]

    def encode_query(self, query):
        return [1., 0.]


def test_snapshot_incremental_and_stale(tmp_path):
    path = tmp_path / "alpha.py"
    path.write_text("def reserve(): pass")
    (tmp_path / ".env").write_text("reserve=secret")
    index = SearchSnapshot(tmp_path, Encoder())
    assert index.sync()["encoded"] == 1
    assert index.sync()["encoded"] == 0
    for mode in ("bm25", "dense", "rrf", "rerank"):
        assert index.search("reserve", mode)[0]["path"] == "alpha.py"
    assert index.explore(["missing", "reserve"]) == [[], index.search("reserve")]
    with pytest.raises(ValueError):
        index.explore(["reserve"] * 5)
    path.write_text("def release(): pass")
    assert not index.search("reserve")
    assert index.sync()["encoded"] == 1
    path.unlink()
    assert not index.search("release", "dense")
    assert not index.sync()["files"]


def test_issue_to_review_after_failed_edit(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "add.py").write_text("def add(a,b): return a-b")
    config = tmp_path / "mcp.json"
    config.write_text(json.dumps({"version": 1, "servers": [{
        "name": "github", "command": sys.executable,
        "args": [str(Path(__file__).parent.resolve() / "fixtures/external_mcp_server.py")],
        "tools": {"issue_read": "read"}, "timeout": 20}]}))
    args = SimpleNamespace(workspace=source, session=tmp_path / "session", config=config,
                           repository="demo/example", number=7, destination=tmp_path / "retry")
    issue_workspace(args)
    assert "addition" in (args.session / "issue.json").read_text()
    candidate = args.session / "workspace/add.py"
    candidate.write_text("def add(a,b): return a*b")
    retry_copy(args)
    assert "a-b" in (args.destination / "workspace/add.py").read_text()
    assert "a*b" in candidate.read_text()
    args.session = args.destination
    (args.session / "workspace/add.py").write_text("def add(a,b): return a+b")
    draft(args)
    assert "demo/example#7" in (args.session / "pr-draft.md").read_text()
    assert "a+b" in (args.session / "review.patch").read_text()
    assert "a-b" in (source / "add.py").read_text()


def test_build_recipe_and_repair_plan():
    base = "verify@sha256:" + "1" * 64
    lock = "foo==1.0 --hash=sha256:" + "a" * 64
    dockerfile, tag = recipe(base, lock)
    assert "--require-hashes" in dockerfile and dockerfile.endswith("USER 10001:10001\n")
    assert tag != recipe(base, lock.replace("1.0", "2.0"))[1]
    with pytest.raises(ValueError):
        recipe(base, "--extra-index-url https://example.com")
    report = {"checks": [{"status": "failed", "tool": "ruff", "diagnostics": [{"code": "F821"}]}]}
    assert repair_plan(report, 1)["category"] == "symbol"
    assert repair_plan(report, 2)["category"] == "recurring"


def test_exploration_tool_is_opt_in_bounded_and_refreshable(tmp_path, monkeypatch):
    root = tmp_path / "src"
    root.mkdir()
    trace = TraceLogger(tmp_path / "trace.jsonl")
    monkeypatch.delenv("HARNESS_EXPLORATION", raising=False)
    assert "explore_sources" not in build_registry(root, trace).names()
    monkeypatch.setenv("HARNESS_EXPLORATION", "on")
    registry = build_registry(root, trace)
    source = root / "module.py"
    source.write_text("def reserve(): pass")
    assert registry.call("explore_sources", queries=["reserve"]).ok
    assert not registry.call("explore_sources", queries=["reserve"] * 5).ok
    source.write_text("def release(): pass")
    assert json.loads(registry.call("explore_sources", queries=["reserve"]).output) == [[]]
    assert json.loads(registry.call("explore_sources", queries=["release"], refresh=True).output)[0]


def test_delegate_denies_unadvertised_writes(tmp_path):
    from tests.test_agent import FakeBlock, FakeClient, FakeResponse

    root = tmp_path / "source"
    root.mkdir()
    (root / "a.py").write_text("def reserve(): pass")

    def factory():
        return FakeClient([
            FakeResponse("tool_use", [FakeBlock("tool_use", id="a", name="locate", input={"query": "reserve"})]),
            FakeResponse("tool_use", [FakeBlock("tool_use", id="b", name="write_file",
                                                 input={"path": "evil.py", "content": "x"})]),
            FakeResponse("end_turn", [FakeBlock("text", text="a.py")]),
        ]), "fixture"

    rows = delegate(root, tmp_path / "logs", ["reserve", "caller"], factory)
    assert [r["usage"]["tools"] for r in rows] == [2, 2]
    assert not (root / "evil.py").exists()
    for i in range(2):
        assert "unknown_tool" in (tmp_path / f"logs/branch-{i}.jsonl").read_text()


def test_first_edit_is_frozen_outside_candidate(tmp_path):
    from harness.challenge_eval import CandidateTrace

    root = tmp_path / "src"
    root.mkdir()
    (root / "a.py").write_text("x=0")
    trace = CandidateTrace(tmp_path, root, ["a.py"])
    registry = build_registry(root, trace, allow_write=True)
    for i in (1, 2):
        assert registry.call("write_file", path="a.py", content=f"x={i}").ok
    assert (trace.first / "a.py").read_text() == "x=1"
    assert (root / "a.py").read_text() == "x=2"
