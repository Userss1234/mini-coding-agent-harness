import pytest

from harness.agent import run_agent
from harness.model_clients import _parse_openai_response
from harness.run_store import SQLiteRunStore
from harness.tools import build_registry
from harness.trace import TraceLogger
from tests.test_agent import FakeClient

WRITE = {"id": "partial", "function": {"name": "write_file",
         "arguments": '{"path":"unexpected.py","content":"x"}'}}


@pytest.mark.parametrize("choices,reason", [
    ([], "invalid_response"),
    ([{"message": {"content": "partial"}}], "invalid_response"),
    ([{"finish_reason": "stop", "message": {"content": " "}}], "invalid_response"),
    ([{"finish_reason": "tool_calls", "message": {}}], "invalid_response"),
    ([{"finish_reason": "stop", "message": {"tool_calls": [WRITE]}}], "invalid_response"),
    ([{"finish_reason": "length", "message": {"tool_calls": [WRITE]}}], "model_truncated"),
    ([{"finish_reason": "length", "message": {"content": "partial"}}], "model_truncated"),
    ([{"finish_reason": "content_filter", "message": {"content": "partial"}}], "model_filtered"),
    ([{"finish_reason": "unknown", "message": {"content": "partial"}}], "invalid_response"),
])
def test_incomplete_reply_pauses_without_dispatch_and_resumes(tmp_path, choices, reason):
    trace = tmp_path / "events.jsonl"
    registry = build_registry(tmp_path, TraceLogger(trace), allow_write=True)
    store = SQLiteRunStore(tmp_path / "runs.db")
    client = FakeClient([_parse_openai_response({"choices": choices})])
    result = run_agent("inspect", registry, client=client, model="fixture", run_store=store,
                       retrieval_preflight=False)
    assert result.startswith("Error: " + reason)
    key = store.list_runs()[0]["id"]
    saved = store.load(key)
    assert saved["status"] == "paused" and saved["stop_reason"] == reason
    assert saved["messages"][-1]["role"] == "user"
    assert not store.calls(key) and not (tmp_path / "unexpected.py").exists()
    assert reason in trace.read_text(encoding="utf-8")
    client.messages.responses.append(_parse_openai_response({"choices": [
        {"finish_reason": "stop", "message": {"content": "done"}}]}))
    assert run_agent("", registry, client=client, model="fixture", run_store=store,
                     resume_run_id=key, retrieval_preflight=False) == "done"
    assert store.load(key)["status"] == "completed"


def reply(reason, **message):
    return _parse_openai_response({"choices": [{"finish_reason": reason, "message": message}]})


def test_guided_retry_discards_partial_write_and_charges_turn(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_VERIFICATION_GUIDANCE", "on")
    registry = build_registry(tmp_path, TraceLogger(tmp_path / "trace.jsonl"), allow_write=True)
    client = FakeClient([reply("length", tool_calls=[WRITE]), reply("stop", content="done")])
    result = run_agent("inspect", registry, client=client, model="fixture", max_turns=2,
                       retrieval_preflight=False)
    assert result == "done" and not (tmp_path / "unexpected.py").exists()
    assert "truncated and discarded" in client.messages.calls[1]["system"]
    assert "1 model request" in client.messages.calls[1]["system"]


def test_truncation_retry_bound_survives_resume(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_VERIFICATION_GUIDANCE", "on")
    registry = build_registry(tmp_path, TraceLogger(tmp_path / "trace.jsonl"), allow_write=True)
    store = SQLiteRunStore(tmp_path / "runs.db")
    client = FakeClient([reply("length", tool_calls=[WRITE]) for _ in range(3)])
    options = dict(client=client, model="fixture", max_turns=4, run_store=store,
                   retrieval_preflight=False)
    assert "model_truncated" in run_agent("inspect", registry, **options)
    key = store.list_runs()[0]["id"]
    assert len(client.messages.calls) == 2 and store.load(key)["truncation_retried"]
    assert "model_truncated" in run_agent("", registry, resume_run_id=key, **options)
    assert len(client.messages.calls) == 3 and not store.calls(key)


def test_truncation_does_not_bypass_usage_limit(tmp_path, monkeypatch):
    from harness.run_controls import RunControlConfig, RunControls

    monkeypatch.setenv("HARNESS_VERIFICATION_GUIDANCE", "on")
    registry = build_registry(tmp_path, TraceLogger(tmp_path / "trace.jsonl"), allow_write=True)
    registry.run_controls = RunControls(RunControlConfig(max_tokens=10), tmp_path)
    client = FakeClient([_parse_openai_response({
        "choices": [{"finish_reason": "length", "message": {"tool_calls": [WRITE]}}],
        "usage": {"prompt_tokens": 4, "completion_tokens": 6},
    })])
    result = run_agent("inspect", registry, client=client, model="fixture", retrieval_preflight=False)
    assert "token_budget" in result and len(client.messages.calls) == 1
    assert not (tmp_path / "unexpected.py").exists()


@pytest.mark.parametrize("finish", ["stop", "tool_calls", "length"])
def test_guided_final_report_after_edit_rejects_unexpected_dispatch(tmp_path, monkeypatch, finish):
    monkeypatch.setenv("HARNESS_VERIFICATION_GUIDANCE", "on")
    registry = build_registry(tmp_path, TraceLogger(tmp_path / "trace.jsonl"), allow_write=True)
    edit = {"id": "first", "function": {"name": "write_file",
            "arguments": '{"path":"source.py","content":"x=1"}'}}
    final = reply("stop", content="edited") if finish == "stop" else reply(finish, tool_calls=[WRITE])
    client = FakeClient([reply("tool_calls", tool_calls=[edit]), final])
    result = run_agent("edit", registry, client=client, model="fixture", max_turns=2,
                       run_store=SQLiteRunStore(tmp_path / "runs.db"), retrieval_preflight=False)
    assert client.messages.calls[0]["tools"] and not client.messages.calls[1]["tools"]
    assert (tmp_path / "source.py").exists() and not (tmp_path / "unexpected.py").exists()
    assert result == "edited" if finish == "stop" else result.startswith("Error:")
