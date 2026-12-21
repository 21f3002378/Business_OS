"""Tools: typed functions an AI employee may use (design-v3 section 5).

A tool calls services, like a route does. It gets the company from the running task and
never from the model, so it cannot look at another company's records.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.core.history import Actor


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


@dataclass(frozen=True)
class ItemQuantity:
    key: str
    name: str
    quantity: Decimal
    unit: str


@dataclass(frozen=True)
class Impact:
    """What an action would do, for the owner's rules and limits."""

    amount_minor: int | None = None
    quantities: tuple[ItemQuantity, ...] = ()


@dataclass(frozen=True)
class Action:
    """A tool that changes something. A model never sees or calls it.

    The code behind a piece of work proposes it with exact arguments; the owner's rules,
    and usually the owner, decide (services/approvals.py).
    """

    name: str
    # What the owner reads on the employee's profile, for example "Order supplies"
    allows: str
    arguments: type[BaseModel]
    # Changes nothing. Raises AppError when the arguments do not fit today's records
    impact: Callable[[uuid.UUID, Any], Impact]
    # Does it. The outcome has a "headline" for the owner
    carry_out: Callable[[uuid.UUID, Any, Actor], dict[str, Any]]
    pack: str | None = None
    # What the owner reads next to the rule for it, for example "Order supplies"
    label: str = ""
    # It costs money, so the owner can set a limit in the company's currency
    costs_money: bool = False
    # Whatever the rules say, the owner is asked, for example before hiring (decision D49)
    always_ask: bool = False


_tools: dict[str, Tool] = {}
_actions: dict[str, Action] = {}


def register_tools(*tools: Tool) -> None:
    for tool in tools:
        _tools[tool.name] = tool


def register_actions(*actions: Action) -> None:
    for action in actions:
        _actions[action.name] = action


def get_action(name: str) -> Action | None:
    return _actions.get(name)


def registered_actions() -> list[Action]:
    return list(_actions.values())


def get_tool(name: str) -> Tool | None:
    return _tools.get(name)
