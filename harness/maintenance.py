"""Operator commands. Issue content never controls permissions, tools or paths."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .mcp_client import ExternalMCPTools, load_client_config
from .search_snapshot import SearchSnapshot
from .tools import Tool, ToolRegistry, ToolResult
from .trace import TraceLogger
from .workspace import WorkspaceSession


def issue_workspace(args):
    owner, repo = args.repository.split("/")
    if not all(re.fullmatch(r"[\w.-]+", value) for value in (owner, repo)) or args.number < 1:
        raise ValueError("Expected owner/repo and positive issue number")
    servers = load_client_config(args.config)
    if len(servers) != 1 or servers[0].tools != {"issue_read": "read"}:
        raise ValueError("Use a dedicated issue_read-only MCP configuration")
    if args.config.resolve().is_relative_to(Path(args.workspace).resolve()):
        raise ValueError("Keep operator configuration outside the source tree")
    session = WorkspaceSession.create(Path(args.workspace), args.session)
    registry = ToolRegistry(session.workspace, TraceLogger(session.path / "issue.jsonl"))
    with ExternalMCPTools(registry, args.config):
        result = registry.call(f"mcp__{servers[0].name}__issue_read", method="get",
                               owner=owner, repo=repo, issue_number=args.number)
    if not result.ok or (result.metadata or {}).get("output_truncated"):
        raise ValueError("Issue read failed or truncated; inspect operator trace")
    issue = {"repository": args.repository, "number": args.number, "untrusted_issue": result.output}
    (session.path / "issue.json").write_text(json.dumps(issue), encoding="utf-8")
    print("Issue staged for operator review:", session.path)


def draft(args):
    session = WorkspaceSession(args.session)
    issue = json.loads((session.path / "issue.json").read_text(encoding="utf-8"))
    review = session.review()
    if not review["entries"]:
        raise ValueError("No changes to review")
    files = "\n".join("- " + json.dumps(e["path"]) for e in review["entries"])
    body = (f"# Draft: {issue['repository']}#{issue['number']}\n\n"
            f"Review ID: {review['id']}\n\nChanged files:\n{files}\n\n"
            "Verification: pending operator review. Inspect review.patch before publication.\n")
    with (session.path / "pr-draft.md").open("x", encoding="utf-8") as out:
        out.write(body)
    print(review["id"])


def retry_copy(args):
    previous = WorkspaceSession(args.session)
    if args.destination.resolve().is_relative_to(previous.path):
        raise ValueError("Retry destination must be outside the failed session")
    with previous.operations.lock("workspace"):
        previous.ensure_available()
        previous.changes()
        fresh = WorkspaceSession.create(previous.source, args.destination)
        if fresh.metadata["files"] != previous.metadata["files"]:
            raise ValueError("Original source drifted; do not reuse this candidate")
        issue = previous.path / "issue.json"
        if issue.is_file() and not issue.is_symlink():
            (fresh.path / "issue.json").write_bytes(issue.read_bytes())
        print(fresh.path)


def explore(args):
    snapshot = SearchSnapshot(Path(args.workspace))
    metrics = snapshot.sync()
    print(json.dumps({"index": metrics, "evidence": snapshot.explore(args.query)}, indent=2))


def delegate(root, output, questions, client_factory):
    """Operator-only fan-out; no inherited tools, credentials or writable actions."""
    from .agent import _run_turns
    from .context_window import ContextConfig
    from .run_controls import RunControlConfig, RunControls

    if output.resolve().is_relative_to(root.resolve()) or not 1 <= len(questions) <= 4:
        raise ValueError("Use external traces and one to four questions")
    if any(not q.strip() or len(q) > 512 for q in questions):
        raise ValueError("Invalid question")
    output.mkdir(parents=True, exist_ok=False)
    snapshot = SearchSnapshot(root)
    snapshot.sync()

    def locate(query):
        hits = snapshot.search(query)
        return ToolResult(True, json.dumps(hits))

    def worker(pair):
        index, question = pair
        child = ToolRegistry(root, TraceLogger(output / f"branch-{index}.jsonl"))
        child.register(Tool("locate", "Find source paths and line ranges. No file contents.",
                            {"type": "object", "required": ["query"], "properties": {
                                "query": {"type": "string", "maxLength": 512}}}, locate))
        child.run_controls = RunControls(RunControlConfig(max_tools=3, repeat_limit=2), root)
        child.run_controls.start()
        client, model = client_factory()
        answer = _run_turns(child, client, model, "Locate relevant files. Cite observed ranges only.",
                            child.schemas(), [{"role": "user", "content": question}], set(),
                            4, 0, None, 0, ContextConfig())
        return {"question": question, "untrusted_answer": answer[:2000],
                "usage": child.run_controls.checkpoint()}

    with ThreadPoolExecutor(max_workers=len(questions)) as pool:
        return list(pool.map(worker, enumerate(questions)))


def run_delegates(args):
    from .model_clients import create_default_model_client

    def factory():
        client, config = create_default_model_client()
        return client, config.default_model

    print(json.dumps(delegate(Path(args.workspace), args.output, args.question, factory)))


def register_commands(sub):
    branches = sub.add_parser("delegate", help="Opt-in model calls for read-only source location")
    branches.add_argument("question", nargs="+")
    branches.add_argument("--output", required=True, type=Path)
    branches.add_argument("--allow-model-calls", action="store_true", required=True)
    branches.set_defaults(func=run_delegates)
    search = sub.add_parser("explore", help="Run up to four read-only BM25 searches")
    search.add_argument("query", nargs="+")
    search.set_defaults(func=explore)
    issue = sub.add_parser("issue-stage", help="Read an issue via MCP into an isolated session")
    issue.add_argument("repository")
    issue.add_argument("number", type=int)
    issue.add_argument("--config", type=Path, required=True)
    issue.add_argument("--session", type=Path, required=True)
    issue.set_defaults(func=issue_workspace)
    review = sub.add_parser("issue-draft", help="Generate a local diff and PR draft, never publish")
    review.add_argument("session", type=Path)
    review.set_defaults(func=draft)
    retry = sub.add_parser("retry-copy", help="Start a fresh isolated candidate without altering failed edits")
    retry.add_argument("session", type=Path)
    retry.add_argument("destination", type=Path)
    retry.set_defaults(func=retry_copy)
