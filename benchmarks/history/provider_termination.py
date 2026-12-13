import pytest

from harness.model_clients import _parse_openai_response

CALL = {"id": "c1", "type": "function", "function": {"name": "read", "arguments": "{}"}}


@pytest.mark.parametrize("choices,expected", [
    ([], "invalid_response"),
    ([{"message": {"content": "unfinished"}}], "invalid_response"),
    ([{"finish_reason": "length", "message": {"tool_calls": [CALL]}}], "max_tokens"),
    ([{"finish_reason": "content_filter", "message": {}}], "content_filter"),
    ([{"finish_reason": "stop", "message": {"content": "done"}}], "end_turn"),
    ([{"finish_reason": "tool_calls", "message": {"tool_calls": [CALL]}}], "tool_use"),
])
def test_termination(choices, expected):
    response = _parse_openai_response({"choices": choices})
    assert response.stop_reason == expected
    assert bool([block for block in response.content if block.type == "tool_use"]) == (expected == "tool_use")
