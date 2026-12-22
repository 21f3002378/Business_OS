"""S7-16: a real company is sent to an AI service only after its owner agreed (decision D68)."""

import json

import pytest
from sqlalchemy import func, select
from till import Till

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.catalog.paths import catalog_dir
from app.engine.data_rule import ai_may_read
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.engine.gateway.routes import load_routes
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import RunStep, Task
from app.services.accounts.agreement import agree, agreement_of, withdraw
from app.services.company.hiring import ask_to_hire
from app.services.work import tasks
from app.workforce.money_report import MONEY_REPORT
from app.workforce.reminders import PAYMENT_REMINDERS
from conftest import csrf_headers, login, make_company, make_staff, make_user

ME = Actor(kind="user", id="1")
TERMS = {
    "version": 1,
    "service": "Helper",
    "company": "Helper Inc",
    "promises": ["It is deleted soon."],
    "links": [{"label": "Terms", "url": "https://example.com/terms"}],
}


@pytest.fixture
def use(app, tmp_path, monkeypatch):
    """The stand-in model as a service that asks the owner first."""

    def install(policy="owner_agrees", **changes):
        routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
        routes["providers"]["fake"]["terms"] = TERMS | changes
        path = tmp_path / f"routes_{len(list(tmp_path.iterdir()))}.json"
        path.write_text(json.dumps(routes), "utf-8")
        monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
        monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", policy)

    install()
    return install


@pytest.fixture
def asked(monkeypatch) -> list:
    found = []

    def answer(request, route):
        found.append(request)
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    return found


@pytest.fixture
def real(app, ctx, use):
    return make_company(app, make_user(app), template_key="service_firm", is_sample=False)


def work(company_id, type) -> Task:
    """One piece of work from its start to its end."""
    member = next(
        each
        for each in db.session.scalars(select(Member).where(Member.company_id == company_id))
        if (spec := tasks.spec_doc(each)) and spec.task_type(type)
    )
    task, _ = tasks.create_task(
        company_id,
        type=type,
        title="Work",
        member=member,
        actor=ME,
        idempotency_key=f"{type}:{db.session.scalar(select(func.count()).select_from(Task))}",
    )
    execute_task(task.id)
    return db.session.get_one(Task, task.id, populate_existing=True)


def calls() -> int:
    return db.session.scalar(select(func.count()).where(RunStep.kind == "model"))


def steps(task) -> list[str]:
    query = select(RunStep.name).where(RunStep.company_id == task.company_id)
    return list(db.session.scalars(query))


def test_without_it_nothing_is_sent_and_the_work_is_done_in_plain_words(real, asked):
    till = Till(real)
    till.owes("Meera", 50_000, days_ago=40)

    report, reminders = work(real, MONEY_REPORT), work(real, PAYMENT_REMINDERS)

    assert (report.status, reminders.status) == ("done", "waiting_approval")
    assert report.result["words_by"] == reminders.result["words_by"] == "code"
    assert "Hello Meera" in reminders.result["reminders"][0]["text"]
    assert "no_ai" in steps(report)
    assert (asked, calls()) == ([], 0)


def test_after_it_the_service_is_asked_and_after_a_no_never_again(real, asked):
    Till(real).owes("Meera", 50_000, days_ago=40)

    agree(real, 1, actor=ME)
    assert ai_may_read(real, "standard")
    work(real, MONEY_REPORT)
    so_far = calls()
    assert len(asked) == so_far > 0

    withdraw(real, actor=ME)
    assert work(real, MONEY_REPORT).status == "done"
    assert (len(asked), calls()) == (so_far, so_far)


def test_the_history_says_who_and_when(real):
    agree(real, 1, actor=ME)
    agree(real, 1, actor=ME)
    given = agreement_of(real)
    withdraw(real, actor=ME)
    withdraw(real, actor=ME)

    assert given.agreed
    assert given.agreed_at is not None
    assert not agreement_of(real).agreed
    query = select(AuditEntry).where(
        AuditEntry.company_id == real, AuditEntry.action.startswith("company.ai_agreement")
    )
    rows = db.session.scalars(query.order_by(AuditEntry.created_at)).all()
    assert [(row.action, row.actor_id, row.details) for row in rows] == [
        ("company.ai_agreement_given", "1", {"provider": "fake", "version": 1}),
        ("company.ai_agreement_withdrawn", "1", {"provider": "fake", "version": 1}),
    ]


def test_a_new_text_asks_again(real, use):
    agree(real, 1, actor=ME)
    use(version=2)

    assert agreement_of(real).needed
    assert not agreement_of(real).agreed
    assert not ai_may_read(real, "standard")
    with pytest.raises(AppError, match="changed in the meantime"):
        agree(real, 1, actor=ME)
    assert agree(real, 2, actor=ME).agreed


def test_it_is_only_for_the_service_that_asked(app, real, monkeypatch):
    """A yes to one service opens no door for another one."""
    agree(real, 1, actor=ME)
    claude = catalog_dir("models") / "claude_routes.json"
    for name in ("claude_routes.json", "routes.json"):
        monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(claude.with_name(name)))
        assert not ai_may_read(real, "standard")


