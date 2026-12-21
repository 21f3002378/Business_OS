"""Describing a business in tests: what the model says about a text, and the four steps."""

from __future__ import annotations

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.company import Company
from app.models.work import Task
from app.services.company.builder import Chosen
from app.services.work import drafts

POTTERY = (
    "We make clay pots and sell them from our small shop. On weekends we teach pottery classes "
    "to anyone who wants to learn. There are 2 people working here and 1 helper who comes in "
    "the mornings. We buy clay from a supplier in Khurja. I keep track of who has paid."
)
DANCE = (
    "I run a small dance class for grown-ups. We have 2 teachers, and 84 students pay every "
    "month. Classes run on a timetable we keep on paper."
)


def said(business="yes", lines=(), yes=None, no=None, limits=None, people=(), **more) -> dict:
    """The answer of a model: departments with the words that show them."""
    departments = [
        {"department": key, "needed": needed, "words": words}
        for needed, found in (("yes", yes or {}), ("no", no or {}))
        for key, words in found.items()
    ]
    return {
        "business": business,
        "lines": [{"kind": kind, "what": what} for kind, what in lines],
        "departments": departments,
        "limits": [{"limit": key, "words": words} for key, words in (limits or {}).items()],
        "people": [
            {"job": job, "how_many": number, "name": name, "department": department}
            for job, number, name, department in people
        ],
        "goods": [],
        "materials": [],
        "outside": [],
        "company_name": "",
        "planned": "no",
    } | more


POTTERY_SAID = said(
    lines=[("makes", "clay pots"), ("classes", "pottery classes")],
    yes={
        "procurement": "We buy clay from a supplier",
        "service": "we teach pottery classes",
        "finance": "keep track of who has paid",
    },
    people=[("helper", 1, "", "production")],
    goods=["clay pots"],
    materials=["clay"],
)
DANCE_SAID = said(
    lines=[("classes", "dance class")],
    yes={"scheduling": "Classes run on a timetable"},
    people=[("teachers", 2, "", "service")],
)


AGENCY = (
    "We are 3 people and design logos and websites for small shops. Somebody writes to us, we "
    "tell them a price, and when they say yes we do the work and send the bill. Some pay late."
)
AGENCY_SAID = said(lines=[("projects", "logos and websites")], yes={"finance": "send the bill"})


class Aditi:
    """Reads descriptions as the test says."""

    def __init__(self, user_id: int, monkeypatch) -> None:
        self.user_id = user_id
        self.actor = Actor(kind="user", id=str(user_id))
        self.says: dict = POTTERY_SAID
        self.asked: list = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))

    def _answer(self, request, route):
        self.asked.append(request)
        if "business" in request.output_schema["properties"]:
            return self.says
        return fill(request.output_schema)

    def start(self, text=POTTERY, says=None, *, is_sample=True, by_hand=False) -> Company:
        if says:
            self.says = says
        company, _ = drafts.start_draft(
            self.user_id, text, is_sample=is_sample, by_hand=by_hand, actor=self.actor
        )
        return company

    def read(self, text=POTTERY, says=None, **more):
        """Start a draft and do Aditi's first task. Returns what the owner sees."""
        company = self.start(text, says, **more)
        plan = drafts.get_plan(company.id)
        if plan.task_id:
            execute_task(plan.task_id)
        return drafts.look_at(company.id)

    def task(self, seen) -> Task:
        return db.session.get_one(Task, seen.plan.task_id, populate_existing=True)

    def answer(self, seen, *yes: str):
        drafts.answer(seen.company.id, {key: True for key in yes})
        return drafts.look_at(seen.company.id)

    def create(self, seen, **changes) -> Company:
        return drafts.create_from_draft(
            seen.company.id, as_shown(seen.proposal, **changes), actor=self.actor
        )


def as_shown(proposal, **changes) -> Chosen:
    """What the page sends when the owner changes nothing but ``changes``."""
    return Chosen(
        **{
            "company_name": proposal.company_name or "My Company",
            "departments": [each.key for each in proposal.departments if each.included],
            "people": [person.model_dump() for person in proposal.people],
        }
        | changes
    )


def included(proposal) -> set[str]:
    return {each.key for each in proposal.departments if each.included}


def keys(questions) -> list[str]:
    return [question.key for question in questions]
