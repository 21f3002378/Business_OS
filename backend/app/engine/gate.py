"""The permission gate: the only way from a model's request to a tool.

A model can ask for anything by name. What it may use is decided here, from the
employee's specification and the company's packs, never by the model.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.core.errors import AppError
from app.core.task_kinds import TaskContext
from app.engine.gateway.types import ToolCall, ToolSpec
from app.engine.packs import enabled_packs
from app.engine.steps import record
from app.engine.tools.registry import Tool, get_tool


def allowed_tools(context: TaskContext) -> list[Tool]:
    packs = enabled_packs(context.company_id)
    tools = [get_tool(name) for name in context.spec.tools]
    return [tool for tool in tools if tool and (tool.pack is None or tool.pack in packs)]


def describe(tool: Tool) -> ToolSpec:
    """The tool as the model sees it."""
    schema = tool.arguments.model_json_schema()
    parameters = {
        "type": "object",
        "properties": {
            name: {key: value for key, value in part.items() if key != "title"}
            for name, part in schema.get("properties", {}).items()
        },
    }
    if schema.get("required"):
        parameters["required"] = schema["required"]
    return ToolSpec(tool.name, tool.description, parameters)


def use_tool(context: TaskContext, call: ToolCall) -> dict[str, Any]:
    """Run one tool call. A refusal or mistake comes back as ``{"error": ...}``, so the
    model can correct itself; only a fault in our own code stops the run."""
    with record(context, "tool", call.name, call.arguments) as step:
        tool = next((tool for tool in allowed_tools(context) if tool.name == call.name), None)
        if tool is None:
            step.error = "You may not use this tool."
        else:
            try:
                arguments = tool.arguments.model_validate(call.arguments)
                step.output = tool.run(context.company_id, arguments)
            except ValidationError as error:
                step.error = _what_is_wrong(error)
            except AppError as error:
                step.error = error.message
    return {"error": step.error} if step.error else step.output


def _what_is_wrong(error: ValidationError) -> str:
    parts = [
        f"{'.'.join(map(str, problem['loc'])) or 'arguments'}: {problem['msg']}"
        for problem in error.errors(include_url=False, include_input=False)
    ]
    return f"The arguments are not right. {'; '.join(parts)}."
