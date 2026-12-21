"""S8-07, S8-09, S8-11: freedom grows one step at a time, and what is done alone is told."""

import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, update

from app.core.errors import AppError, ForbiddenError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.engine.tools.registry import Action, register_actions
from app.extensions import db
from app.models.control import Approval, Policy
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Run, RunStep, Task
from app.services.company.companies import get_company
from app.services.company.employees import mark_work, performance
from app.services.talk.briefs import look_at_morning
from app.services.work.approvals import done_and_told, mark_seen
from app.services.work.policies import set_rule
from app.services.work.tasks import now_utc
from app.services.work.trust import change_trust, trust_in
from app.workforce.brief import describe_morning, find_mistakes, plain_words
from conftest import csrf_headers, login, make_company, make_staff, make_user
from crew import Crew
from desk import BOXES, BUY, USER, BuyIn, Desk


def open_desk(company_id, sent_jobs) -> Desk:
    desk = Desk(Crew(company_id, sent_jobs))
    # A purchase costs money, so more freedom needs an amount
    register_actions(
        Action(BUY, "Buy boxes", BuyIn, desk.impact, desk.buy, label="Buy boxes", costs_money=True)
    )
    return desk


@pytest.fixture
def desk(company_id, sent_jobs) -> Desk:
    return open_desk(company_id, sent_jobs)


def give(desk, level, amount=None, **more):
    return change_trust(
        desk.company_id,
        desk.member.id,
        **({"tool_key": BUY, "level": level, "limit_amount_minor": amount, "actor": USER} | more),
    )


def now(desk):
    [only] = trust_in(desk.member)
    return only


def changes() -> int:
    query = select(func.count()).where(AuditEntry.action == "employee.trust_changed")
    return db.session.scalar(query)


# --- One step at a time -------------------------------------------------------------------


def test_everybody_starts_with_asking(desk):
    found = now(desk)

    assert (found.level, found.next_level, found.why_not) == ("ask", "report", None)
    assert (found.label, found.costs_money, found.limit_amount_minor) == ("Buy boxes", True, None)


def test_freedom_grows_one_step_at_a_time(desk):
    with pytest.raises(AppError, match="One step at a time"):
        give(desk, "allow", 10_000)
    assert now(desk).level == "ask"

    assert give(desk, "report", 10_000).level == "report"
    assert give(desk, "allow", 10_000).level == "allow"
    assert now(desk).next_level is None


def test_less_freedom_takes_one_click(desk):
    give(desk, "report", 10_000)
    give(desk, "allow", 10_000)

    lower = give(desk, "ask")

    assert (lower.level, lower.limit_amount_minor) == ("ask", None)
    assert desk.request().status == "pending"


def test_one_step_down_keeps_the_amount(desk):
    give(desk, "report", 10_000)
    give(desk, "allow", 20_000)

    assert give(desk, "report").limit_amount_minor == 20_000


def test_spending_money_needs_an_amount(desk):
    for amount in (None, 0, -5):
        with pytest.raises(ValidationFailedError):
            give(desk, "report", amount)
    assert now(desk).level == "ask"


def test_what_costs_nothing_has_no_amount(desk):
    register_actions(Action(BUY, "Write it down", BuyIn, desk.impact, desk.buy))

    with pytest.raises(ValidationFailedError):
        give(desk, "report", 5_000)
    assert give(desk, "report").limit_amount_minor is None


def test_within_the_amount_it_is_done_and_above_it_is_asked(desk):
    give(desk, "report", 10_000)

    assert desk.request(10).status == "by_rule"
    above = desk.request(11)

    assert above.status == "pending"
    assert above.card["over_limit"] == ["₹110 is above your limit of ₹100."]
    assert desk.spent() == [10_000]


def test_the_lower_amount_always_counts(desk):
    desk.rule("ask", limit_amount_minor=5_000)
    give(desk, "report", 10_000)

    assert now(desk).general_limit_minor == 5_000
    assert desk.request(10).status == "pending"
    assert desk.request(5).status == "by_rule"


def test_the_same_twice_changes_nothing(desk):
    for _ in range(2):
        give(desk, "report", 10_000)
    assert changes() == 1

    # Another amount is a change of its own
    give(desk, "report", 12_000)
    assert (changes(), now(desk).limit_amount_minor) == (2, 12_000)


def test_many_clicks_at_once_are_one_step(app, desk):
    company_id, member_id = desk.company_id, desk.member.id
    db.session.remove()
    together = threading.Barrier(4)

    def click():
        with app.app_context():
            together.wait(timeout=10)
            change_trust(
                company_id,
                member_id,
                tool_key=BUY,
                level="report",
                limit_amount_minor=10_000,
                actor=USER,
            )
            db.session.remove()

    clicks = [threading.Thread(target=click) for _ in range(4)]
    for each in clicks:
        each.start()
    for each in clicks:
        each.join(timeout=30)

    assert (now(desk).level, changes()) == ("report", 1)


