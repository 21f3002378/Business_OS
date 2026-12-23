"""A sample company that takes orders from clients, with orders at every point (S34-03).

``demo-fresh --template NAME`` makes it from ``made_up/orders/NAME.json`` of the ``scenarios``
catalog: the
posts, a person, a price list, clients, and one order for each point between the first message
and the end (new, asked, quoted, accepted, handed in, delivered, OK, changes, complaint).

Everything goes through the same services, receivers and tasks as real work. Where a post's
model would answer, the stand-in model gives the answer written in the data file, in the form
of the exams, so no real model is asked (the command brings the stand-in: ``StandIn``) and
the records are the same every time. While it is being made, the tick leaves the company alone
(``companies.BEING_MADE``) and its tasks are run here, never by a worker (``jobs.kept_here``).

Before today's orders comes a made-up past (``"past"``, S44-14): finished jobs of the last days,
written through the same services with their own days, as ``made_up`` writes them for any
business, and with the pieces, the hours and the rounds of the work. No model is asked for it.
Its last jobs were finished late this week, one with a round beyond the quote (S45-13), so the
weekly look has something to say; the look itself is never run here: the owner presses Look now.
Some jobs of the past may be posted, and ``"social"`` gives the settings of the Posts page
(S46-13); no plan is made here: the owner presses Plan the month once the team is there.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from functools import partial
from typing import Annotated, Any, Self

from pydantic import Field, model_validator
from sqlalchemy import select

from app.core import jobs
from app.core.errors import AppError
from app.core.history import Actor
from app.engine import dispatcher
from app.engine.catalog.paths import catalog_dir
from app.engine.execution import execute_task
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.org import Department, Member
from app.models.work import Task
from app.packs.client_work import deliveries, orders, pieces, support
from app.packs.client_work import jobs as client_jobs
from app.packs.client_work.enquiries import add_enquiry
from app.packs.client_work.models import Delivery, Enquiry, PriceItem, Quote
from app.packs.client_work.prices import add_price_item
from app.packs.social import material
from app.packs.social import settings as social_settings
from app.scenarios.base import Key, Name, Strict, Text
from app.scenarios.loader import mark_as_old_news
from app.scenarios.made_up import PastJob, _PastJob
from app.services.company import people, people_work, posts
from app.services.company.companies import BEING_MADE, create_company, get_company, today_in
from app.services.records import forms
from app.services.records.contacts import create_contact
from app.services.talk import chat
from app.services.work.approvals import decide

FOLDER = catalog_dir("scenarios") / "made_up" / "orders"
# The points an order can reach, in their order
POINTS = ("new", "asked", "quoted", "accepted", "handed_in", "delivered")
ENDS = ("ok", "changes", "complaint")
# Tasks that wait for nobody but a worker: none may be left when the sample is done
RUNNABLE = ("pending", "ready", "running", "retry_scheduled")


def names() -> list[str]:
    """The samples that can be made, by the name of their file."""
    return sorted(path.stem for path in FOLDER.glob("*.json"))


def read(name: str) -> dict[str, Any]:
    path = FOLDER / f"{name}.json"
    if path.parent != FOLDER or not path.exists():
        raise AppError(
            f"There is no sample '{name}'. There are: {', '.join(names())}.",
            code="no_such_sample",
        )
    return json.loads(path.read_text(encoding="utf-8"))


class SampleJob(PastJob):
    """A finished job of the past: delivered in ``rounds`` rounds, with the ``hours`` the
    editor wrote at the hand-in (none: nothing was written)."""

    rounds: int = Field(ge=1, le=3)
    hours: float | None = Field(default=None, ge=0.25, le=200, multiple_of=0.25)
    # The owner's **May be posted**: the client agreed that the work may be shown (S46-13)
    may_post: bool = False

    @model_validator(mode="after")
    def finished(self) -> Self:
        if self.accepted is None or not self.done:
            raise ValueError(f"{self.client}: a job of the past is finished")
        return self


class Piece(Strict):
    title: Name
    skill: Key
    days: int = Field(ge=1, le=60)


class HandIn(Strict):
    note: Text
    link: Annotated[str, Field(pattern=r"^https?://\S+$", max_length=500)]


class Past(Strict):
    about: Text
    # The client's words; {work} becomes the lines of the job
    enquiry: Text
    pay_within_days: int = Field(ge=1, le=90)
    piece: Piece
    hand_in: HandIn
    delivery: Text
    jobs: list[SampleJob] = Field(min_length=1)


def _reached(until: str, point: str) -> bool:
    """Does an order that stops at ``until`` get as far as ``point``?"""
    if until in ENDS:
        return point in POINTS or point == until
    return POINTS.index(point) <= POINTS.index(until)


# Gives every model call, while it is open, the answer of the function it is given. Only the
# command line may reach the gateway (no web request calls a model), so the command brings it.
StandIn = Callable[[Callable[..., Any]], AbstractContextManager[None]]


class OrdersSample:
    def __init__(self, owner_id: int, data: dict[str, Any], stand_in: StandIn) -> None:
        self.owner_id, self.data, self.stand_in = owner_id, data, stand_in
        # The owner presses the buttons of a made-up history
        self.owner = Actor(kind="user", id=str(owner_id))
        self.system = Actor.system()
        self.company_id: uuid.UUID | None = None
        self.kept: list[uuid.UUID] = []
        # What the model answers to the task that runs now
        self.now: dict[str, Any] = {}
        self.items: dict[str, uuid.UUID] = {}

    # --- The model's answers ---

    def _answer(self, request, route) -> Any:
        props = set((request.output_schema or {}).get("properties", {}))
        for wanted, key in (
            ({"fields", "questions"}, "fill_form"),
            ({"no_price"}, "reading"),
            ({"opening"}, "letter"),
            ({"steps"}, "steps"),
            ({"items"}, "check"),
            ({"sort", "words"}, "sort"),
            ({"text"}, "text"),
        ):
            if wanted <= props and key in self.now:
                found = self.now[key]
                if key == "fill_form":
                    # Only what this form asks; "is it" only when the settings ask it
                    found = {k: v for k, v in found.items() if k in props}
                return found
        # Anything else: the stand-in's own simplest answer
        return None

    def _answers_of(self, order: dict[str, Any]) -> dict[str, Any]:
        answers = order.get("answers") or {}
        if isinstance(answers, str):
            answers = deepcopy(self.data["shared_answers"][answers])
            for field in answers["fill_form"]["fields"]:
                field["words"] = field["words"].format(**order.get("fill", {}))
        return answers

    # --- Running what the posts do ---

    def run(self, **answers: Any) -> None:
        """The events of this company and the tasks they make, until nothing is left."""
        self.now = answers
        while True:
            handled, _ = dispatcher.dispatch_events(datetime.now(UTC), company_id=self.company_id)
            if not handled and not self.kept:
                break
            while self.kept:
                execute_task(self.kept.pop(0))
        self.now = {}

    def approve_all(self) -> None:
        """The owner says yes to what the posts prepared (they are new, so they ask first)."""
        while True:
            waiting = db.session.scalars(
                select(Approval.id).where(
                    Approval.company_id == self.company_id, Approval.status == "pending"
                )
            ).all()
            if not waiting:
                return
            for approval_id in waiting:
                decide(self.company_id, approval_id, "approve", actor=self.owner)
            db.session.commit()
            self.run()

    # --- The company ---

    def make(self) -> Company:
        data = self.data
        company = create_company(
            owner_id=self.owner_id,
            name=data["name"],
            template_key=data["template"],
            is_sample=True,
            actor=self.owner,
        )
        self.company_id = company.id
        company.settings = company.settings | {
            "business": {"lines": [data["line"]], "goods": [], "materials": []},
            BEING_MADE: True,
        }
        db.session.commit()
        with jobs.kept_here() as kept, self.stand_in(self._answer):
            self.kept = kept
            self._team()
            self._prices_and_clients()
            self._past()
            # An order that stays new is written last, and nobody reads it (below)
            for order in sorted(data["orders"], key=lambda each: each["until"] == "new"):
                self._order(order)
        self._finish(company)
        return company

    def _team(self) -> None:
        forms.ensure_order_form(
            db.session.get_one(Company, self.company_id),
            actor=self.owner,
            data_origin="generated",
            file_key=self.data["form"],
        )
        db.session.commit()
        for key in self.data["ai_posts"]:
            post = posts.get_post(self.company_id, key)
            if post.offered_as_ai:
                posts.add_ai_post(self.company_id, key, name=None, actor=self.owner)
            # A post whose exam is not passed yet stays empty: the owner adds it later
        service = db.session.scalar(
            select(Department).where(
                Department.company_id == self.company_id, Department.key == "service"
            )
        )
        head = db.session.scalar(
            select(Member).where(
                Member.company_id == self.company_id, Member.reports_to_id.is_(None)
            )
        )
        for person in self.data["people"]:
            people.add_person(
                self.company_id,
                name=person["name"],
                title=person["title"],
                department_id=service.id if service else None,
                reports_to_id=head.id if head else None,
                skills=person["skills"],
                actor=self.owner,
            )
        db.session.commit()
        self.run()

    def _prices_and_clients(self) -> None:
        for price in self.data["prices"]:
            item = add_price_item(
                self.company_id,
                name=price["name"],
                unit=price["unit"],
                price_minor=price["price_minor"],
                actor=self.owner,
            )
            self.items[price["name"]] = item.id
        self.clients = [
            create_contact(
                self.company_id,
                kind="client",
                name=client["name"],
                email=client["email"],
                actor=self.owner,
            ).id
            for client in self.data["clients"]
        ]
        db.session.commit()

    # --- The past ---

    def _past(self) -> None:
        """The finished jobs of the last days, before today's orders. Their events are history:
        no post reacts to them (D23), so no model is asked."""
        if "past" not in self.data:
            return
        # What happened so far reaches the posts first, as before (the price list, clients)
        self.run()
        self._write_past(Past.model_validate(self.data["past"]))
        if "social" in self.data:
            social_settings.sample_settings(
                self.company_id, self.data["social"]["settings"], actor=self.owner
            )
        mark_as_old_news(self.company_id)
        db.session.commit()
        if self.kept:
            raise AppError("The past of the sample started work.", code="sample_not_in_order")

    def _write_past(self, past: Past) -> None:
        items = {
            price["key"]: db.session.get_one(PriceItem, self.items[price["name"]])
            for price in self.data["prices"]
            if "key" in price
        }
        contacts = {
            client["name"]: contact_id
            for client, contact_id in zip(self.data["clients"], self.clients, strict=True)
        }
        until = today_in(get_company(self.company_id))
        plan: list[tuple[date, float, Any]] = []
        shown: list[_PastJob] = []
        for job in past.jobs:
            happens = _PastJob(
                self.company_id,
                job,
                items,
                until,
                self.owner,
                enquiry=past.enquiry,
                pay_within_days=past.pay_within_days,
                contacts=contacts,
            )
            work = _PastWork(self, happens, job, past)
            if job.may_post:
                shown.append(happens)
            accepted = until - timedelta(days=job.accepted or 0)
            done = until - timedelta(days=job.done[-1])
            # After the yes (2) and before the last part is done (3), as in real life
            plan += [
                *happens.plan(),
                (accepted, 2.5, partial(work.give, accepted)),
                (done, 2.7, partial(work.deliver, done)),
            ]
        # In the order of the days, because quotes and invoices are numbered
        for _, _, step in sorted(plan, key=lambda each: each[:2]):
            step()
        for happens in shown:
            material.set_may_post(self.company_id, happens.enquiry_id, True, actor=self.owner)

    # --- One order, as far as it goes ---

    def _order(self, order: dict[str, Any]) -> None:
        until, answers = order["until"], self._answers_of(order)
        client = self.clients[order["client"]]
        enquiry, _ = add_enquiry(
            self.company_id, client=client, text=order["text"], actor=self.owner
        )
        db.session.commit()
        if until == "new":
            return
        quote = answers.get("quote", {})
        self.run(
            fill_form=answers["fill_form"],
            reading={
                "lines": quote.get("lines", []),
                "no_price": [],
                "asks_discount": "",
                "asks_date": "",
            },
            letter={
                "opening": "Thank you for writing to us.",
                "closing": "If you like it, just say yes.",
            },
        )
        self.approve_all()
        if until == "asked":
            orders.mark_questions_sent(self.company_id, enquiry.id, actor=self.owner)
            db.session.commit()
            return
        quote_row = self._quote_of(enquiry)
        if until == "quoted":
            return
        client_jobs.answer_quote(self.company_id, quote_row.id, "accepted", actor=self.owner)
        db.session.commit()
        self.run(text={"text": answers["brief"]}, steps={"steps": self._steps(answers)})
        self.approve_all()
        if until == "accepted":
            return
        pieces.give(self.company_id, quote_row.id, user_id=self.owner_id)
        db.session.commit()
        self._hand_in(quote_row, answers, every=_reached(until, "delivered"))
        if until == "handed_in":
            return
        delivery = self._delivery(quote_row)
        deliveries.mark_sent(self.company_id, delivery.id, actor=self.owner)
        db.session.commit()
        if until == "delivered":
            return
        sort = {"ok": "ok", "changes": "changes", "complaint": "complaint"}[until]
        support.route(self.company_id, client, order["client_says"], actor=self.owner)
        db.session.commit()
        self.run(sort={"sort": sort, "words": order["client_says"]})
        self.approve_all()
        if until == "ok":
            deliveries.write_down_ok(
                self.company_id, delivery.id, actor=self.owner, user_id=self.owner_id
            )
        elif until == "changes":
            deliveries.give_round(
                self.company_id, delivery.id, actor=self.owner, user_id=self.owner_id, free=True
            )
        db.session.commit()
        self.run()

    def _steps(self, answers: dict[str, Any]) -> list[dict[str, str]]:
        return [{"key": key, "words": ""} for key in answers["steps"]]

    def _quote_of(self, enquiry: Enquiry) -> Quote:
        return db.session.scalars(
            select(Quote)
            .where(Quote.company_id == self.company_id, Quote.enquiry_id == enquiry.id)
            .execution_options(populate_existing=True)
        ).one()

    def _hand_in(self, quote: Quote, answers: dict[str, Any], *, every: bool) -> None:
        """The person starts and hands in the first piece, or every piece and the owner
        accepts each."""
        check = {
            "items": [
                {"key": key, "state": state, "words": ""} for key, state in answers["check"].items()
            ]
        }
        hand_in = answers["hand_in"]
        all_pieces = pieces.pieces_of(self.company_id, quote.id)
        for piece in all_pieces if every else all_pieces[:1]:
            steps = ("start", "hand_in", "accept") if every else ("start", "hand_in")
            for step in steps:
                extra = hand_in if step == "hand_in" else {}
                people_work.take_step(
                    self.company_id, piece.task_id, step, user_id=self.owner_id, **extra
                )
                db.session.commit()
                self.run(check=check, text={"text": answers["delivery"]})
                self.approve_all()

    def _delivery(self, quote: Quote) -> Delivery:
        self.run(text={"text": self._answers_of_quote(quote)})
        self.approve_all()
        return db.session.scalars(
            select(Delivery)
            .where(Delivery.company_id == self.company_id, Delivery.quote_id == quote.id)
            .order_by(Delivery.round.desc())
            .execution_options(populate_existing=True)
        ).first()

    def _answers_of_quote(self, quote: Quote) -> str:
        return self.data["shared_answers"]["talking_head"]["delivery"]

    # --- The end ---

    def _finish(self, company: Company) -> None:
        left = db.session.scalars(
            select(Task.id).where(Task.company_id == self.company_id, Task.status.in_(RUNNABLE))
        ).all()
        if left:
            raise AppError(
                f"{len(left)} tasks of the sample were not finished.", code="sample_not_in_order"
            )
        # What is still new stays new: no worker may pick it up afterwards
        mark_as_old_news(self.company_id)
        db.session.refresh(company)
        settings = dict(company.settings)
        settings.pop(BEING_MADE, None)
        company.settings = settings
        db.session.commit()
        chat.lines_from_saved_events(company.id)


class _PastWork:
    """The pieces, the hand-in with its hours and the rounds of one job of the past."""

    def __init__(self, sample: OrdersSample, written: _PastJob, job: SampleJob, past: Past) -> None:
        # ``written`` has the quote once the job is quoted
        self.sample, self.written, self.job, self.past = sample, written, job, past

    def give(self, on: date) -> None:
        """The plan from the day of the yes, and the work given to the editor."""
        sample, piece = self.sample, self.past.piece
        pieces.save_plan(
            sample.company_id,
            self.written.quote_id,
            [pieces.Wanted(title=piece.title, days=piece.days, skill=piece.skill)],
            created_by=f"user:{sample.owner_id}",
            actor=sample.owner,
            on=on,
        )
        pieces.give(sample.company_id, self.written.quote_id, user_id=sample.owner_id)

    def deliver(self, on: date) -> None:
        """Each round: the newest piece is started, handed in and accepted, and its message is
        sent. The client asks for changes until the last round, and says yes to that one."""
        sample, job = self.sample, self.job
        company_id, quote_id = sample.company_id, self.written.quote_id
        for number in range(1, job.rounds + 1):
            piece = pieces.pieces_of(company_id, quote_id)[-1]
            for step in ("start", "hand_in", "accept"):
                written = (
                    {
                        "note": self.past.hand_in.note,
                        "link": self.past.hand_in.link,
                        "hours": job.hours if number == 1 else None,
                    }
                    if step == "hand_in"
                    else {}
                )
                people_work.take_step(
                    company_id, piece.task_id, step, user_id=sample.owner_id, **written
                )
            delivery = deliveries.add_draft(
                company_id,
                quote_id,
                text=self.past.delivery,
                link=self.past.hand_in.link,
                plain=False,
                actor=sample.owner,
            )
            deliveries.mark_sent(company_id, delivery.id, actor=sample.owner, on=on)
            if number < job.rounds:
                deliveries.give_round(
                    company_id,
                    delivery.id,
                    actor=sample.owner,
                    user_id=sample.owner_id,
                    free=True,
                    on=on,
                )
            else:
                deliveries.write_down_ok(
                    company_id, delivery.id, actor=sample.owner, user_id=sample.owner_id, on=on
                )
