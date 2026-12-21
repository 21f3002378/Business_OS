"""Google Gemini over its Interactions API (decision D31).

``store`` is false, so Google keeps no conversation and we send all of it every time.
It is one plain HTTP call without Google's SDK: the SDK repeats failed calls by itself,
and those would escape our limits.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
from flask import current_app

from app.engine.gateway.routes import Route
from app.engine.gateway.types import (
    InvalidRequest,
    ModelAnswer,
    ModelError,
    ModelGone,
    ModelRequest,
    ModelTurn,
    QuotaUsedUp,
    RateLimited,
    Refused,
    ToolCall,
    ToolResult,
    Transient,
    Usage,
    UserText,
)

KEY_SETTING = "GEMINI_API_KEY"

# Google's error codes: https://aistudio.google.com/docs/interactions-overview (2026-12-13)
REFUSED = {
    "safety",
    "recitation",
    "language",
    "prohibited_content",
    "spii",
    "blocklist",
    "content_blocked",
}
# The model wrote a tool call that cannot be used; another try or model may do better
CONFUSED = {
    "malformed_function_call",
    "malformed_tool_call",
    "unexpected_tool_call",
    "too_many_tool_calls",
    "missing_thought_signature",
}


class GeminiAdapter:
    def answer(self, request: ModelRequest, route: Route, *, seconds: float) -> ModelAnswer:
        key = current_app.config[KEY_SETTING]
        if not key:
            raise InvalidRequest(f"{KEY_SETTING} is not set")
        try:
            with self._client(seconds) as client:
                response = client.post(
                    f"{route.provider.url}/interactions",
                    headers={"x-goog-api-key": key},
                    json=build_body(request, route),
                )
            body = response.json() if response.content else {}
        except (httpx.HTTPError, ValueError) as error:
            # "from None": the original error holds the request, and with it the key
            raise Transient(type(error).__name__) from None
        if not isinstance(body, dict):
            raise Transient("the answer is not an object")
        if response.status_code != 200 or "error" in body:
            raise _error(response.status_code, body.get("error"), key)
        return read_answer(request, route, body)

    def _client(self, seconds: float) -> httpx.Client:
        return httpx.Client(timeout=httpx.Timeout(seconds, connect=min(seconds, 10)))


def build_body(request: ModelRequest, route: Route) -> dict[str, Any]:
    config: dict[str, Any] = {"max_output_tokens": request.max_output_tokens}
    if route.thinking:
        config["thinking_level"] = route.thinking
    body: dict[str, Any] = {
        "model": route.model,
        "store": False,
        "system_instruction": request.system,
        "generation_config": config,
        "input": [step for message in request.messages for step in _steps(message, route)],
    }
    if request.tools:
        body["tools"] = [
            {
                "type": "function",
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
            for tool in request.tools
        ]
    if request.output_schema:
        body["response_format"] = {
            "type": "text",
            "mime_type": "application/json",
            "schema": request.output_schema,
        }
    return body


def _steps(message: Any, route: Route) -> list[dict[str, Any]]:
    if isinstance(message, UserText):
        return [{"type": "user_input", "content": message.text}]
    if isinstance(message, ModelTurn):
        if message.model == route.model:
            return message.raw
        # Another model's steps are signed for that model only, so they are told as text
        said = [message.text] if message.text else []
        said += [f"You used {c.name}({json.dumps(c.arguments)})." for c in message.tool_calls]
        return [{"type": "user_input", "content": "\n".join(said)}]
    return _tool_result(message, route)


def _tool_result(message: ToolResult, route: Route) -> list[dict[str, Any]]:
    text = json.dumps(message.output, ensure_ascii=False)
    if message.model != route.model:
        return [{"type": "user_input", "content": f"Result of {message.call.name}: {text}"}]
    return [
        {
            "type": "function_result",
            "name": message.call.name,
            "call_id": message.call.id,
            "result": [{"type": "text", "text": text}],
        }
    ]


def read_answer(request: ModelRequest, route: Route, body: dict[str, Any]) -> ModelAnswer:
    usage = _usage(body.get("usage") or {})
    steps = body.get("steps") or []
    status = body.get("status")
    if status not in ("completed", "requires_action"):
        # "incomplete": it ran out of output tokens and stops in the middle
        raise Transient(f"the answer ended as {status!r}", usage=usage)

    calls = tuple(
        ToolCall(step.get("id", ""), step.get("name", ""), step.get("arguments") or {})
        for step in steps
        if step.get("type") == "function_call"
    )
    text = "".join(
        part.get("text") or ""
        for step in steps
        if step.get("type") == "model_output"
        for part in step.get("content") or []
    )
    if not calls and not text:
        raise Transient("the answer is empty", usage=usage)

    output = None
    if request.output_schema and not calls:
        try:
            output = json.loads(text)
        except ValueError:
            raise Transient("the answer is not JSON", usage=usage) from None
        if not isinstance(output, dict):
            raise Transient("the answer is not a JSON object", usage=usage)
    turn = ModelTurn(model=route.model, text=text or None, tool_calls=calls, raw=steps)
    return ModelAnswer(turn=turn, usage=usage, output=output)


def _usage(usage: dict[str, Any]) -> Usage:
    def count(name: str) -> int:
        return int(usage.get(name) or 0)

    return Usage(
        tokens_in=count("total_input_tokens"),
        tokens_cached=count("total_cached_tokens"),
        # Google charges thinking as output
        tokens_out=count("total_output_tokens") + count("total_thought_tokens"),
    )


def _error(status: int, error: Any, key: str) -> ModelError:
    error = error if isinstance(error, dict) else {}
    code = str(error.get("code") or "").lower()
    detail = f"{status} {code}: {error.get('message') or 'no message'}".replace(key, "[key]")[:400]
    if code in REFUSED:
        return Refused(detail)
    # The free tier's daily limit comes as an ordinary 429; only its text says "per day"
    if code == "quota_exceeded" or (status == 429 and "per day" in detail):
        return QuotaUsedUp(detail)
    if code in CONFUSED:
        return Transient(detail)
    if status == 429:
        return RateLimited(detail)
    if status == 404:
        return ModelGone(detail)
    if 400 <= status < 500 and status != 408:
        return InvalidRequest(detail)
    return Transient(detail)