def test_only_a_person_raises_it(desk):
    for actor in (Actor.system(), Actor(kind="member", id=str(desk.member.id))):
        with pytest.raises(ForbiddenError):
            give(desk, "report", 10_000, actor=actor)
    assert db.session.scalar(select(func.count()).select_from(Policy)) == 0


def test_not_on_probation(desk):
    db.session.execute(update(Member).values(status="probation"))
    db.session.commit()

    found = now(desk)
    assert (found.level, found.next_level) == ("ask", None)
    assert "on probation" in found.why_not
    with pytest.raises(AppError, match="on probation"):
        give(desk, "report", 10_000)


def test_not_against_a_rule_that_forbids_it(desk):
    desk.rule("refuse")

    assert (now(desk).level, now(desk).next_level) == ("refuse", None)
    with pytest.raises(AppError, match="do not allow"):
        give(desk, "report", 10_000)


def test_hiring_is_never_in_the_list(desk):
    desk.crew.hire("ceo", tools=[BUY, "org_hire"])

    assert [each.tool_key for each in trust_in(desk.member)] == [BUY]
    with pytest.raises(NotFoundError):
        give(desk, "report", tool_key="org_hire")


def test_a_rule_for_everybody_is_the_level_until_there_is_an_own_one(desk):
    desk.rule("allow", limit_amount_minor=3_000)
    assert (now(desk).level, now(desk).limit_amount_minor) == ("allow", None)

    give(desk, "ask")
    assert desk.request(1).status == "pending"


def test_the_history_says_what_the_owner_saw(desk):
    desk.decide(desk.request(), "approve")
    desk.decide(desk.request(), "reject")
    wrong = desk.request()
    desk.decide(wrong, "approve")
    mark_work(desk.company_id, wrong.task_id, "wrong", note="Too many.", actor=USER)

    give(desk, "report", 10_000)

    entry = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "employee.trust_changed")
    ).one()
    assert (entry.details["from"], entry.details["to"]) == ("ask", "report")
    assert entry.details["record"] == {
        "approved": 2,
        "changed": 0,
        "rejected": 1,
        "done_alone": 0,
        "marked_wrong": 1,
    }


# --- Done and told ------------------------------------------------------------------------


def test_what_is_done_alone_is_told_until_it_was_seen(desk):
    give(desk, "report", 10_000)
    first, second = desk.request(1), desk.request(2)

    assert {each.id for each in done_and_told(desk.company_id)} == {first.id, second.id}

    for _ in range(2):
        mark_seen(desk.company_id, [first.id], actor=USER)
    assert [each.id for each in done_and_told(desk.company_id)] == [second.id]
    seen = select(func.count()).where(AuditEntry.action == "approval.seen")
    assert db.session.scalar(seen) == 1


def test_what_the_owner_wants_done_quietly_is_not_told(desk):
    give(desk, "report", 10_000)
    give(desk, "allow", 10_000)

    assert desk.request().status == "by_rule"
    assert done_and_told(desk.company_id) == []


def test_the_brief_tells_it(desk):
    give(desk, "report", 10_000)
    desk.request(3)
    morning = look_at_morning(get_company(desk.company_id))

    assert [line.text for line in morning.told] == ["Bought 3 boxes."]
    assert morning.done == []
    words = plain_words(morning)
    assert "Done without asking you: Bought 3 boxes." in words["advice"]
    facts = describe_morning(desk.company_id, morning)
    assert facts["done_without_asking_the_owner"]["how_many"] == 1
    assert find_mistakes(morning, facts, words) == []


# --- Performance --------------------------------------------------------------------------


def test_too_little_says_nothing(desk):
    for _ in range(4):
        desk.decide(desk.request(), "approve")

    found = performance(desk.member)

    assert found.done == 4
    assert (found.answered, found.approved_at_once) == (None, None)
    assert (found.marked, found.marked_right) == (None, None)


def test_performance_equals_the_records(desk):
    asked = [desk.request() for _ in range(6)]
    for approval in asked[:5]:
        desk.decide(approval, "approve")
    desk.decide(asked[5], "reject")
    for number, approval in enumerate(asked[:5]):
        mark = {"mark": "right"} if number else {"mark": "wrong", "note": "No."}
        mark_work(desk.company_id, approval.task_id, actor=USER, **mark)
    run = db.session.scalars(select(Run).where(Run.member_id == desk.member.id)).first()
    last_month = now_utc() - timedelta(days=32)
    for seq, (cost, at) in enumerate(((700, now_utc()), (300, now_utc()), (9_000, last_month))):
        db.session.add(
            RunStep(
                company_id=desk.company_id,
                run_id=run.id,
                seq=100 + seq,
                kind="model",
                name="answer",
                cost_micros=cost,
                created_at=at,
                data_origin="system",
            )
        )
    db.session.commit()

    found = performance(desk.member)

    assert (found.done, found.answered, found.approved_at_once) == (5, 6, 5)
    assert (found.marked, found.marked_right, found.cost_micros) == (5, 4, 1_000)


