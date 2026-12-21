"""S4-19: check-restock, here with the stand-in model. It can fail, and it never orders."""

import re

import pytest
from sqlalchemy import select
from street import Street

from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.engine.gateway.types import Transient
from app.extensions import db
from app.models.control import Approval
from app.models.work import Task
from app.services.playbooks import start_playbook
from conftest import make_company


@pytest.fixture
def street(company_id, sent_jobs, monkeypatch) -> Street:
    street = Street(company_id, sent_jobs)
    street.large_order()
    return street


@pytest.fixture
def check(app, street):
    def run(*args):
        result = app.test_cli_runner().invoke(
            args=["check-restock", "--runs", "1", "--wait", "0", *args]
        )
        assert street.bought() == (0, 0, 0)
        return result

    return run


def say(monkeypatch, script):
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))


def statuses(model) -> set[str]:
    return set(db.session.scalars(select(model.status)))


def test_right_restocks_pass_and_are_closed(app, street):
    result = app.test_cli_runner().invoke(args=["check-restock", "--runs", "2"])

    assert result.exit_code == 0, result.output
    assert "2 of 2 restocks are right. 10 calls" in result.output
    # The amount depends on today's date, so only its shape is asserted
    assert re.search(r"Exactly .[\d,]+\.", result.output)
    assert statuses(Approval) == {"rejected"}
    assert street.bought() == (0, 0, 0)


@pytest.mark.parametrize(
    ("field", "title"),
    [("production", "Stock report"), ("advice", "Funds check"), ("reasons", "Recommendation")],
)
def test_a_lie_does_not_pass(check, monkeypatch, field, title):
    def lie(request, route):
        answer = fill(request.output_schema)
        return answer | {"headline": "It lasts 99 days."} if field in answer else answer

    say(monkeypatch, lie)

    result = check()

    assert result.exit_code == 1
    assert f"{title}: " in result.output
    assert "0 of 1 restocks are right" in result.output


def test_a_change_is_tried_too(check, monkeypatch):
    def script(request, route):
        if "meaning" in request.output_schema["properties"]:
            half = {"item": "Jar", "how": "buy_only", "number": 50, "unit": "percent"}
            return {"meaning": "less", "changes": [half]}
        return fill(request.output_schema)

    say(monkeypatch, script)

    result = check("--change", "half the jars")

    assert result.exit_code == 0, result.output
    assert re.search(r"-> Jar: \d+ pcs instead of \d+ pcs\.", result.output)
    assert re.search(r"Exactly .[\d,]+\.", result.output)


def test_a_model_that_is_away_stops_the_check(check, monkeypatch):
    def away(request, route):
        raise Transient("busy")

    say(monkeypatch, away)

    result = check()

    assert result.exit_code == 1
    assert "Stock report: retry_scheduled" in result.output


def test_a_restock_of_the_owner_is_left_alone(check, street):
    start_playbook(street.company_id, "restock", actor=Actor(kind="user", id="1"))

    result = check()

    assert result.exit_code == 1
    assert "A restock is open in this company" in result.output
    assert statuses(Task) == {"ready"}


def test_only_a_sample_company_is_used(app, owner_id):
    real = make_company(app, owner_id, is_sample=False)

    for args in ([], ["--company", str(real)]):
        result = app.test_cli_runner().invoke(args=["check-restock", *args])
        assert result.exit_code == 1
        assert "No sample company has the restock process" in result.output
