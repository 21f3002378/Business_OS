"""Scenario Kit stage 2: one made-up business, as ground truth (design-v3 section 12).

For now each spec is a reviewed JSON file (decision D21). Later a model writes it, and
its answer must pass exactly the same schema and the same ``problems_with`` checks.

``description`` is what the owner might say; ``expectations`` is what a good company
for this business must contain. The Company Builder (sprint 6) sees only the first and
is scored against the second.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from app.core.quantities import line_total_minor
from app.packs.inventory.units import UNITS, to_item_unit
from app.scenarios.archetype import Archetype, Range
from app.scenarios.base import Key, Name, ScenarioError, Strict, Text, read_file

Amount = Annotated[int, Field(gt=0)]
Days = Annotated[int, Field(ge=1, le=365)]
# Exact decimals as text, never floats
QuantityText = Annotated[str, StringConstraints(pattern=r"^\d{1,9}(\.\d{1,6})?$")]
Email = Annotated[str, StringConstraints(pattern=r"^[a-z0-9.]+@([a-z0-9-]+\.)*example\.com$")]
UnitName = Literal[tuple(UNITS)]


class Person(Strict):
    name: Name
    job: Name


class RecipePart(Strict):
    material: Key
    quantity: QuantityText
    unit: UnitName


class Product(Strict):
    key: Key
    name: Name
    sale_price_minor: Amount
    # How often it is chosen, compared with the other products
    popularity: int = Field(ge=1, le=100)
    # Finished pieces kept ready, and how many are made in one go
    keep_ready: int = Field(ge=0, le=1000)
    batch_size: int = Field(ge=1, le=500)
    opening_stock: int = Field(ge=0)
    recipe: list[RecipePart] = Field(min_length=1)
    # "About this product" of the Posts page (S46-13): one short line the texts may use
    about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class Material(Strict):
    key: Key
    name: Name
    unit: UnitName
    reorder_days: Days
    # Also reorder at this amount, whatever the recent use
    reorder_at: QuantityText
    opening_stock: QuantityText
    is_packaging: bool = False


class SupplierOffer(Strict):
    material: Key
    price_minor: Amount
    min_quantity: QuantityText


class Supplier(Strict):
    key: Key
    name: Name
    email: Email
    lead_days: Days
    pay_after_days: int = Field(ge=0, le=90)
    is_backup: bool = False
    offers: list[SupplierOffer] = Field(min_length=1)


class Marketplace(Strict):
    key: Key
    name: Name
    email: Email
    fee_percent: int = Field(ge=0, le=100)
    payout_every_days: Days
    payout_after_days: Days


class Customer(Strict):
    key: Key
    name: Name
    email: Email
    # "whatsapp", "weekend_market", or a marketplace's key
    channel: Key
    # How often this customer orders, compared with the others
    frequency: int = Field(ge=1, le=100)
    pieces: tuple[int, int]
    pays: Literal["before", "half_before", "on_delivery", "later", "marketplace"]
    pay_later_days: Days | None = None
    is_regular: bool = False
    credit_limit_minor: Amount | None = None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (self.pays == "later") != (self.pay_later_days is not None):
            raise ValueError(f"{self.key}: pay_later_days goes with pays = later")
        if not 1 <= self.pieces[0] <= self.pieces[1]:
            raise ValueError(f"{self.key}: pieces must be [smallest, largest]")
        return self


class MonthlyCost(Strict):
    category: Literal["wages", "rent", "utilities", "marketing", "other"]
    description: Name
    amount_minor: Amount
    day: int = Field(ge=1, le=28)


class _Incident(Strict):
    """Something that happens ``days_before_end``; skipped when the run is shorter."""

    days_before_end: int = Field(ge=0, le=364)


class PriceJump(_Incident):
    kind: Literal["price_jump"]
    supplier: Key
    material: Key
    percent: int = Field(ge=1, le=500)


class SupplierPaused(_Incident):
    kind: Literal["supplier_paused"]
    supplier: Key
    for_days: Days


class PayoutHeld(_Incident):
    kind: Literal["payout_held"]
    marketplace: Key
    percent: int = Field(ge=1, le=100)
    for_days: Days


class HalfPayment(_Incident):
    """A customer pays half, keeps the rest back, and orders again."""

    kind: Literal["half_payment"]
    customer: Key
    product: Key
    pieces: int = Field(ge=1)
    again_after_days: Days


class AdvanceOrder(_Incident):
    """A large made-to-order job, paid in advance and delivered later."""

    kind: Literal["advance_order"]
    customer: Key
    product: Key
    pieces: int = Field(ge=1)
    advance_percent: int = Field(ge=1, le=100)
    deliver_after_days: Days


class MissedRestock(_Incident):
    """The owner forgets to reorder one material from then on."""

    kind: Literal["missed_restock"]
    material: Key


Incident = Annotated[
    PriceJump | SupplierPaused | PayoutHeld | HalfPayment | AdvanceOrder | MissedRestock,
    Field(discriminator="kind"),
]


class Expectations(Strict):
    must_exist: list[Key] = Field(min_length=1)
    must_not_exist: list[Key] = Field(min_length=1)


class SocialSettings(Strict):
    """The settings of the Posts page, as the owner would save them (S46-13); the social pack
    checks the values. ``goal_product`` is the key of the product the goal is about."""

    about: Text | None = None
    settings: dict[str, object]
    goal_product: Key | None = None


class ScenarioSpec(Strict):
    key: Key
    version: int = Field(ge=1)
    archetype: Key
    seed_line: Text
    company_name: Name
    description: Text
    # What is drawn on the counters of the office of this sample (D138)
    office_goods: str | None = None
    team: list[Person] = Field(min_length=1)
    opening_cash_minor: Amount
    orders_per_day: float = Field(gt=0)
    pieces_made_per_day: int = Field(ge=1)
    materials: list[Material] = Field(min_length=1)
    products: list[Product] = Field(min_length=1)
    suppliers: list[Supplier] = Field(min_length=1)
    marketplaces: list[Marketplace] = Field(default_factory=list)
    customers: list[Customer] = Field(min_length=1)
    monthly_costs: list[MonthlyCost] = Field(default_factory=list)
    incidents: list[Incident] = Field(default_factory=list)
    expectations: Expectations
    social: SocialSettings | None = None


def recipe_quantity(part: RecipePart, material: Material) -> Decimal:
    return to_item_unit(part.quantity, material.unit, part.unit)


def material_cost_minor(spec: ScenarioSpec, product: Product) -> int:
    """What one piece costs in materials, at the highest price any supplier asks."""
    materials = {material.key: material for material in spec.materials}
    highest: dict[str, int] = {}
    for supplier in spec.suppliers:
        for offer in supplier.offers:
            highest[offer.material] = max(highest.get(offer.material, 0), offer.price_minor)
    return sum(
        line_total_minor(recipe_quantity(part, materials[part.material]), highest[part.material])
        for part in product.recipe
    )


def problems_with(spec: ScenarioSpec, archetype: Archetype) -> list[str]:
    """Everything that does not make sense, in plain words. An empty list is a pass."""
    problems: list[str] = []
    keys = {
        "material": [m.key for m in spec.materials],
        "product": [p.key for p in spec.products],
        "supplier": [s.key for s in spec.suppliers],
        "marketplace": [m.key for m in spec.marketplaces],
        "customer": [c.key for c in spec.customers],
    }
    for kind, values in keys.items():
        problems += [
            f"{kind} {k!r} is used twice" for k in sorted(set(values)) if values.count(k) > 1
        ]

    def known(kind: str, key: str, where: str) -> None:
        if key not in keys[kind]:
            problems.append(f"{where} uses an unknown {kind} {key!r}")

    def within(allowed: Range, value: float, what: str) -> None:
        if not allowed.holds(value):
            problems.append(f"{what} is {value:g}, outside {allowed.low:g} to {allowed.high:g}")

    offered = {offer.material for supplier in spec.suppliers for offer in supplier.offers}
    for product in spec.products:
        for part in product.recipe:
            known("material", part.material, f"the recipe of {product.name}")
        within(archetype.sale_price_minor, product.sale_price_minor, f"the price of {product.name}")
    for material in spec.materials:
        if material.key not in offered:
            problems.append(f"no supplier sells {material.name}")
    for supplier in spec.suppliers:
        for offer in supplier.offers:
            known("material", offer.material, supplier.name)
        within(
            archetype.supply.lead_days, supplier.lead_days, f"the delivery time of {supplier.name}"
        )
    if all(supplier.is_backup for supplier in spec.suppliers):
        problems.append("every supplier is a backup supplier")

    within(archetype.team_size, len(spec.team), "the team size")
    within(archetype.demand.orders_per_day, spec.orders_per_day, "orders per day")
    for market in spec.marketplaces:
        within(
            archetype.payment.platform_fee_percent, market.fee_percent, f"the fee of {market.name}"
        )
        within(
            archetype.payment.payout_after_days,
            market.payout_after_days,
            f"the payout delay of {market.name}",
        )
    for customer in spec.customers:
        if customer.pays == "marketplace":
            known("marketplace", customer.channel, customer.name)
        if customer.pay_later_days is not None:
            within(
                archetype.payment.pay_later_days,
                customer.pay_later_days,
                f"the credit time of {customer.name}",
            )

    for incident in spec.incidents:
        where = f"the incident {incident.kind}"
        for kind in keys:
            if hasattr(incident, kind):
                known(kind, getattr(incident, kind), where)
        if isinstance(incident, PayoutHeld):
            payment = archetype.payment
            within(payment.held_payout_percent, incident.percent, "the share of payouts held")
            within(payment.held_payout_days, incident.for_days, "how long payouts are held")
        if isinstance(incident, AdvanceOrder):
            within(archetype.payment.advance_percent, incident.advance_percent, "the advance")

    if spec.social is not None and spec.social.goal_product is not None:
        known("product", spec.social.goal_product, "the social settings")

    both = set(spec.expectations.must_exist) & set(spec.expectations.must_not_exist)
    problems += [f"{key!r} is both expected and forbidden" for key in sorted(both)]
    if not problems:  # costs can only be calculated when every reference is known
        for product in spec.products:
            cost = material_cost_minor(spec, product)
            if product.sale_price_minor <= cost:
                problems.append(
                    f"{product.name} sells for {product.sale_price_minor} paise, "
                    f"but its materials cost {cost}"
                )
    return problems


def check_spec(spec: ScenarioSpec, archetype: Archetype) -> ScenarioSpec:
    problems = problems_with(spec, archetype)
    if problems:
        raise ScenarioError(f"{spec.key} does not make sense: " + "; ".join(problems))
    return spec


def load_spec(key: str) -> tuple[ScenarioSpec, Archetype]:
    """A checked scenario and its archetype, by the scenario's key."""
    spec = read_file("specs", key, ScenarioSpec)
    archetype = read_file("archetypes", spec.archetype, Archetype)
    return check_spec(spec, archetype), archetype
