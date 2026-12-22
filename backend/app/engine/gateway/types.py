"""What the runtime and the model providers say to each other (design-v3 section 7).

Nothing here belongs to one provider. An adapter turns a ``ModelRequest`` into its
provider's format and the answer back into a ``ModelAnswer`` or a ``ModelError``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.engine.catalog.employee_spec import Tier


@dataclass(frozen=True)
class ToolSpec:
    """A tool the model may ask for. ``parameters`` is a JSON schema."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class UserText:
    text: str


@dataclass(frozen=True)
class Picture:
    """One small picture for a model, shown after its label ("C1:"). The bytes live only in
    memory: they never go into a step, a task or a log (S41-09)."""

    label: str
    # "image/jpeg" or "image/png"
    media_type: str
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class UserPictures:
    """A question with pictures. Only a service that can see pictures gets it (the gateway)."""

    text: str
    pictures: tuple[Picture, ...]

    @property
    def labels(self) -> list[str]:
        return [each.label for each in self.pictures]


@dataclass(frozen=True)
class ModelTurn:
    """An earlier answer of a model. ``raw`` goes back unchanged, but only to that model."""

    model: str
    text: str | None
    tool_calls: tuple[ToolCall, ...]
    raw: Any = field(repr=False, default=None)


@dataclass(frozen=True)
class ToolResult:
    # The model that asked for it
    model: str
    call: ToolCall
    output: dict[str, Any]


Message = UserText | UserPictures | ModelTurn | ToolResult


@dataclass(frozen=True)
class ModelRequest:
    tier: Tier
    system: str
    messages: tuple[Message, ...]
    tools: tuple[ToolSpec, ...] = ()
    # JSON schema of the final answer; None asks for plain text
    output_schema: dict[str, Any] | None = None
    # Includes the tokens a model spends on thinking
    max_output_tokens: int = 4096


@dataclass(frozen=True)
class Usage:
    tokens_in: int = 0
    # Part of tokens_in that the provider had cached and charges less for
    tokens_cached: int = 0
    # Includes what the model spent on thinking
    tokens_out: int = 0


@dataclass(frozen=True)
class ModelAnswer:
    """Either tool calls, or the final text with ``output`` parsed when a schema was given."""

    turn: ModelTurn
    usage: Usage
    output: dict[str, Any] | None = None
    provider: str = ""
    cost_micros: int = 0
    latency_ms: int = 0


class ModelError(Exception):
    """A call that gave no answer.

    ``reason`` is plain language for the owner. ``detail`` is for developers, never holds
    the key, and is kept with the step. ``try_next`` says whether another model may manage.
    """

    reason = "The AI service could not answer."
    try_next = False

    def __init__(self, detail: str = "", *, usage: Usage | None = None) -> None:
        self.detail = detail
        # Some failed answers still cost something
        self.usage = usage
        super().__init__(detail or self.reason)


class RateLimited(ModelError):
    reason = "The AI service is getting too many requests."
    try_next = True


class Transient(ModelError):
    """Busy, unreachable, too slow, or an answer that makes no sense."""

    reason = "The AI service is busy or not reachable."
    try_next = True


class QuotaUsedUp(ModelError):
    """The provider's own limit for the day. Trying again before it resets is pointless."""

    reason = "The AI service's free limit for today is used up."
    try_next = True


class ModelGone(ModelError):
    """The provider does not know this model (any more)."""

    reason = "The AI model in our settings is no longer available."
    try_next = True


class InvalidRequest(ModelError):
    """Our request, key or settings are wrong. Sending it again changes nothing."""

    reason = "The AI service did not accept our request. The settings need a look."


class Refused(ModelError):
    reason = "The AI model declined to answer this."


class NotAllowed(ModelError):
    """Our own rule says this may not be sent."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)
