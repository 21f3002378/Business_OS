"""Which model answers for a tier, and what it costs. Read from ``catalog/models/*.json``.

Model names, addresses, thinking levels and prices live in that file only, so a model
that is retired or gets cheaper is an edit there, followed by ``check-models``.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_CEILING, Decimal
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from flask import current_app
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.local import LOCAL_PREFIX
from app.engine.catalog.employee_spec import Tier
from app.engine.gateway.types import Usage

# The adapters that know how to send a picture. Gemini and LM Studio never get one (S41-09)
PICTURE_ADAPTERS = ("claude", "fake")

# The record of each call keeps the provider's name, so it also tells which calls were free
Name = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Price(_Strict):
    """US dollars per million tokens, which is the same as millionths per token."""

    valid_from: date
    tokens_in: Decimal = Field(ge=0)
    tokens_out: Decimal = Field(ge=0)
    tokens_cached: Decimal | None = Field(default=None, ge=0)

    def cost_micros(self, usage: Usage) -> int:
        cached_price = self.tokens_in if self.tokens_cached is None else self.tokens_cached
        cost = (
            (usage.tokens_in - usage.tokens_cached) * self.tokens_in
            + usage.tokens_cached * cached_price
            + usage.tokens_out * self.tokens_out
        )
        return int(cost.to_integral_value(rounding=ROUND_CEILING))


def _is_near(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_private
    except ValueError:
        return False


class Link(_Strict):
    label: Name
    url: Annotated[str, StringConstraints(pattern=r"^https://", max_length=500)]


class Terms(_Strict):
    """What the owner of a real company reads before they agree to this service (decision D68).
    A new ``version`` asks everybody again."""

    version: int = Field(ge=1)
    # "Claude" and "Anthropic"
    service: Name
    company: Name
    # What the company behind the service promises, in simple words
    promises: list[Annotated[str, StringConstraints(min_length=1, max_length=300)]]
    links: list[Link]
    # What is sent besides text, each in one line (version 2: single pictures from videos).
    # Pictures of a real company go only after a yes to a text that has such a line (D166)
    also_sends: list[Annotated[str, StringConstraints(min_length=1, max_length=300)]] = Field(
        default_factory=list
    )
    # Filled in by the gateway
    provider: str = ""


class Provider(_Strict):
    adapter: Name
    url: str = ""
    # Where the day of the provider's free limit starts
    quota_timezone: str = "UTC"
    # Runs on our own computer or network: it is free, and no data leaves (decision D47)
    local: bool = False
    # One call may take this long; a task's own deadline can make it shorter
    call_seconds: int = Field(default=60, ge=5, le=540)
    terms: Terms | None = None
    # It may be sent pictures (S41-09). Only adapters that can send them may say so
    sees_pictures: bool = False

    @model_validator(mode="after")
    def check(self) -> Self:
        ZoneInfo(self.quota_timezone)
        if self.local and not _is_near(self.url):
            raise ValueError(f"{self.url!r} is not an address on our own computer or network")
        if self.sees_pictures and self.adapter not in PICTURE_ADAPTERS:
            raise ValueError(f"the adapter {self.adapter!r} cannot send pictures")
        return self


class Model(_Strict):
    provider: Name
    prices: list[Price] = Field(min_length=1)

    def price_on(self, day: date) -> Price:
        valid = [price for price in self.prices if price.valid_from <= day]
        # Before the first known price, the first one is the best guess
        return max(valid, key=lambda p: p.valid_from) if valid else self.prices[0]


class TierRoute(_Strict):
    model: Name
    thinking: str | None = None


Level = Literal["light", "normal", "strong"]
TIERS = ("fast", "standard", "reasoning")


class RoutesFile(_Strict):
    providers: dict[Name, Provider]
    models: dict[Name, Model]
    # In order of preference: the next one is used when the first cannot answer
    tiers: dict[Tier, list[TierRoute]]
    # How strong the AI of one employee is (D112). Without it no level is offered
    levels: dict[Level, dict[Tier, list[TierRoute]]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        for name, model in self.models.items():
            if model.provider not in self.providers:
                raise ValueError(f"model {name!r} has unknown provider {model.provider!r}")
        for key, provider in self.providers.items():
            if provider.local != key.startswith(LOCAL_PREFIX):
                raise ValueError(
                    f"provider {key!r}: the names of local providers, and only those, start with "
                    f"{LOCAL_PREFIX!r}"
                )
        for tier in ("fast", "standard", "reasoning"):
            if not self.tiers.get(tier):
                raise ValueError(f"tier {tier!r} has no model")
        for tier, routes in self.tiers.items():
            for route in routes:
                if route.model not in self.models:
                    raise ValueError(f"tier {tier!r} uses unknown model {route.model!r}")
        for level, tiers in self.levels.items():
            for tier in TIERS:
                if not tiers.get(tier):
                    raise ValueError(f"level {level!r}: tier {tier!r} has no model")
            for routes in tiers.values():
                for route in routes:
                    if route.model not in self.models:
                        raise ValueError(f"level {level!r} uses unknown model {route.model!r}")
        return self


class Route(_Strict):
    """One model, with everything needed to call it and to know its price."""

    provider_key: str
    provider: Provider
    model: str
    thinking: str | None
    prices: Model

    def cost_micros(self, usage: Usage, day: date) -> int:
        return self.prices.price_on(day).cost_micros(usage)


def load_routes(path: str | Path) -> RoutesFile:
    return RoutesFile.model_validate_json(Path(path).read_text(encoding="utf-8"))


_cached_routes = lru_cache(maxsize=4)(load_routes)


def levels_offered() -> list[Level]:
    """The levels the models file has; none: the owner has no choice."""
    data = _cached_routes(current_app.config["MODEL_ROUTES_FILE"])
    return [level for level in ("light", "normal", "strong") if level in data.levels]


def routes_for(tier: Tier, level: Level | None = None) -> list[Route]:
    """The models of a tier in order. A level of the employee picks its own order, when the
    file has one; else the order of the tier counts."""
    data = _cached_routes(current_app.config["MODEL_ROUTES_FILE"])
    entries = data.levels[level][tier] if level in data.levels else data.tiers[tier]
    routes = []
    for entry in entries:
        model = data.models[entry.model]
        routes.append(
            Route(
                provider_key=model.provider,
                provider=data.providers[model.provider],
                model=entry.model,
                thinking=entry.thinking,
                prices=model,
            )
        )
    return routes
