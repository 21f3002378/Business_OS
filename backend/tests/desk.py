"""A test employee who wants to buy boxes: an action with a price, a quantity and a ledger."""

from __future__ import annotations

import threading
import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.core.task_kinds import AskOwner
from app.core.transaction import transaction
from app.engine.execution import execute_task
from app.engine.tools.registry import Action, Impact, ItemQuantity, register_actions
from app.extensions import db
from app.models.control import Approval
from app.models.ledger import LedgerEntry
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.work.approvals import decide
from app.services.work.policies import set_rule

USER = Actor(kind="user", id="1")
BUY = "test_buy"
BOXES = str(uuid.UUID(int=7))


class BuyIn(BaseModel):
    boxes: int
    price_minor: int


class Desk:
    """``price`` is what a box costs today; ``breaks`` makes the purchase fail half-way."""

    day = date(2026, 12, 1)

    def __init__(self, crew) -> None:
        self.crew = crew
        self.company_id = crew.company_id
        crew.hire("ceo", tools=[BUY])
        self.price = 1_000
        self.breaks = False
        self.outcome = None
        register_actions(Action(BUY, "Buy boxes", BuyIn, self.impact, self.buy))
        crew.work = self.ask
        ledger.record_income(
            self.company_id,
            100_000,
            category="sales",
            on=self.day,
            description="Sales",
            actor=USER,
        )

    @property
    def member(self):
        """Read again each time, so a test may close its database session."""
        return self.crew.member("ceo")

    def impact(self, company_id, wanted):
        if wanted.price_minor != self.price:
            raise AppError("The price of a box changed.")
        boxes = ItemQuantity(BOXES, "Gift box", Decimal(wanted.boxes), "pcs")
        return Impact(wanted.boxes * wanted.price_minor, (boxes,))

    def buy(self, company_id, wanted, actor):
        with transaction():
            self._pay(wanted.boxes * wanted.price_minor, "supplies")
            if self.breaks:
                raise AppError("The second half failed.", status=409)
        return {"headline": f"Bought {wanted.boxes} boxes."}

    def pay_rent(self, amount_minor):
        self._pay(amount_minor, "rent")

    def _pay(self, amount_minor, category):
        ledger.record_expense(
            self.company_id,
            amount_minor,
            category=category,
            on=self.day,
            description="Paid",
            actor=USER,
        )

    def customer(self) -> uuid.UUID:
        return create_contact(self.company_id, kind="customer", name="Meera", actor=USER).id

    def ask(self, context, boxes=10):
        raise AskOwner(
            BUY,
            {"boxes": boxes, "price_minor": 1_000},
            summary=f"Buy {boxes} boxes.",
            card={"lines": ["boxes"]},
            result={"headline": f"I recommend {boxes} boxes."},
        )

    def request(self, boxes=10) -> Approval | None:
        self.crew.work = lambda context: self.ask(context, boxes)
        task_id = self.crew.task(self.member)
        self.outcome = execute_task(task_id)
        return db.session.scalar(select(Approval).where(Approval.task_id == task_id))

    def rule(self, rule, **more):
        return set_rule(self.company_id, tool_key=BUY, rule=rule, actor=USER, **more)

    def spent(self) -> list[int]:
        query = (
            select(LedgerEntry.amount_minor)
            .where(LedgerEntry.kind == "expense")
            .order_by(LedgerEntry.created_at, LedgerEntry.id)
        )
        return list(db.session.scalars(query))

    def decide(self, approval, decision, **more):
        return decide(self.company_id, approval.id, decision, actor=USER, **more)


def at_once(app, company_id, approval_id, decisions) -> list[str]:
    """Several clicks at the same moment, each on its own database connection."""
    together = threading.Barrier(len(decisions))
    answers = []

    def click(decision):
        with app.app_context():
            together.wait(timeout=10)
            try:
                answers.append(decide(company_id, approval_id, decision, actor=USER).status)
            except AppError as error:
                answers.append(error.code)
            db.session.remove()

    clicks = [threading.Thread(target=click, args=(decision,)) for decision in decisions]
    for each in clicks:
        each.start()
    for each in clicks:
        each.join(timeout=30)
    return answers
