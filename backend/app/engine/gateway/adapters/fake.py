"""A stand-in for a model: no network, no cost, always the same answer.

Tests script it; CI runs the real worker with it. By itself it asks once for every tool
that needs no arguments, and then fills in the answer's schema. It is used only when the
routes file says so (``MODEL_ROUTES_FILE``), and its name is kept with every step.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, ClassVar

from app.engine.gateway.routes import Route
from app.engine.gateway.types import (
    ModelAnswer,
    ModelRequest,
    ModelTurn,
    ToolCall,
    ToolResult,
    Usage,
)

FILLER = "Made-up answer of the test model."

# What a script returns: the answer itself, text, or tool calls as (name, arguments)
Scripted = dict[str, Any] | str | list[tuple[str, dict[str, Any]]]


class FakeAdapter:
    script: ClassVar[Callable[[ModelRequest, Route], Scripted] | None] = None

    def answer(self, request: ModelRequest, route: Route, *, seconds: float) -> ModelAnswer:
        script = type(self).script or _default
        said = script(request, route)
        calls: tuple[ToolCall, ...] = ()
        text = output = None
        if isinstance(said, list):
            number = len(request.messages)
            calls = tuple(
                ToolCall(f"call-{number}-{index}", name, arguments)
                for index, (name, arguments) in enumerate(said)
            )
        elif isinstance(said, dict):
            output, text = said, json.dumps(said)
        else:
            text = said
        return ModelAnswer(
            turn=ModelTurn(model=route.model, text=text, tool_calls=calls, raw={"said": said}),
            usage=Usage(tokens_in=100 * len(request.messages), tokens_out=50),
            output=output,
        )


def _default(request: ModelRequest, route: Route) -> Scripted:
    seen = {message.call.name for message in request.messages if isinstance(message, ToolResult)}
    wanted = [
        (tool.name, {})
        for tool in request.tools
        if tool.name not in seen and not tool.parameters.get("required")
    ]
    if wanted:
        return wanted
    return fill(request.output_schema) if request.output_schema else FILLER


def fill(schema: dict[str, Any]) -> Any:
    """The simplest value that fits a schema; a list gets one entry per allowed name."""
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object":
        return {name: fill(part) for name, part in schema.get("properties", {}).items()}
    if kind == "array":
        return _fill_list(schema["items"])
    return {"string": FILLER, "integer": 0, "number": 0, "boolean": False}.get(kind)


def _fill_list(item: dict[str, Any]) -> list[Any]:
    if "enum" in item:
        return list(item["enum"])
    for name, part in item.get("properties", {}).items():
        if len(part.get("enum", ())) > 0:
            return [fill(item) | {name: value} for value in part["enum"]]
    return [fill(item)]
