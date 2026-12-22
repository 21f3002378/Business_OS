"""Anthropic's Claude over its Messages API (decision D55).

This uses Anthropic's own library, with its repeated tries switched off: a call that it
repeats by itself would escape our limits.
"""

from __future__ import annotations

import base64
import json
from typing import Any

import anthropic
from anthropic.types import Message as ClaudeMessage
from flask import current_app

from app.engine.gateway.routes import Route
from app.engine.gateway.types import (
    InvalidRequest,
    Message,
    ModelAnswer,
    ModelError,
    ModelGone,
    ModelRequest,
    ModelTurn,
    Picture,
    RateLimited,
    Refused,
    ToolCall,
    ToolResult,
    Transient,
    Usage,
    UserPictures,
    UserText,
)

KEY_SETTING = "CLAUDE_API_KEY"


class ClaudeAdapter:
    def answer(self, request: ModelRequest, route: Route, *, seconds: float) -> ModelAnswer:
        key = current_app.config[KEY_SETTING]
        if not key:
            raise InvalidRequest(f"{KEY_SETTING} is not set")
        try:
            with self._client(key, route.provider.url, seconds) as client:
                message = client.messages.create(**build_body(request, route))
        # "from None": the original error holds the request, and with it the key
        except anthropic.APIStatusError as error:
            raise _error(error, key) from None
        except (anthropic.APIError, json.JSONDecodeError) as error:
            raise Transient(type(error).__name__) from None
        if not isinstance(message, ClaudeMessage):
            raise Transient("the answer is not a message")
        return read_answer(request, route, message)

    def _client(self, key: str, url: str, seconds: float) -> anthropic.Anthropic:
        return anthropic.Anthropic(api_key=key, base_url=url, timeout=seconds, max_retries=0)


def build_body(request: ModelRequest, route: Route) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": route.model,
        "max_tokens": request.max_output_tokens,
        "system": request.system,
        "messages": _messages(request.messages, route),
    }
    output: dict[str, Any] = {}
    if route.thinking:
        # Claude decides itself when to think; "effort" says how much it may spend
        output["effort"] = route.thinking
    if request.output_schema:
        # Claude cannot force every rule of a schema. The library writes the others into the
        # descriptions, and our own check of the answer follows anyway
        schema = anthropic.transform_schema(request.output_schema)
        output["format"] = {"type": "json_schema", "schema": schema}
    if output:
        body["output_config"] = output
    if request.tools:
        body["tools"] = [
            {"name": tool.name, "description": tool.description, "input_schema": tool.parameters}
            for tool in request.tools
        ]
    return body


def _messages(messages: tuple[Message, ...], route: Route) -> list[dict[str, Any]]:
    """Everything between two answers is one message: Claude wants all results together."""
    found: list[dict[str, Any]] = []
    for message in messages:
        role, blocks = _blocks(message, route)
        if found and found[-1]["role"] == role == "user":
            found[-1]["content"] += blocks
        else:
            found.append({"role": role, "content": blocks})
    return found


def _blocks(message: Message, route: Route) -> tuple[str, list[dict[str, Any]]]:
    if isinstance(message, UserText):
        return "user", [_text(message.text)]
    if isinstance(message, UserPictures):
        # The text first, then each picture after its label ("C1:"). The picture is turned into
        # base64 only here, for this one request; it is never kept
        blocks = [_text(message.text)]
        for picture in message.pictures:
            blocks += [_text(f"{picture.label}:"), _image(picture)]
        return "user", blocks
    if isinstance(message, ModelTurn):
        if message.model == route.model:
            # With its thinking, which is signed and must not change
            return "assistant", message.raw
        said = [message.text] if message.text else []
        said += [f"You used {c.name}({json.dumps(c.arguments)})." for c in message.tool_calls]
        return "user", [_text("\n".join(said))]
    return "user", [_tool_result(message, route)]


def _text(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def _image(picture: Picture) -> dict[str, Any]:
    data = base64.b64encode(picture.data).decode("ascii")
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": picture.media_type, "data": data},
    }


def _tool_result(message: ToolResult, route: Route) -> dict[str, Any]:
    text = json.dumps(message.output, ensure_ascii=False)
    if message.model != route.model:
        return _text(f"Result of {message.call.name}: {text}")
    return {"type": "tool_result", "tool_use_id": message.call.id, "content": text}


def read_answer(request: ModelRequest, route: Route, message: ClaudeMessage) -> ModelAnswer:
    usage = _usage(message)
    if message.stop_reason == "refusal":
        raise Refused("the model declined", usage=usage)
    if message.stop_reason not in ("end_turn", "tool_use"):
        # "max_tokens": it ran out of output tokens and stops in the middle
        raise Transient(f"the answer ended as {message.stop_reason!r}", usage=usage)

    calls = tuple(
        ToolCall(block.id, block.name, dict(block.input))
        for block in message.content
        if block.type == "tool_use"
    )
    text = "".join(block.text for block in message.content if block.type == "text")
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
    raw = [block.to_dict() for block in message.content]
    turn = ModelTurn(model=route.model, text=text or None, tool_calls=calls, raw=raw)
    return ModelAnswer(turn=turn, usage=usage, output=output)


def _usage(message: ClaudeMessage) -> Usage:
    used = message.usage
    cached = used.cache_read_input_tokens or 0
    return Usage(
        # Claude counts what it had cached separately
        tokens_in=used.input_tokens + (used.cache_creation_input_tokens or 0) + cached,
        tokens_cached=cached,
        # Includes thinking
        tokens_out=used.output_tokens,
    )


def _error(error: anthropic.APIStatusError, key: str) -> ModelError:
    status = error.status_code
    detail = f"{status}: {error.message}".replace(key, "[key]")[:400]
    if status == 429:
        return RateLimited(detail)
    if status == 404:
        return ModelGone(detail)
    if 400 <= status < 500 and status != 408:
        return InvalidRequest(detail)
    return Transient(detail)
