"""S4-05 to S4-07: rules, requests, decisions, and checking again before acting."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.core.errors import AppError, ForbiddenError
from app.core.history import Actor
from app.core.task_kinds import TaskKind, register_task_kinds
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.control import Approval
from app.models.history import AuditEntry, Event
from app.models.work import Task
from app.services.records import ledger
from app.services.work.approvals import close_unanswered, decide
from app.services.work.tasks import claim_task, now_utc
from crew import KIND, reload
from desk import BOXES, BUY, USER, Desk, at_once


@pytest.fixture
def desk(crew) -> Desk:
    return Desk(crew)


# --- S4-05: rules ---------------------------------------------------------------------------


def test_without_a_rule_the_owner_is_asked(desk):
    approval = desk.request()

    assert desk.outcome == "waiting for the owner"
    task = reload(approval.task_id)
    assert (task.status, task.lease_until, approval.status) == ("waiting_approval", None, "pending")
    assert approval.action == {"tool": BUY, "arguments": {"boxes": 10, "price_minor": 1_000}}
    assert (approval.amount_minor, approval.summary) == (10_000, "Buy 10 boxes.")
    assert approval.card["money"]["left_minor"] == 90_000
    assert approval.card["lines"] == ["boxes"]
    assert desk.spent() == []


@pytest.mark.parametrize("rule", ["allow", "report"])
def test_a_rule_can_let_the_employee_act(desk, rule):
    desk.rule(rule)
    approval = desk.request()

    assert (desk.outcome, approval.status, desk.spent()) == ("done", "by_rule", [10_000])
    task = reload(approval.task_id)
    assert (task.status, task.result["headline"]) == ("done", "Bought 10 boxes.")
    assert task.result["rule"] == rule


def test_refuse_always_wins(desk):
    desk.rule("refuse")
    desk.rule("allow", applies_to="member", target=str(desk.member.id))
    approval = desk.request()

    assert approval is None
    [task] = db.session.scalars(select(Task)).all()
    assert task.status == "needs_help"
    assert task.status_reason.startswith("Your rules do not allow this")
    assert desk.spent() == []


def test_the_nearest_rule_counts(desk):
    desk.rule("allow")
    desk.rule("ask", applies_to="role", target="ceo")
    assert desk.request().status == "pending"

    desk.rule("report", applies_to="member", target=str(desk.member.id))
    assert desk.request().status == "by_rule"


def test_a_rule_for_someone_else_changes_nothing(desk):
    desk.rule("allow", applies_to="role", target="finance_manager")

    assert desk.request().status == "pending"


def test_above_the_money_limit_the_owner_is_asked(desk):
    desk.rule("report", limit_amount_minor=10_000)

    assert desk.request(boxes=10).status == "by_rule"
    over = desk.request(boxes=11)
    assert over.status == "pending"
    assert over.card["over_limit"] == ["₹110 is above your limit of ₹100."]


def test_money_kept_in_hand_is_asked_whatever_the_rule_allows(desk):
    """Many small orders cannot get around it: each one is checked against what is left."""
    from app.services.records.finance import set_keep_in_hand

    set_keep_in_hand(desk.company_id, 30_000, actor=USER)
    desk.rule("allow")

    assert desk.request(boxes=60).status == "by_rule"  # ₹600 of ₹1,000: ₹400 is left
    asked = desk.request(boxes=15)  # ₹150 would leave ₹250, under the ₹300 kept
    assert asked.status == "pending"
    assert asked.card["over_limit"] == ["Only ₹250 would be left. You keep ₹300 in hand."]
    assert desk.request(boxes=10).status == "by_rule"  # ₹100 leaves ₹300: exactly what is kept
    assert desk.spent() == [60_000, 10_000]


def test_above_the_item_limit_the_card_says_so(desk):
    """Research test 3: 2,000 boxes are offered, the owner never wants more than 1,000."""
    desk.rule("ask", limit_quantities={BOXES: "1000"})

    assert desk.request(boxes=1_000).card["over_limit"] == []
    assert desk.request(boxes=2_000).card["over_limit"] == [
        "Gift box: 2,000 pcs is above your limit of 1,000 pcs."
    ]


def test_an_employee_without_the_tool_is_refused(desk):
    member = desk.crew.hire("finance_manager")
    task_id = desk.crew.task(member)

    assert execute_task(task_id) == "needs help"
    assert reload(task_id).status_reason == "This employee may not do that."
    assert db.session.scalars(select(Approval)).all() == []


def test_arguments_that_are_not_true_today_never_reach_the_owner(desk):
    desk.price = 1_100

    assert desk.request() is None
    [task] = db.session.scalars(select(Task)).all()
    assert (task.status, task.status_reason) == ("needs_help", "The price of a box changed.")


def test_a_worker_that_lost_its_claim_does_nothing(desk):
    """Also with a rule that would let it act."""
    desk.rule("allow")
    task_id = desk.crew.task(desk.member)

    def lose_the_claim(context):
        db.session.execute(update(Task).where(Task.id == task_id).values(attempts=9))
        db.session.commit()
        desk.ask(context)

    desk.crew.work = lose_the_claim

    assert execute_task(task_id) == "too late"
    assert desk.spent() == []
    assert db.session.scalars(select(Approval)).all() == []


# --- S4-06: decisions -----------------------------------------------------------------------


def test_approving_does_exactly_what_was_shown(desk):
    approval = desk.request()
    desk.decide(approval, "approve")

    assert desk.spent() == [10_000]
    task = reload(approval.task_id)
    assert (task.status, task.result["headline"]) == ("done", "Bought 10 boxes.")
    assert (approval.status, approval.decided_by) == ("approved", "1")
    assert approval.outcome == {"headline": "Bought 10 boxes."}
    logged = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "approval.approved")
    ).one()
    assert (logged.actor_kind, logged.actor_id) == ("user", "1")
    assert logged.details["action"] == approval.action
    assert logged.details["amount_minor"] == 10_000


def test_approving_twice_acts_once(desk):
    approval = desk.request()

    assert [desk.decide(approval, "approve").status for _ in range(3)] == ["approved"] * 3
    assert desk.spent() == [10_000]


def test_approving_twice_at_the_same_moment_acts_once(app, desk):
    for _ in range(5):
        approval_id, before = desk.request(boxes=1).id, len(desk.spent())
        db.session.remove()
        answers = at_once(app, desk.company_id, approval_id, ["approve"] * 4)

        assert answers == ["approved"] * 4
        assert len(desk.spent()) == before + 1


def test_approve_and_reject_at_the_same_moment_give_one_answer(app, desk):
    for _ in range(5):
        approval_id, before = desk.request(boxes=1).id, len(desk.spent())
        db.session.remove()
        answers = at_once(app, desk.company_id, approval_id, ["approve", "reject"])

        assert "already_decided" in answers
        assert len(desk.spent()) == before + ("approved" in answers)


@pytest.mark.parametrize(
    ("decision", "reason", "told"),
    [
        ("reject", None, "You said no. Nothing was done."),
        ("reject", "Too much", 'You said no: "Too much". Nothing was done.'),
        ("change", "Only five", 'You asked for a change: "Only five". Nothing was done.'),
    ],
)
def test_rejecting_or_changing_does_nothing(desk, decision, reason, told):
    approval = desk.request()
    desk.decide(approval, decision, reason=reason)

    assert desk.spent() == []
    task = reload(approval.task_id)
    assert (task.status, task.status_reason) == ("cancelled", told)
    assert (approval.status, approval.outcome, approval.reason) == (
        {"reject": "rejected", "change": "changed"}[decision],
        None,
        reason,
    )
    with pytest.raises(AppError) as refused:
        desk.decide(approval, "approve")
    assert refused.value.code == "already_decided"
    assert desk.spent() == []


def test_a_change_needs_words(desk):
    approval = desk.request()

    with pytest.raises(AppError, match="should be different"):
        desk.decide(approval, "change", reason="  ")
    assert approval.status == "pending"


def test_when_the_action_fails_nothing_is_saved_and_the_request_still_waits(desk):
    approval = desk.request()
    approval_id, task_id = approval.id, approval.task_id
    desk.breaks = True

    with pytest.raises(AppError, match="second half failed"):
        desk.decide(approval, "approve")

    db.session.expire_all()
    assert desk.spent() == []
    assert db.session.get_one(Approval, approval_id).status == "pending"
    assert reload(task_id).status == "waiting_approval"
    desk.breaks = False
    desk.decide(approval, "approve")
    assert desk.spent() == [10_000]


@pytest.mark.parametrize("kind", ["member", "system"])
def test_no_employee_can_approve(desk, kind):
    approval = desk.request()

    with pytest.raises(ForbiddenError):
        actor = Actor(kind=kind, id=str(desk.member.id))
        decide(desk.company_id, approval.id, "approve", actor=actor)
    assert desk.spent() == []


def test_a_request_nobody_answers_closes_after_a_week(desk):
    approval = desk.request()

    assert close_unanswered(now_utc() + timedelta(days=6, hours=23)) == 0
    assert run_tick(now_utc() + timedelta(days=7, minutes=1)).expired == 1

    assert reload(approval.task_id).status == "cancelled"
    assert (approval.status, desk.spent()) == ("expired", [])
    with pytest.raises(AppError, match="nobody answered"):
        desk.decide(approval, "approve")


def test_too_late_also_before_the_tick_came(desk):
    approval = desk.request()
    db.session.execute(update(Approval).values(expires_at=now_utc() - timedelta(seconds=1)))
    db.session.commit()

    with pytest.raises(AppError, match="nobody answered"):
        desk.decide(approval, "approve")
    assert desk.spent() == []


def test_the_task_holds_no_worker_while_the_owner_thinks(desk):
    approval = desk.request()

    assert claim_task(approval.task_id) is None
    assert run_tick(now_utc() + timedelta(days=1)).recovered == 0
    assert db.session.scalar(select(func.count()).select_from(Approval)) == 1


def test_events_about_requests_carry_no_amounts(desk):
    desk.decide(desk.request(), "approve")

    rows = db.session.scalars(select(Event).where(Event.type.startswith("approval."))).all()
    assert len(rows) == 2
    assert {key for row in rows for key in row.payload} == {"approval_id", "task_id"}


# --- S4-07: checking again ------------------------------------------------------------------


def test_a_price_that_changed_stops_the_action(desk):
    approval = desk.request()
    desk.price = 1_200

    assert desk.decide(approval, "approve").status == "outdated"
    assert approval.reason == "The price of a box changed."
    task = reload(approval.task_id)
    assert task.status == "needs_help"
    assert task.status_reason == "The price of a box changed. Nothing was done."
    assert desk.spent() == []


def test_less_money_than_the_card_said_stops_the_action(desk):
    approval = desk.request()
    desk.pay_rent(95_000)

    assert desk.decide(approval, "approve").status == "outdated"
    assert "₹50 is missing now" in approval.reason
    assert desk.spent() == [95_000]


def test_customers_money_that_came_in_does_not_count_as_ours(desk):
    """Research test 31: the advance is in the bank, but not free to spend."""
    customer = desk.customer()
    ledger.record_advance(
        desk.company_id,
        500_000,
        contact_id=customer,
        on=desk.day,
        description="Paid before delivery",
        actor=USER,
    )

    money = desk.request(boxes=200).card["money"]

    assert (money["cash_minor"], money["held_minor"]) == (600_000, 500_000)
    assert (money["left_minor"], money["verdict"]) == (-100_000, "short")


def test_a_purchase_the_card_already_called_too_big_may_be_approved(desk):
    """The owner saw that the money is missing, and decides."""
    approval = desk.request(boxes=200)
    assert approval.card["money"]["verdict"] == "short"

    assert desk.decide(approval, "approve").status == "approved"


def test_work_that_can_plan_again_makes_a_new_request(desk):
    register_task_kinds(TaskKind(KIND, desk.crew._run, plans_again=True))
    approval = desk.request()
    desk.price = 1_200
    desk.decide(approval, "approve")

    task = reload(approval.task_id)
    assert task.status == "ready"
    assert task.checkpoint == {"round": 2, "note": None, "why": "The price of a box changed."}
    assert desk.crew.sent[-1] == (task.id, "interactive")
    desk.price = 1_000
    execute_task(task.id)
    rows = db.session.execute(select(Approval.round, Approval.status).order_by(Approval.round))
    assert [tuple(row) for row in rows] == [(1, "outdated"), (2, "pending")]


def test_changes_do_not_go_on_for_ever(desk):
    register_task_kinds(TaskKind(KIND, desk.crew._run, takes_changes=True))
    approval = desk.request()
    for _ in range(3):
        desk.decide(approval, "change", reason="Again")
        execute_task(approval.task_id)
        approval = db.session.scalars(select(Approval).order_by(Approval.round.desc())).first()

    assert approval.round == 3
    assert reload(approval.task_id).status == "cancelled"


def test_a_new_rule_closes_the_requests_it_forbids(desk):
    approval = desk.request()
    desk.rule("report")
    # A milder rule does not act on its own
    assert (reload(approval.task_id).status, desk.spent()) == ("waiting_approval", [])

    desk.rule("refuse")

    db.session.refresh(approval)
    assert (approval.status, reload(approval.task_id).status) == ("withdrawn", "cancelled")


def test_a_new_rule_does_not_touch_what_is_done(desk):
    approval = desk.request()
    desk.decide(approval, "approve")
    desk.rule("refuse")

    db.session.refresh(approval)
    assert (approval.status, desk.spent()) == ("approved", [10_000])
