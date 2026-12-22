"""Scenario Kit stage 1: what is typical for one industry (design-v3 section 12).

An archetype is a JSON file in ``catalog/scenarios/archetypes``. Every number in it says
where it comes from: a research card such as H1 or O3, or "assumption". Assumptions
shape made-up sample data only; they are never defaults for a real company (D16).
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from app.scenarios.base import Key, Name, Strict, Text

# One or more card ids, or "assumption"
SourceText = Annotated[
    str, StringConstraints(pattern=r"^(assumption|[A-Z][A-Za-z]*-?\d+(, [A-Z][A-Za-z]*-?\d+)*)$")
]


class Sourced(Strict):
    source: SourceText
    note: Text | None = None


class Number(Sourced):
    value: float = Field(gt=0)


class Range(Sourced):
    low: float = Field(ge=0)
    high: float

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.high < self.low:
            raise ValueError("the high end is below the low end")
        return self

    def holds(self, value: float) -> bool:
        return self.low <= value <= self.high


class Fact(Sourced):
    key: Key
    text: Text


class Demand(Strict):
    # How busy each month is compared with a slow summer month (1.0)
    season: dict[Literal[*(str(month) for month in range(1, 13))], Number]
    # How busy each weekday is, Monday first, compared with an average day (1.0)
    weekday: dict[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"], Number]
    orders_per_day: Range

    @model_validator(mode="after")
    def complete(self) -> Self:
        if len(self.season) != 12 or len(self.weekday) != 7:
            raise ValueError("demand needs all 12 months and all 7 weekdays")
        return self


class Supply(Strict):
    lead_days: Range
    # Weekday of the stock check, and how many days a restock should last
    stock_check: Fact
    cover_days: Number
    max_packaging_order: Number


class Payment(Strict):
    advance_percent: Range
    pay_later_days: Range
    payout_after_days: Range
    platform_fee_percent: Range
    held_payout_percent: Range
    held_payout_days: Range


class Archetype(Strict):
    key: Key
    version: int = Field(ge=1)
    name: Name
    template_key: Key
    offering: Literal["product", "service", "both"]
    value_chain: list[Key] = Field(min_length=2)
    team_size: Range
    sale_price_minor: Range
    demand: Demand
    supply: Supply
    payment: Payment
    # How long a customer waits for a late order before cancelling
    patience_days: Number
    common_problems: list[Fact] = Field(min_length=1)
