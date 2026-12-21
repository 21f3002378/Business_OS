"""LM Studio: a model on our own computer, over its OpenAI-compatible API (decision D47).

It costs nothing and nothing leaves the computer. The settings file
``catalog/models/lm_studio_routes.json`` switches it on (``MODEL_ROUTES_FILE``).
"""

from __future__ import annotations

import json
import re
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
    RateLimited,
    ToolCall,
    ToolResult,
    Transient,
    Usage,
    UserText,
)

# Some models write down what they think before the answer
_THOUGHTS = re.compile(r"^\s*<think>.*?</think>", re.DOTALL)
ANSWER_LIKE_THIS = (
    "When you need no more tools, answer with one JSON object and nothing else. It must fit this "
    "JSON schema:\n"
)


class LMStudioAdapter:
    def answer(self, request: ModelRequest, route: Route, *, seconds: float) -> ModelAnswer:
        try:
            with self._client(seconds) as client:
                response = client.post(
                    f"{route.provider.url}/chat/completions", json=build_body(request, route)
                )
            body = response.json() if response.content else {}
        except (httpx.HTTPError, ValueError) as error:
            # Also when LM Studio is closed: the task waits and is tried again
            raise Transient(type(error).__name__) from None
        if not isinstance(body, dict):
            raise Transient("the answer is not an object")
        if response.status_code != 200 or "error" in body:
            raise _error(response.status_code, body.get("error"))
        return read_answer(request, route, body)

    def _client(self, seconds: float) -> httpx.Client:
        if current_app.testing:
            raise InvalidRequest("tests never call a real model")
        return httpx.Client(timeout=httpx.Timeout(seconds, connect=min(seconds, 10)))


def build_body(request: ModelRequest, route: Route) -> dict[str, Any]:
    system = request.system
    body: dict[str, Any] = {
        "model": route.model,
        "max_tokens": request.max_output_tokens,
        "stream": False,
    }
    if request.tools:
        body["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in request.tools
        ]
    if request.output_schema and request.tools:
        # A forced schema would leave the model no way to ask for a tool
        schema = json.dumps(request.output_schema, ensure_ascii=False)
        system = f"{system}\n\n{ANSWER_LIKE_THIS}{schema}"
    elif request.output_schema:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "answer", "strict": True, "schema": request.output_schema},
        }
    messages = [_message(message, route) for message in request.messages]
    return body | {"messages": [{"role": "system", "content": system}, *messages]}


def _message(message: Any, route: Route) -> dict[str, Any]:
    if isinstance(message, UserText):
        return {"role": "user", "content": message.text}
    if isinstance(message, ModelTurn):
        if message.model == route.model:
            return message.raw
        said = [message.text] if message.text else []
        said += [f"You used {c.name}({json.dumps(c.arguments)})." for c in message.tool_calls]
        return {"role": "user", "content": "\n".join(said)}
    return _tool_result(message, route)


def _tool_result(message: ToolResult, route: Route) -> dict[str, Any]:
    text = json.dumps(message.output, ensure_ascii=False)
    if message.model != route.model:
        return {"role": "user", "content": f"Result of {message.call.name}: {text}"}
    return {"role": "tool", "tool_call_id": message.call.id, "content": text}


def read_answer(request: ModelRequest, route: Route, body: dict[str, Any]) -> ModelAnswer:
    used = body.get("usage") or {}
    usage = Usage(
        tokens_in=int(used.get("prompt_tokens") or 0),
        tokens_out=int(used.get("completion_tokens") or 0),
    )
    choice = next(iter(body.get("choices") or []), {})
    said = choice.get("message") or {}
    if choice.get("finish_reason") == "length":
        # It ran out of output tokens and stops in the middle
        raise Transient("the answer was cut off", usage=usage)

    calls = tuple(_call(entry, usage) for entry in said.get("tool_calls") or [])
    text = _THOUGHTS.sub("", said.get("content") or "").strip()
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
    raw = {"role": "assistant", "content": text or None}
    if calls:
        raw["tool_calls"] = said["tool_calls"]
    turn = ModelTurn(model=route.model, text=text or None, tool_calls=calls, raw=raw)
    return ModelAnswer(turn=turn, usage=usage, output=output)


def _call(entry: dict[str, Any], usage: Usage) -> ToolCall:
    function = entry.get("function") or {}
    try:
        arguments = json.loads(function.get("arguments") or "{}")
    except ValueError:
        arguments = None
    if not isinstance(arguments, dict):
        raise Transient("a tool call cannot be read", usage=usage)
    return ToolCall(entry.get("id") or "", function.get("name") or "", arguments)


def _error(status: int, error: Any) -> ModelError:
    code = str(error.get("code") or "") if isinstance(error, dict) else ""
    message = error.get("message") if isinstance(error, dict) else error
    detail = f"{status} {code}: {message or 'no message'}"[:400]
    if status == 404 or code == "model_not_found":
        return ModelGone(detail)
    if status == 429:
        return RateLimited(detail)
    if 400 <= status < 500 and status != 408:
        return InvalidRequest(detail)
    return Transient(detail)
