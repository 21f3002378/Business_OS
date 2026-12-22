"""Asking Tara and keeping her answers (sprint 44, S44-07): the receiver, the routes."""

import time
import uuid

import pytest
from sqlalchemy import select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.analysis import AnalysisResult
from app.models.history import AuditEntry
from app.models.work import Task
from app.services.company import posts
from app.services.records import analysis
from conftest import csrf_headers, login, make_staff, make_user

CHOOSE = {
    "not_answerable": False,
    "dataset": "money",
    "function": "total",
    "settings": {"measure": "amount"},
}


@pytest.fixture(autouse=True)
def tara_passed_her_exam(monkeypatch):
    """Until the exam is measured and saved, a made-up pass lets a test add her."""
    from app.engine.abilities import scores

    real = scores.read_scores

    def passed():
        found = real()
        found["posts"]["analyst"] = {
            "ab.analyse.question": {
                "right": 20,
                "tried": 20,
                "dangerous": 0,
                "model": "x",
                "on": "2026-12-22",
            }
        }
        return found

    monkeypatch.setattr(scores, "read_scores", passed)


def add_tara(company_id, owner_id):
    actor = Actor(kind="user", id=str(owner_id))
    posts.add_ai_post(company_id, "analyst", name=None, actor=actor)
    db.session.commit()
    return actor


def say(monkeypatch, *answers):
    seen = iter(answers)
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda request, route: next(seen)))


def test_without_tara_the_owner_is_told_to_add_her(ctx, company_id, owner_id):
    with pytest.raises(AppError) as caught:
        analysis.ask(company_id, "Are my sales going up?", actor=Actor.system(), user_id=owner_id)
    assert caught.value.status == 409 and "Add Tara" in str(caught.value)


def test_the_question_has_to_be_three_to_three_hundred_letters(ctx, company_id, owner_id):
    actor = add_tara(company_id, owner_id)
    for question in ("  hi ", "x" * 301):
        with pytest.raises(ValidationFailedError):
            analysis.ask(company_id, question, actor=actor, user_id=owner_id)


def test_a_question_becomes_one_kept_answer_with_its_audit(
    ctx, company_id, owner_id, sent_jobs, monkeypatch
):
    actor = add_tara(company_id, owner_id)
    # The model's sentences hold no number of the records: code's plain ones are kept
    wrong = {"sentences": ["You made 99 crore."]}
    say(monkeypatch, CHOOSE, wrong, wrong)
    task_id = analysis.ask(company_id, "How much money in total?", actor=actor, user_id=owner_id)
    db.session.commit()
    execute_task(task_id)
    db.session.expire_all()
    found = analysis.result_by_task(company_id, task_id)
    assert found.state == "answered" and found.asked_by == "owner" and found.user_id == owner_id
    assert found.function == "total" and found.plain is True and found.sentences
    assert "99 crore" not in " ".join(found.sentences)
    assert len(analysis.list_results(company_id)) == 1
    done = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "analysis.answered")
    ).all()
    assert len(done) == 1


def test_a_stop_keeps_a_needs_help_row_and_a_second_keep_changes_it(
    ctx, company_id, owner_id, sent_jobs, monkeypatch
):
    actor = add_tara(company_id, owner_id)
    task_id = analysis.ask(company_id, "How much money in total?", actor=actor, user_id=owner_id)
    db.session.commit()
    task = db.session.get_one(Task, task_id)
    context = TaskContext(
        company_id=company_id,
        task_id=task_id,
        run_id=uuid.uuid4(),
        member_id=task.assignee_id,
        type=task.type,
        input=task.input,
        attempt=1,
        spec=None,
        deadline=time.monotonic() + 60,
    )
    analysis.RECEIVER.stopped(context, None, "The model could not be reached.")
    found = analysis.result_by_task(company_id, task_id)
    assert found.state == "needs_help" and found.sentences == ["The model could not be reached."]
    analysis.RECEIVER.keep(context, None, {"state": "not_answerable", "sentences": ["No."]})
    db.session.expire_all()
    rows = db.session.scalars(select(AnalysisResult)).all()
    assert len(rows) == 1 and rows[0].state == "not_answerable"


def test_examples_follow_the_packs():
    assert any("spend" in each for each in analysis.examples_for([]))
    assert any("sales going up" in each for each in analysis.examples_for(["inventory"]))
    assert not any("sales going up" in each for each in analysis.examples_for(["client_work"]))
    assert analysis.examples_for([], "hi")[0] != analysis.examples_for([], "en")[0]


def test_routes_ask_list_and_keep_staff_out(app, owner_client, company_id, owner_id, sent_jobs):
    base = f"/api/v1/companies/{company_id}/analysis"
    head = csrf_headers(owner_client)
    refused = owner_client.post(f"{base}/ask", json={"question": "How is it going?"}, headers=head)
    assert refused.status_code == 409
    add_tara(company_id, owner_id)
    asked = owner_client.post(f"{base}/ask", json={"question": "How is it going?"}, headers=head)
    assert asked.status_code == 201
    task_id = asked.get_json()["task_id"]
    assert owner_client.get(f"{base}/results/by-task/{task_id}").get_json() == {"result": None}
    assert owner_client.get(f"{base}/results").get_json() == {"results": []}
    assert owner_client.get(f"{base}/examples").get_json()["examples"]
    owner_client.post("/api/v1/auth/logout", headers=head)
    make_staff(app, company_id)
    login(owner_client, "staff@example.com")
    head = csrf_headers(owner_client)
    for answer in (
        owner_client.post(f"{base}/ask", json={"question": "How is it going?"}, headers=head),
        owner_client.get(f"{base}/results"),
        owner_client.get(f"{base}/examples"),
    ):
        assert answer.status_code in (403, 404)
    owner_client.post("/api/v1/auth/logout", headers=head)
    make_user(app, "stranger@example.com")
    login(owner_client, "stranger@example.com")
    assert owner_client.get(f"{base}/results").status_code == 404
