"""A design studio for tests: a price list, clients who write, and a model that reads and
writes as the test says. The worked example of the sprint 7 board is its first enquiry."""

from __future__ import annotations

import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.packs.client_work import jobs
from app.packs.client_work.enquiries import NewClient, add_enquiry
from app.packs.client_work.leading import prepare_quote
from app.packs.client_work.models import Enquiry, JobPart, Quote
from app.packs.client_work.prices import add_price_item
from app.services.records import ledger
from app.services.work.approvals import decide

USER = Actor(kind="user", id="1")
TODAY = date(2026, 12, 14)
PRICES = {
    "Logo": ("each", 12_000_00),
    "Website page": ("page", 7_000_00),
    "Social media": ("month", 18_000_00),
}
CAFE = "Green Leaf Cafe"
CAFE_WRITES = (
    "Hi, this is Farah from Green Leaf Cafe. We need a logo and a website with 7 pages, and "
    "social media for 3 months. Can you also take photos of our food? We open on 1 March. Any "
    "discount possible?"
)
CAFE_WANTS = {"Logo": (1, "a logo"), "Website page": (7, "a website with 7 pages")} | {
    "Social media": (3, "social media for 3 months")
}


def reading(wants: dict, *, no_price=(), discount="", date="") -> dict:
    return {
        "lines": [
            {"item": item, "quantity": quantity, "words": words}
            for item, (quantity, words) in wants.items()
        ],
        "no_price": list(no_price),
        "asks_discount": discount,
        "asks_date": date,
    }


CAFE_READING = reading(
    CAFE_WANTS,
    no_price=["photos of our food"],
    discount="Any discount possible?",
    date="We open on 1 March",
)
LETTER = {
    "opening": "Thank you for writing to us. We would love to give your cafe a face and a home "
    "on the web.",
    "closing": "If you like it, just say yes.",
}


def changed(*changes: tuple, meaning="change", discount="not_said", percent=0) -> dict:
    return {
        "meaning": meaning,
        "changes": [{"line": line, "how": how, "number": n} for line, how, n in changes],
        "discount": discount,
        "discount_percent": percent,
    }


def set_day(monkeypatch, day: date) -> None:
    """Today, for every module that asks for it."""
    for name, module in list(sys.modules.items()):
        if name.startswith("app.") and hasattr(module, "today_in"):
            monkeypatch.setattr(module, "today_in", lambda company: day)


