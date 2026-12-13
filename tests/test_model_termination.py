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