def test_the_owner_cannot_agree_where_the_rule_is_samples_only(real, use):
    agree(real, 1, actor=ME)
    use(policy="sample_only")

    assert not agreement_of(real).needed
    assert not ai_may_read(real, "standard")
    with pytest.raises(AppError, match="nothing to agree"):
        agree(real, 1, actor=ME)


def test_a_sample_company_needs_none(app, ctx, use):
    sample = make_company(app, make_user(app))
    assert not agreement_of(sample).needed
    assert ai_may_read(sample, "standard")


def test_hiring_says_what_is_missing(real, asked):
    task, _ = ask_to_hire(real, "Somebody who reminds late customers", actor=ME)
    execute_task(task.id)

    task = db.session.get_one(Task, task.id, populate_existing=True)
    assert task.status == "needs_help"
    assert "you have not allowed it" in task.status_reason
    assert asked == []


def test_the_text_for_claude_is_complete(app):
    """Gemini's free service may read what it gets, so there is nothing to agree to."""
    models = catalog_dir("models")
    terms = load_routes(models / "claude_routes.json").providers["claude"].terms
    assert (terms.service, terms.company) == ("Claude", "Anthropic")
    assert terms.promises
    assert terms.links
    assert load_routes(models / "routes.json").providers["gemini"].terms is None
    assert app.config["CLAUDE_DATA_POLICY"] == "owner_agrees"
    assert app.config["GEMINI_DATA_POLICY"] == "sample_only"


# --- The API ------------------------------------------------------------------------------


@pytest.fixture
def owned(app, use, owner_id):
    return make_company(app, owner_id, is_sample=False)


def test_the_owner_agrees_and_takes_it_back(owner_client, owned):
    path = f"/api/v1/companies/{owned}/ai-agreement"
    headers = csrf_headers(owner_client)
    shown = owner_client.get(path).get_json()
    assert (shown["needed"], shown["agreed"]) == (True, False)
    assert shown["terms"] == TERMS | {"also_sends": []}

    for agreed in (True, False):
        answer = owner_client.put(path, json={"agreed": agreed, "version": 1}, headers=headers)
        assert (answer.status_code, answer.get_json()["agreed"]) == (200, agreed)

    assert owner_client.put(path, json={"agreed": "x"}, headers=headers).status_code == 422
    old = owner_client.put(path, json={"agreed": True, "version": 7}, headers=headers)
    assert (old.status_code, old.get_json()["error"]["code"]) == (409, "text_changed")


def test_only_the_owner_decides(app, owned):
    make_staff(app, owned)
    make_user(app, "stranger@example.com")
    for email, status in (("staff@example.com", 403), ("stranger@example.com", 404)):
        client = app.test_client()
        login(client, email)
        path = f"/api/v1/companies/{owned}/ai-agreement"
        assert client.get(path).status_code == status
        body = {"agreed": True, "version": 1}
        assert client.put(path, json=body, headers=csrf_headers(client)).status_code == status
    with app.app_context():
        assert not agreement_of(owned).agreed


# --- The API of the import (S7-15) --------------------------------------------------------


def test_the_import_looks_first_and_then_saves(owner_client, owned):
    path = f"/api/v1/companies/{owned}/import"
    headers = csrf_headers(owner_client)
    body = {"text": "Name\tAmount\tDate\tShoe size\nRavi\t1,20,000.50\t5/3/2026\t9"}

    look = owner_client.post(f"{path}/look", json=body, headers=headers)
    assert look.status_code == 200
    seen = look.get_json()
    assert [column["label"] for column in seen["columns"]] == [
        "Customer",
        "Still to pay",
        "Date of the bill",
        None,
    ]
    assert (seen["lines"][0]["amount_minor"], seen["lines"][0]["on"]) == (1_20_000_50, "2026-03-05")
    assert (seen["new_customers"], seen["new_bills"], seen["total_minor"]) == (1, 1, 1_20_000_50)
    bills = f"/api/v1/companies/{owned}/ledger/open-bills"
    assert owner_client.get(bills).get_json()["bills"] == []

    for new in (1, 0):
        saved = owner_client.post(path, json=body, headers=headers).get_json()
        assert (saved["new_customers"], saved["new_bills"]) == (new, new)
        assert len(owner_client.get(bills).get_json()["bills"]) == 1

    wrong = {"text": "Name,Amount,Date\nRavi,abc,5/3/2026"}
    seen = owner_client.post(f"{path}/look", json=wrong, headers=headers).get_json()
    assert seen["problems"][0]["line"] == 2
    refused = owner_client.post(path, json=wrong, headers=headers)
    assert (refused.status_code, refused.get_json()["error"]["code"]) == (
        422,
        "import_has_problems",
    )


def test_the_import_is_for_the_owner_of_a_real_company(app, owned):
    make_staff(app, owned)
    client = app.test_client()
    login(client, "staff@example.com")
    for path in ("import", "import/look"):
        answer = client.post(
            f"/api/v1/companies/{owned}/{path}",
            json={"text": "Name\nRavi"},
            headers=csrf_headers(client),
        )
        assert answer.status_code == 403
