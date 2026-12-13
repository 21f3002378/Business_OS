"""Tools: typed functions an AI employee may use (design-v3 section 5).

A tool calls services, like a route does. It gets the company from the running task and
never from the model, so it cannot look at another company's records.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class Tool:
    name: str
    # What the model reads
    description: str
    # What the owner reads, for example "Looked up what has to be reordered"
    label: str
    # What the owner reads on the employee's profile, for example "See what is low"
    allows: str
    run: Callable[[uuid.UUID, Any], dict[str, Any]]
    # The pack a company must use; None for tools of the core
    pack: str | None = None
    arguments: type[BaseModel] = NoArguments


_tools: dict[str, Tool] = {}


def register_tools(*tools: Tool) -> None:
    for tool in tools:
        _tools[tool.name] = tool


def get_tool(name: str) -> Tool | None:
    return _tools.get(name)