def test_work_the_owner_changed_was_not_right_at_once(desk):
    asked = [desk.request() for _ in range(5)]
    for approval in asked[:4]:
        desk.decide(approval, "approve")
    task = db.session.get_one(Task, asked[4].task_id)
    db.session.execute(update(Approval).where(Approval.id == asked[4].id).values(status="changed"))
    db.session.add(
        Approval(
            company_id=desk.company_id,
            task_id=task.id,
            requested_by_id=desk.member.id,
            round=2,
            action=asked[0].action,
            summary="Again.",
            status="approved",
            expires_at=now_utc(),
            data_origin="system",
        )
    )
    db.session.commit()

    found = performance(desk.member)
    assert (found.answered, found.approved_at_once) == (5, 4)


# --- Through the API ----------------------------------------------------------------------


@pytest.fixture
def web(app, owner_id, sent_jobs):
    company_id = make_company(app, owner_id)
    with app.app_context():
        desk = open_desk(company_id, sent_jobs)
        member_id = desk.member.id
        desk.rule("report")
        told = str(desk.request(2).id)
        db.session.execute(Policy.__table__.delete())
        db.session.commit()
        db.session.remove()

    def call(email, method, path, body=None, company=company_id):
        client = app.test_client()
        login(client, email)
        answer = client.open(
            f"/api/v1/companies/{company}{path}",
            method=method,
            json=body,
            headers=csrf_headers(client),
        )
        return answer.status_code, answer.get_json()

    call.company_id, call.told = company_id, told
    call.trust, call.profile = f"/members/{member_id}/trust", f"/members/{member_id}"
    call.member = str(member_id)
    return call


STEP = {"tool_key": BUY, "level": "report", "limit_amount_minor": 10_000}


def test_nobody_else_sees_or_changes_it(app, web):
    make_staff(app, web.company_id)
    stranger = make_user(app, "stranger@example.com")
    other = make_company(app, stranger)
    for method, path, body in (
        ("POST", web.trust, STEP),
        ("GET", "/approvals/told", None),
        ("POST", "/approvals/told/seen", {"approval_ids": [web.told]}),
    ):
        assert web("staff@example.com", method, path, body)[0] == 403
        assert web("stranger@example.com", method, path, body)[0] == 404

    # With an own company, the other one's employee and work do not exist
    assert web("stranger@example.com", "POST", web.trust, STEP, company=other)[0] == 404
    left = web(
        "stranger@example.com",
        "POST",
        "/approvals/told/seen",
        {"approval_ids": [web.told]},
        company=other,
    )
    assert left == (200, {"approvals": []})
    assert len(web("owner@example.com", "GET", "/approvals/told")[1]["approvals"]) == 1
    assert web("staff@example.com", "GET", web.profile)[1]["supervision"] is None


def test_the_owner_gives_a_little_freedom(web):
    status, profile = web("owner@example.com", "POST", web.trust, STEP)

    [trust] = profile["supervision"]["trust"]
    assert (status, trust["level"], trust["limit_amount_minor"]) == (200, "report", 10_000)
    assert (trust["next_level"], profile["supervision"]["currency"]) == ("allow", "INR")
    assert profile["may_use"] == ["Buy boxes, without asking first as far as the owner allows it"]
    assert profile["supervision"]["performance"]["answered"] is None


def test_the_page_rules_is_no_way_around_the_steps(web):
    for target in (
        {"applies_to": "member", "target": web.member},
        {"applies_to": "role", "target": "ceo"},
    ):
        for rule in ("report", "allow"):
            body = {"tool_key": BUY, "rule": rule} | target
            assert web("owner@example.com", "PUT", "/policies", body)[0] == 422


def test_the_owner_has_seen_it(web):
    [told] = web("owner@example.com", "GET", "/approvals/told")[1]["approvals"]
    assert (told["id"], told["status"], told["rule"]) == (web.told, "by_rule", "report")

    path, body = "/approvals/told/seen", {"approval_ids": [web.told]}
    assert web("owner@example.com", "POST", path, body) == (200, {"approvals": []})
    assert web("owner@example.com", "POST", path, {"approval_ids": []})[0] == 422


def test_quantities_the_owner_limited_stay(desk):
    set_rule(
        desk.company_id,
        tool_key=BUY,
        rule="ask",
        applies_to="member",
        target=str(desk.member.id),
        limit_quantities={BOXES: "4"},
        actor=USER,
    )
    give(desk, "report", 100_000)

    assert desk.request(4).status == "by_rule"
    assert desk.request(5).card["over_limit"] == [
        f"Gift box: {Decimal(5):,f} pcs is above your limit of 4 pcs."
    ]
