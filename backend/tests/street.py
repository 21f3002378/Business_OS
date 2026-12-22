"""The hero flow's small world: a candle maker whose jars run low after one large order."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from test_restock import Market
from test_stock_report import TODAY

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.control import Approval
from app.models.ledger import LedgerEntry
from app.models.org import Member
from app.models.work import Task
from app.packs.inventory.models import PurchaseOrder
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order, deliver_sales_order
from app.services.records import ledger
from app.services.records.contacts import create_contact

USER = Actor(kind="user", id="1")


class Street(Market):
    """100 of 200 jars were used in four weeks, so 100 last 28 days. Boxes are the same, and
    come from another supplier. ₹20,000 was earned."""

    def __init__(self, company_id, sent_jobs) -> None:
        super().__init__(company_id)
        self.sent_jobs = sent_jobs
        self.material("Jar", 200)
        self.material("Box", 200)
        self.product("Candle", {"Jar": 1, "Box": 1})
        for week in range(4):
            self.make("Candle", 25, days_ago=7 * week)
        self.offers("Deccan Glass", "Jar", 1_000, 3)
        self.offers("Paper House", "Box", 500, 4)
        self.customer_id = create_contact(company_id, kind="customer", name="Meera", actor=USER).id
        ledger.record_income(
            company_id,
            2_000_000,
            category="sales",
            on=TODAY - timedelta(days=3),
            description="Sales",
            actor=USER,
        )
        run_tick()
        self.sent_jobs.clear()

    def large_order(self, pieces=45):
        """Customers buy 45 candles, which are made for it: 55 jars are left, for 10 days."""
        self.make("Candle", pieces)
        order = create_sales_order(
            self.company_id,
            customer_id=self.customer_id,
            lines=[Line(self.ids["Candle"], pieces)],
            channel="shop",
            on=TODAY,
            actor=USER,
        )
        deliver_sales_order(self.company_id, order.id, on=TODAY, actor=USER)
        db.session.commit()

    def work(self) -> list[str]:
        """What the worker does: every job that was sent, until none is left."""
        outcomes = []
        while self.sent_jobs:
            task_id, _ = self.sent_jobs.pop(0)
            outcomes.append(execute_task(task_id))
        return outcomes

    def tasks(self) -> dict[str, list[Task]]:
        """By the role of who does them, in the order they were made."""
        found: dict[str, list[Task]] = {}
        query = (
            select(Task, Member.role_key)
            .join(Member, Member.id == Task.assignee_id)
            .where(Task.company_id == self.company_id)
            .order_by(Task.created_at)
            .execution_options(populate_existing=True)
        )
        for task, role in db.session.execute(query):
            found.setdefault(role, []).append(task)
        return found

    def member(self, role) -> Member:
        query = select(Member).where(Member.company_id == self.company_id, Member.role_key == role)
        return db.session.scalars(query).one()

    def requests(self) -> list[Approval]:
        query = select(Approval).order_by(Approval.round)
        return list(db.session.scalars(query.execution_options(populate_existing=True)))

    def bought(self) -> tuple[int, int, int]:
        """Purchase orders, promises to suppliers and their amount."""
        orders = db.session.scalars(select(PurchaseOrder)).all()
        promises = db.session.scalars(
            select(LedgerEntry.amount_minor).where(LedgerEntry.kind == "commitment")
        ).all()
        return len(orders), len(promises), sum(promises)
