"""A company that hires, with a model that reads the owner's sentences as the test says."""

from __future__ import annotations

import json
import uuid

from sqlalchemy import select

from app.config import BACKEND_DIR
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.services.company.hiring import ask_to_hire
from app.services.work.approvals import decide

USER = Actor(kind="user", id="1")
SENTENCES = json.loads((BACKEND_DIR / "evals" / "hiring_sentences.json").read_text("utf-8"))[
    "sentences"
]


def timed(work: dict) -> list[dict]:
    """{"stock_report": {"every": "day"}} as the model would write it."""
    not_said = {"every": "usual", "weekday": "usual", "day_of_month": 0, "hour": 0}
    return [{"work": key} | not_said | time for key, time in work.items()]


def reading(work=None, *, forbidden=None, cannot=(), name="", **more) -> dict:
    return {
        "forbidden": forbidden or "none",
        "work": timed(work or {}),
        "cannot": list(cannot),
        "department": "usual",
        "title": "Helping Hand",
        "purpose": "Make sure the work gets done.",
        "name": name,
    } | more


def change(*, times=None, meaning="change", **more) -> dict:
    return {
        "forbidden": "none",
        "meaning": meaning,
        "times": timed(times or {}),
        "add_work": [],
        "leave_out": [],
        "name": "",
        "title": "",
    } | more


class Office:
    def __init__(self, company_id: uuid.UUID, sent_jobs: list, monkeypatch) -> None:
        self.company_id = company_id
        self.sent_jobs = sent_jobs
        # What the model answers to the next sentences, in order; the last one stays
        self.reads: list[dict] = [reading({"payment_reminders": {}})]
        self.asked: list = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))

    def _answer(self, request, route):
        self.asked.append(request)
        fields = request.output_schema["properties"]
        if "forbidden" in fields:
            return self.reads.pop(0) if len(self.reads) > 1 else self.reads[0]
        if "reminders" in fields:
            facts = json.loads(request.messages[0].text.split("The facts:\n")[1])
            return {
                "reminders": [
                    {
                        "customer": each["customer"],
                        "text": f"Hello {each['customer']}, {each['is_late_with']} from "
                        f"{each['date_of_the_sale']} is open. Please pay soon, thank you!",
                    }
                    for each in facts["customers"]
                ],
                "leave_out": [],
            }
        return fill(request.output_schema)

    def ask(self, wish="Someone to remind customers", reads=None) -> Task:
        if reads:
            self.reads = [reads]
        task, _ = ask_to_hire(self.company_id, wish, actor=USER)
        return self.run(task.id)

    def run(self, task_id) -> Task:
        self.sent_jobs[:] = [job for job in self.sent_jobs if job[0] != task_id]
        execute_task(task_id)
        return db.session.get_one(Task, task_id, populate_existing=True)

    def work(self) -> None:
        """What the worker does with every job that was sent."""
        while self.sent_jobs:
            execute_task(self.sent_jobs.pop(0)[0])

    def request(self, task: Task) -> Approval:
        query = select(Approval).where(Approval.task_id == task.id, Approval.status == "pending")
        return db.session.scalars(query).one()

    def decide(self, task: Task, decision="approve", **more) -> Approval:
        request = self.request(task)
        return decide(self.company_id, request.id, decision, actor=USER, **more)

    def hire(self, work="payment_reminders", **time) -> Member:
        """From the sentence to the first day, in one go."""
        self.decide(self.ask(f"Someone for {work}", reading({work: time})))
        return self.newest()

    def team(self) -> list[Member]:
        query = select(Member).where(Member.company_id == self.company_id)
        return list(db.session.scalars(query.order_by(Member.sort_order)))

    def newest(self) -> Member:
        return self.team()[-1]

    def member(self, role_key: str) -> Member:
        return next(member for member in self.team() if member.role_key == role_key)
