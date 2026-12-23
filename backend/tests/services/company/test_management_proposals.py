"""S45-05, S45-06: the weekly look keeps open cards with code's reasons, and only the owner's
press changes the company. The stand-in model only; no real model is called."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select
from studio import CAFE, USER

from app.core.errors import AppError
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import UserText
from app.extensions import db
from app.models.history import AuditEntry
from app.models.management import ManagementProposal
from app.models.org import Member
from app.models.work import Task, Trigger, Workflow
from app.packs.client_work.models import Delivery
from app.services.company import management, team_health, team_setup
from app.workforce import management as weekly
from conftest import make_company


def finished_orders(studio, count: int = 5) -> None:
    """Orders delivered lately: the week points to the social media team."""
    for _ in range(count):
        quote = studio.says(studio.quote())
        db.session.add(
            Delivery(
                company_id=studio.company_id,
                quote_id=quote.id,
                round=1,
                text="Here it is.",
                state="ok",
                sent_on=studio.day - timedelta(days=3),
                answered_on=studio.day - timedelta(days=2),
                data_origin="generated",
            )
        )
    db.session.commit()


class Aditi:
    """The stand-in CEO: reads the facts and candidates she is given, answers as the test says."""

    def __init__(self, monkeypatch, choose=None) -> None:
        self.asked: list[dict] = []
        self.texts: list[str] = []
        self.choose = choose or self.social_media
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self.answer))

    @staticmethod
    def social_media(given):
        found = next(c for c in given["candidates"] if c["title"] == "Add the social media team")
        return {"picks": [{"candidate": found["id"], "because": found["facts"]}]}

    def answer(self, request, route):
        first = next(each for each in request.messages if isinstance(each, UserText))
        self.texts.append("\n".join(m.text for m in request.messages if isinstance(m, UserText)))
        given = json.loads(first.text.split("The facts:\n", 1)[1])
        self.asked.append(given)
        return self.choose(given)


def run_week(company_id, sent_jobs) -> Task:
    lead, _ = weekly.start_now(company_id, actor=USER)
    db.session.commit()
    while sent_jobs:
        execute_task(sent_jobs.pop(0)[0])
    return db.session.scalars(
        select(Task).where(Task.id == lead.id).execution_options(populate_existing=True)
    ).one()


def cards(company_id, state: str | None = None) -> list[ManagementProposal]:
    query = select(ManagementProposal).where(ManagementProposal.company_id == company_id)
    if state:
        query = query.where(ManagementProposal.state == state)
    return list(
        db.session.scalars(
            query.order_by(ManagementProposal.seq).execution_options(populate_existing=True)
        )
    )


def counts(company_id) -> dict[str, int]:
    """How many rows each company table holds."""
    found = {}
    for table in db.metadata.sorted_tables:
        if "company_id" in table.columns:
            found[table.name] = db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == company_id)
            )
    return found


# Work records: the run, its tasks and steps, credits, events, the log and the cards
WORK_RECORDS = {
    "tasks",
    "task_dependencies",
    "playbook_runs",
    "runs",
    "run_steps",
    "credit_entries",
    "events",
    "audit_log",
    "management_proposals",
}


def test_the_whole_week_changes_nothing_but_work_records(studio, monkeypatch):
    finished_orders(studio)
    # What the orders started is done first: only the week's own work counts
    studio.work()
    aditi = Aditi(monkeypatch)
    before = counts(studio.company_id)
    lead = run_week(studio.company_id, studio.sent_jobs)

    assert lead.status == "done", lead.status_reason
    after = counts(studio.company_id)
    changed = {name for name in after if after[name] != before[name]}
    assert changed <= WORK_RECORDS, changed - WORK_RECORDS
    [card] = cards(studio.company_id)
    assert (card.kind, card.target, card.state) == ("add_team", "social_media", "open")
    assert card.title == "Add the social media team" and card.by_code is False
    assert sorted(card.reasons) == [
        "Orders finished in the last 90 days: 5.",
        "The company has no Marketing department.",
    ]
    assert card.task_id == lead.id and card.week_of == date(2026, 12, 14)
    assert lead.result["proposal_ids"] == [str(card.id)]
    assert lead.result["headline"] == "1 proposal this week."
    proposed = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == management.PROPOSED)
    ).one()
    assert proposed.details["targets"] == ["social_media"]
    assert len(aditi.asked) == 1


def test_the_model_sees_no_name_no_amount_and_no_row(studio, monkeypatch):
    finished_orders(studio)
    aditi = Aditi(monkeypatch)
    run_week(studio.company_id, studio.sent_jobs)
    [text] = aditi.texts
    for word in (CAFE, "Farah", "₹", "12000", "12,000", "1,20,000", str(studio.company_id)):
        assert word not in text, word
    given = aditi.asked[0]
    assert set(given) == {"facts", "candidates", "language"}
    assert all(set(each) == {"id", "text"} for each in given["facts"])
    assert len(given["facts"]) <= 12 and len(given["candidates"]) <= 8


def test_a_candidate_outside_the_list_gets_one_correction_then_codes_own_choice(
    studio, monkeypatch
):
    finished_orders(studio)
    aditi = Aditi(monkeypatch, lambda given: {"picks": [{"candidate": "C9", "because": ["F1"]}]})
    lead = run_week(studio.company_id, studio.sent_jobs)
    # The first answer and one correction round
    assert len(aditi.texts) == 2 and "Your answer has mistakes" in aditi.texts[1]
    found = cards(studio.company_id)
    assert found and all(card.by_code for card in found) and len(found) <= 3
    assert "social_media" in {card.target for card in found}
    assert lead.result["by_code"] is True


def test_a_reason_that_is_not_the_candidates_fact_is_refused(studio, monkeypatch):
    finished_orders(studio)

    def foreign(given):
        social = next(c for c in given["candidates"] if c["title"] == "Add the social media team")
        other = [f["id"] for f in given["facts"] if f["id"] not in social["facts"]]
        return {"picks": [{"candidate": social["id"], "because": other[:1] or ["F99"]}]}

    aditi = Aditi(monkeypatch, foreign)
    run_week(studio.company_id, studio.sent_jobs)
    assert "are not facts of" in aditi.texts[1]
    assert all(card.by_code for card in cards(studio.company_id))


def test_at_most_three_picks_are_kept(studio, monkeypatch):
    finished_orders(studio)

    def everything(given):
        picks = [{"candidate": c["id"], "because": c["facts"]} for c in given["candidates"]]
        return {"picks": picks * 2}

    Aditi(monkeypatch, everything)
    run_week(studio.company_id, studio.sent_jobs)
    assert 1 <= len(cards(studio.company_id)) <= 3


def test_an_empty_week_keeps_no_card(app, ctx, owner_id, sent_jobs, monkeypatch):
    company_id = make_company(app, owner_id, name="Quiet firm", template_key="generic_business")
    aditi = Aditi(monkeypatch)
    lead = run_week(company_id, sent_jobs)
    assert lead.status == "done", lead.status_reason
    assert cards(company_id) == [] and aditi.asked == []
    assert lead.result["headline"] == "Nothing to propose this week."


def test_keep_writes_open_cards_and_makes_older_ones_of_the_same_target_outdated(
    studio, monkeypatch
):
    finished_orders(studio)
    old = ManagementProposal(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        week_of=date(2026, 12, 7),
        kind="add_team",
        target="social_media",
        title="Add the social media team",
        reasons=["An older reason."],
        state="open",
        data_origin="generated",
    )
    db.session.add(old)
    db.session.commit()
    Aditi(monkeypatch)
    run_week(studio.company_id, studio.sent_jobs)
    states = {card.id: card.state for card in cards(studio.company_id)}
    assert states.pop(old.id) == "outdated"
    assert list(states.values()) == ["open"]


def test_an_open_card_of_this_week_is_not_proposed_again(studio, monkeypatch):
    finished_orders(studio)
    Aditi(monkeypatch)
    run_week(studio.company_id, studio.sent_jobs)
    week = team_health.week_of(studio.company_id).monday
    assert management.open_targets(studio.company_id, week) == {"social_media"}


def test_a_real_company_without_the_ai_agreement_is_not_sent(
    app, ctx, owner_id, sent_jobs, monkeypatch
):
    company_id = make_company(
        app, owner_id, name="Real Studio", template_key="service_firm", is_sample=False
    )
    aditi = Aditi(monkeypatch)
    # A candidate, so that only the agreement stands between the facts and the model
    monkeypatch.setattr(
        management,
        "candidates",
        lambda *args, **kwargs: [
            management.Candidate("C1", "add_team", "social_media", "Add", "", ["F1"], 0, 0)
        ],
    )
    run_week(company_id, sent_jobs)
    propose = db.session.scalars(
        select(Task).where(Task.company_id == company_id, Task.type == management_work())
    ).one()
    assert propose.status == "needs_help" and "The AI may not read" in propose.status_reason
    assert aditi.asked == [] and cards(company_id) == []


def management_work() -> str:
    return weekly.WORK


# --- The owner's presses ------------------------------------------------------------------


def card_of(company_id, kind: str, target: str, value=None) -> ManagementProposal:
    row = ManagementProposal(
        id=uuid.uuid4(),
        company_id=company_id,
        week_of=date(2026, 12, 14),
        kind=kind,
        target=target,
        value=value,
        title=f"Card for {target}",
        reasons=["A reason with 3 in it."],
        state="open",
        data_origin="generated",
    )
    db.session.add(row)
    db.session.commit()
    return row


def schedule_rule(company_id) -> Trigger:
    return db.session.scalars(
        select(Trigger)
        .where(
            Trigger.company_id == company_id,
            Trigger.kind == "schedule",
            Trigger.enabled.is_(True),
            Trigger.key != "management.weekly",
        )
        .order_by(Trigger.key)
    ).first()


def test_do_switch_and_setting_call_the_services_and_audit(studio):
    rule = schedule_rule(studio.company_id)
    switch = card_of(studio.company_id, "switch_off", rule.key)
    done = management.do(studio.company_id, switch.id, actor=USER)
    assert done["done"] and done["opens"] is None
    db.session.refresh(rule)
    assert rule.enabled is False and rule.target.get("off_by_owner")
    db.session.refresh(switch)
    assert switch.state == "done" and switch.decided_by == 1 and switch.decided_at
    assert switch.outcome == {"rule": rule.key, "enabled": False}

    setting = card_of(
        studio.company_id, "change_setting", "quote.follow_up_after_days", {"before": 7, "after": 5}
    )
    management.do(studio.company_id, setting.id, actor=USER)
    quote = db.session.scalars(
        select(Workflow).where(Workflow.company_id == studio.company_id, Workflow.key == "quote")
    ).one()
    db.session.refresh(quote)
    assert quote.definition["settings"]["follow_up_after_days"] == 5
    actions = list(
        db.session.scalars(
            select(AuditEntry.action).where(AuditEntry.company_id == studio.company_id)
        )
    )
    assert actions.count(management.DONE) == 2
    assert "trigger.switched" in actions and "workflow.setting_changed" in actions


def test_do_twice_is_refused(studio):
    rule = schedule_rule(studio.company_id)
    switch = card_of(studio.company_id, "switch_off", rule.key)
    management.do(studio.company_id, switch.id, actor=USER)
    with pytest.raises(AppError) as error:
        management.do(studio.company_id, switch.id, actor=USER)
    assert error.value.status == 409 and str(error.value) == management.ANSWERED
    db.session.rollback()
    with pytest.raises(AppError):
        management.not_now(studio.company_id, switch.id, actor=USER)


def test_add_team_is_done_only_after_add_these(studio):
    card = card_of(studio.company_id, "add_team", "social_media")
    opened = management.do(studio.company_id, card.id, actor=USER)
    assert opened == {
        "card": opened["card"],
        "opens": "team",
        "target": "social_media",
        "done": False,
    }
    db.session.refresh(card)
    assert card.state == "open"

    team = team_setup.card_of(studio.company_id, "social_media")
    rows = [{"key": row["key"], "kind": row["kind"], "name": ""} for row in team["rows"]]
    team_setup.apply(
        studio.company_id,
        "social_media",
        uuid.UUID(team["group_id"]),
        rows,
        actor=USER,
        proposal_id=card.id,
    )
    db.session.refresh(card)
    assert card.state == "done" and card.outcome["team"] == "social_media"


def test_a_post_card_is_done_with_its_add(studio):
    card = card_of(studio.company_id, "add_post", "editor")
    assert management.do(studio.company_id, card.id, actor=USER)["opens"] == "post"
    member = management.add_post(
        studio.company_id, "editor", kind="person", name="Kiran", proposal_id=card.id, actor=USER
    )
    db.session.refresh(card)
    assert card.state == "done" and card.outcome == {"member_id": str(member.id), "post": "editor"}
    # A card of another post cannot be closed by this add
    other = card_of(studio.company_id, "add_post", "analyst")
    with pytest.raises(AppError):
        management.add_post(
            studio.company_id,
            "support_person",
            kind="person",
            name="Manoj",
            proposal_id=other.id,
            actor=USER,
        )
    db.session.rollback()
    assert (
        db.session.scalar(
            select(func.count()).select_from(Member).where(Member.role_key == "support_person")
        )
        == 0
    )


def test_not_now_writes_the_target_and_keeps_it_out(studio):
    card = card_of(studio.company_id, "add_team", "support")
    answered = management.not_now(studio.company_id, card.id, actor=USER)
    assert answered["state"] == "not_now"
    row = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == management.NOT_NOW)
    ).one()
    assert row.details["target"] == "support"
    assert "support" in management.not_now_targets(studio.company_id, 4)
    assert management.open_cards(studio.company_id) == []


def test_later_keeps_the_card_open_under_the_others(studio):
    first = card_of(studio.company_id, "add_team", "support")
    second = card_of(studio.company_id, "add_post", "analyst")
    management.later(studio.company_id, second.id, actor=USER)
    found = management.open_cards(studio.company_id)
    assert [card["id"] for card in found] == [first.id, second.id]
    assert found[1]["later"] is True and found[0]["later"] is False
    assert found[0]["button"] == "Card for support"
    assert not management.not_now_targets(studio.company_id, 4)


def test_the_buttons_are_codes_words(studio):
    rule = schedule_rule(studio.company_id)
    card_of(studio.company_id, "switch_on", rule.key)
    card_of(studio.company_id, "change_setting", "quote.follow_up_after_days", {"after": 5})
    buttons = {card["kind"]: card["button"] for card in management.open_cards(studio.company_id)}
    assert buttons == {"switch_on": "Switch it on", "change_setting": "Change it to 5"}


def test_look_now_starts_once_a_day(studio):
    first, created = weekly.start_now(studio.company_id, actor=USER)
    db.session.commit()
    again, created_again = weekly.start_now(studio.company_id, actor=USER)
    assert created and not created_again and again.id == first.id


def test_the_card_words_name_no_amount(studio, monkeypatch):
    finished_orders(studio)
    Aditi(monkeypatch)
    run_week(studio.company_id, studio.sent_jobs)
    for card in management.open_cards(studio.company_id):
        said = " ".join([card["title"], *card["reasons"], card["button"]])
        assert "₹" not in said and CAFE not in said
