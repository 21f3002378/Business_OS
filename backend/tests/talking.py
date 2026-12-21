"""What the talk tests share: a scripted model and the helpers to ask (sprint 10)."""

from __future__ import annotations

import uuid

from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.services.talk import talk
from conftest import OWNER_EMAIL, csrf_headers, login
from shop import USER


class Browser:
    """A logged-in browser. Each request gets an application context of its own, so that a
    test that reads the database directly does not share "who is logged in" with it."""

    def __init__(self, app, email: str = OWNER_EMAIL) -> None:
        self.app = app
        with app.app_context():
            self.client = app.test_client()
            login(self.client, email)

    def get(self, path: str):
        with self.app.app_context():
            return self.client.get(path)

    def post(self, path: str, body: dict):
        with self.app.app_context():
            return self.client.post(path, json=body, headers=csrf_headers(self.client))

    def put(self, path: str, body: dict):
        with self.app.app_context():
            return self.client.put(path, json=body, headers=csrf_headers(self.client))

    def delete(self, path: str):
        with self.app.app_context():
            return self.client.delete(path, headers=csrf_headers(self.client))


class Model:
    """What the model answers: first what to look up, then the lines."""

    def __init__(self, monkeypatch, jobs: list) -> None:
        self.jobs = jobs
        self.wish = "question"
        self.language = "en"
        self.topic = "none"
        self.people: list[dict] = []
        self.posts: list[str] = []
        self.looks = [{"look": "money", "period": "none"}]
        # One list of lines for each answer; the last one stays
        self.answers: list[list[str]] = [["Your cash is ₹900."]]
        self.offers: list[str] = []
        self.asked: list = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))

    def _answer(self, request, route):
        self.asked.append(request)
        fields = request.output_schema["properties"]
        if "wish" in fields:
            return {
                "language": self.language,
                "wish": self.wish,
                "topic": self.topic,
                "looks": self.looks,
            }
        if "other_jobs" in fields:
            return {"posts": self.posts, "other_jobs": []}
        if "people" in fields:
            return {"people": self.people}
        if "lines" in fields:
            lines = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
            return {
                "lines": lines,
                "unknown": "",
                "offers": self.offers,
                "look_again": [],
                "remember": "",
            }
        return fill(request.output_schema)

    def work(self) -> None:
        while self.jobs:
            execute_task(self.jobs.pop(0)[0])

    def read(self) -> str:
        """Everything the model was given to read."""
        return "\n".join(message.text for request in self.asked for message in request.messages[:1])


def ask(company_id, words="How much money do I have?", user_id=1, request_id=None):
    message, _ = talk.say(company_id, user_id, words, request_id or str(uuid.uuid4()), actor=USER)
    return message


def said(company_id, user_id=1) -> list:
    db.session.expire_all()
    return talk.read(company_id, user_id).messages