class Studio:
    def __init__(self, company_id: uuid.UUID, sent_jobs: list, monkeypatch, prices=None) -> None:
        self.company_id, self.sent_jobs, self.monkeypatch = company_id, sent_jobs, monkeypatch
        self.day = TODAY
        set_day(monkeypatch, TODAY)
        # What the model answers, by what it is asked; a list gives one answer after the other
        self.reads: list[dict] = [CAFE_READING]
        self.writes: list[dict] = [LETTER]
        self.understands: list[dict] = [changed(meaning="unclear")]
        # What the product manager proposes (S18-05)
        self.splits: list[dict] = [{"pieces": []}]
        self.asked: list = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))
        self.items = {
            name: add_price_item(company_id, name=name, unit=unit, price_minor=price, actor=USER).id
            for name, (unit, price) in (PRICES if prices is None else prices).items()
        }

    def _answer(self, request, route):
        self.asked.append(request)
        fields = request.output_schema["properties"]
        for field, answers in (
            ("no_price", self.reads),
            ("opening", self.writes),
            ("changes", self.understands),
            ("pieces", self.splits),
        ):
            if field in fields:
                return answers.pop(0) if len(answers) > 1 else answers[0]
        return fill(request.output_schema)

    def questions(self, which: str) -> list[str]:
        """What the model was asked, for example every question with "client_wrote"."""
        return [request.messages[0].text for request in self.asked if which in str(request)]

    @property
    def company(self) -> Company:
        return db.session.get_one(Company, self.company_id)

    def days_later(self, days: int) -> None:
        self.day += timedelta(days=days)
        set_day(self.monkeypatch, self.day)

    # --- From the enquiry to the quote ---

    def enquiry(self, text=CAFE_WRITES, client=CAFE, **more) -> Enquiry:
        who = NewClient(client) if isinstance(client, str) else client
        return add_enquiry(self.company_id, client=who, text=text, actor=USER, **more)[0]

    def prepare(
        self, enquiry: Enquiry, lines: dict | None = None, payment_way: str = "parts"
    ) -> Task:
        chosen = [
            {"item_id": self.items[name], "quantity": Decimal(quantity)}
            for name, quantity in (lines or {}).items()
        ]
        return prepare_quote(
            self.company_id,
            enquiry.id,
            lines=chosen or None,
            payment_way=payment_way,
            actor=USER,
        )[0]

    def work(self) -> list[str]:
        """What the worker does: every job that was sent, until none is left."""
        outcomes = []
        while self.sent_jobs:
            outcomes.append(execute_task(self.sent_jobs.pop(0)[0]))
        return outcomes

    def request(self, task: Task | None = None) -> Approval:
        query = select(Approval).where(
            Approval.company_id == self.company_id, Approval.status == "pending"
        )
        if task:
            query = query.where(Approval.task_id == task.id)
        return db.session.scalars(query.execution_options(populate_existing=True)).one()

    def decide(self, decision="approve", task=None, **more) -> Approval:
        return decide(self.company_id, self.request(task).id, decision, actor=USER, **more)

    def quote(
        self,
        enquiry: Enquiry | None = None,
        lines: dict | None = None,
        payment_way: str = "parts",
    ) -> Quote:
        """From the enquiry to the approved quote in one go."""
        task = self.prepare(enquiry or self.enquiry(), lines, payment_way)
        self.work()
        self.decide(task=task)
        return self.quotes()[-1]

    def quotes(self) -> list[Quote]:
        query = select(Quote).where(Quote.company_id == self.company_id).order_by(Quote.number)
        return list(db.session.scalars(query.execution_options(populate_existing=True)))

    # --- The job ---

    def job(self, **more) -> Quote:
        """The client said yes to a quote."""
        return self.says(self.quote(**more))

    def says(self, quote: Quote, answer="accepted", **more) -> Quote:
        return jobs.answer_quote(self.company_id, quote.id, answer, actor=USER, **more)

    def parts(self, quote: Quote) -> dict[str, JobPart]:
        query = select(JobPart).where(JobPart.quote_id == quote.id).order_by(JobPart.position)
        rows = db.session.scalars(query.execution_options(populate_existing=True))
        return {part.key: part for part in rows}

    def done(self, quote: Quote, key: str) -> JobPart:
        # The client said yes to every part that is done, so the next one may start (S20-05)
        for part in self.parts(quote).values():
            if part.done_on and not part.client_ok_on:
                jobs.client_said_yes(self.company_id, part.id, actor=USER)
        return jobs.mark_part_done(self.company_id, self.parts(quote)[key].id, actor=USER)

    def invoice(self) -> Approval:
        """Rohan prepares what waits for him, and the owner says yes."""
        self.work()
        return self.decide()

    def pays(self, quote: Quote, key: str, amount_minor: int | None = None) -> None:
        part = self.parts(quote)[key]
        bill = jobs.bills_for(self.company_id, [part.id])[part.id]
        ledger.receive_payment(
            self.company_id,
            bill["bill_id"],
            amount_minor or bill["open_minor"],
            on=self.day,
            description="Paid",
            actor=USER,
        )
        run_tick()

    def money(self) -> ledger.Totals:
        return ledger.totals(self.company_id)

    def member(self, role: str) -> Member:
        query = select(Member).where(Member.company_id == self.company_id, Member.role_key == role)
        return db.session.scalars(query).one()

    def tasks(self, type: str) -> list[Task]:
        query = select(Task).where(Task.company_id == self.company_id, Task.type == type)
        return list(
            db.session.scalars(
                query.order_by(Task.created_at).execution_options(populate_existing=True)
            )
        )
