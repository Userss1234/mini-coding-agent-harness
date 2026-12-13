from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from urllib import request


@dataclass
class ModelClientConfig:
    provider: str
    default_model: str


class OpenAICompatibleClient:
    """Adapter that exposes an Anthropic-like messages.create API."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        *,
        timeout: int = 60,
        transport: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ):
        self.messages = OpenAICompatibleMessages(api_key, base_url, timeout, transport)


class OpenAICompatibleMessages:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout: int,
        transport: Callable[[dict[str, Any]], dict[str, Any]] | None,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport or self._http_post

    def create(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
    ) -> Any:
        payload = {
            "model": model,
            "messages": _convert_messages(system, messages),
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = [_convert_tool_schema(tool) for tool in tools]
            payload["tool_choice"] = "auto"
        data = self.transport(payload)
        return _parse_openai_response(data)

    def _http_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with request.urlopen(req, timeout=self.timeout) as response:  # nosec B310
            return json.loads(response.read().decode("utf-8"))


def create_default_model_client(anthropic_cls: Any | None = None) -> tuple[Any, ModelClientConfig]:
    provider = os.getenv("MODEL_PROVIDER", "").strip().lower()
    if provider in {"deepseek", "openai-compatible", "openai"} or (
        not provider and os.getenv("DEEPSEEK_API_KEY")
    ):
        api_key = _required_env("DEEPSEEK_API_KEY")
        base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        model = os.getenv("DEEPSEEK_MODEL") or os.getenv("MODEL_ID") or "deepseek-chat"
        return (
            OpenAICompatibleClient(api_key=api_key, base_url=base_url),
            ModelClientConfig(provider="deepseek", default_model=model),
        )

    if anthropic_cls is None:
        raise RuntimeError("anthropic package is not installed.")
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")
    if os.getenv("ANTHROPIC_BASE_URL"):
        os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)
    model = os.getenv("MODEL_ID", "claude-3-5-sonnet-latest")
    return (
        anthropic_cls(base_url=os.getenv("ANTHROPIC_BASE_URL")),
        ModelClientConfig(provider="anthropic", default_model=model),
    )


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set.")
    return value


def _convert_tool_schema(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
        },
    }


def _convert_messages(system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for item in messages:
        role = item.get("role")
        content = item.get("content")
        if role == "assistant" and isinstance(content, list):
            converted.append(_convert_assistant_blocks(content))
            continue
        if role == "user" and isinstance(content, list):
            converted.extend(_convert_tool_result_blocks(content))
            continue
        converted.append({"role": role, "content": str(content)})
    return converted


def _convert_assistant_blocks(blocks: list[Any]) -> dict[str, Any]:
    text_parts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    for block in blocks:
        get = block.get if isinstance(block, dict) else lambda key, default=None: getattr(block, key, default)
        block_type = get("type")
        if block_type == "text":
            text_parts.append(str(get("text", "")))
        elif block_type == "tool_use":
            tool_calls.append({
                "id": get("id", ""),
                "type": "function",
                "function": {
                    "name": get("name", ""),
                    "arguments": json.dumps(get("input", {})),
                },
            })
    message: dict[str, Any] = {
        "role": "assistant",
        "content": "\n".join(part for part in text_parts if part).strip() or None,
    }
    if tool_calls:
        message["tool_calls"] = tool_calls
    return message


def _convert_tool_result_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for block in blocks:
        if block.get("type") != "tool_result":
            continue
        converted.append({
            "role": "tool",
            "tool_call_id": block.get("tool_use_id", ""),
            "content": str(block.get("content", "")),
        })
    return converted


def _parse_openai_response(data: dict[str, Any]) -> Any:
    choices = data.get("choices") if isinstance(data, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    message = choice.get("message")
    message = message if isinstance(message, dict) else {}
    finish = choice.get("finish_reason")
    calls = message.get("tool_calls")
    if calls is None:
        calls = []
    text = message.get("content")
    reason = "invalid_response"
    if finish == "length":
        reason = "max_tokens"
    elif finish == "content_filter" or message.get("refusal"):
        reason = "content_filter"
    elif isinstance(calls, list) and not message.get("function_call"):
        if finish == "stop" and not calls and isinstance(text, str) and text.strip():
            reason = "end_turn"
        elif finish == "tool_calls" and calls and all(
            isinstance(call, dict) and isinstance(call.get("function"), dict)
            and call.get("type", "function") == "function"
            and isinstance(call["function"].get("name"), str) and call["function"]["name"].strip()
            and "arguments" in call["function"] for call in calls
        ):
            reason = "tool_use"
    content_blocks = []
    if isinstance(text, str) and text and reason in ("end_turn", "tool_use"):
        content_blocks.append(SimpleNamespace(type="text", text=text))
    for tool_call in calls if reason == "tool_use" else []:
        function = tool_call.get("function") or {}
        raw_arguments = function.get("arguments", "{}")
        try:
            arguments = json.loads(raw_arguments)
        except (json.JSONDecodeError, TypeError):
            arguments = raw_arguments
        content_blocks.append(SimpleNamespace(
            type="tool_use",
            id=tool_call.get("id", ""),
            name=function.get("name", ""),
            input=arguments,
        ))
    usage = data.get("usage") if isinstance(data, dict) else None
    usage = usage if isinstance(usage, dict) else {}
    complete_usage = all(type(usage.get(key)) is int and usage[key] >= 0
                         for key in ("prompt_tokens", "completion_tokens"))
    return SimpleNamespace(
        stop_reason=reason,
        content=content_blocks,
        usage=(SimpleNamespace(input_tokens=usage["prompt_tokens"],
                               output_tokens=usage["completion_tokens"]) if complete_usage else None),
    )
