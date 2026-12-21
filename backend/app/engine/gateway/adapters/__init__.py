"""One adapter per provider. The routes file names them; only this module knows them all."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from app.engine.gateway.adapters.claude import ClaudeAdapter
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.adapters.gemini import GeminiAdapter
from app.engine.gateway.adapters.lm_studio import LMStudioAdapter
from app.engine.gateway.routes import Route
from app.engine.gateway.types import InvalidRequest, ModelAnswer, ModelRequest


class Adapter(Protocol):
    def answer(self, request: ModelRequest, route: Route, *, seconds: float) -> ModelAnswer:
        """One call, one try. Raises a ``ModelError``; never repeats the call by itself."""
        ...


_adapters: dict[str, Callable[[], Adapter]] = {
    "gemini": GeminiAdapter,
    "claude": ClaudeAdapter,
    "lm_studio": LMStudioAdapter,
    "fake": FakeAdapter,
}


def get_adapter(key: str) -> Adapter:
    if key not in _adapters:
        raise InvalidRequest(f"the routes file names an unknown adapter {key!r}")
    return _adapters[key]()
