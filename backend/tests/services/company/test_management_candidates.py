"""S45-04: the list of possible proposals, made by code. The model only chooses from it later."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta

import pytest
from sqlalchemy import select
from studio import USER

from app.core.history import Actor, audit
from app.extensions import db
from app.models.work import Workflow
from app.packs.client_work.models import Delivery
from app.services.company import management, people, team_health, teams
from app.services.company.management import RulesError
from app.services.company.team_health import Signal
from app.services.work.tasks import now_utc
from conftest import make_company


def _week(company_id, *signals: Signal, before: int = 0):
    """Signals as ``week_signals`` gives them, and the numbered facts written from them."""
    entries = [asdict(each) | {"before": before if each.days == 7 else None} for each in signals]
    entries += [
        asdict(each) | {"before": None}
        for each in team_health.signals_of(company_id, *_days(company_id))
        if each.key.startswith("has_department:")
    ]
    return team_health.numbered(team_health.health_facts(company_id, entries)), entries


def _days(company_id):
    week = team_health.week_of(company_id)
    return week.first, week.last


def _support_signals():
    return [Signal("sales", "unanswered", 5, 9, value=3)]


def _late_answers(value: int, count: int = 3, of: int = 4) -> Signal:
    return Signal(
        None,
        "quotes_late_answer",
        count,
        of,
        days=0,
        target="quote.follow_up_after_days",
        value=value,
    )


def test_the_social_media_team_is_a_candidate_for_a_studio_with_finished_work_and_no_marketing(
    studio,
):
    for _ in range(5):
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

    week = team_health.health_of_week(studio.company_id)
    found = management.candidates(studio.company_id, week["facts"], week["signals"])
    social = next(each for each in found if each.target == "social_media")
    assert social.kind == "add_team" and social.title == "Add the social media team"
    assert social.credits_a_month == teams.credits_a_month(studio.company_id, "social_media")
    said = {fact["id"]: fact["text"] for fact in week["facts"]}
    # Version 2 asks only for finished work: a set-up team is left out by its state (S46-01)
    assert sorted(said[key] for key in social.facts) == [
        "Orders finished in the last 90 days: 5.",
        "The company has no Marketing department.",
    ]
    assert [each.id for each in found] == [f"C{n}" for n in range(1, len(found) + 1)]


def test_a_team_whose_needs_are_missing_is_not_a_candidate(app, ctx, owner_id):
    # No client work pack: the support team cannot work here, whatever the week says
    plain = make_company(app, owner_id, name="Plain firm", template_key="generic_business")
    facts, signals = _week(plain, *_support_signals())
    assert not teams.team_state(plain, "support").needs_met
    assert "support" not in {each.target for each in management.candidates(plain, facts, signals)}

    studio = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    facts, signals = _week(studio, *_support_signals())
    support = next(
        each for each in management.candidates(studio, facts, signals) if each.target == "support"
    )
    assert support.title == "Add the support team"
    # A target with an open card already is left out too
    left = management.candidates(studio, facts, signals, open_targets={"support"})
    assert "support" not in {each.target for each in left}


def test_not_now_keeps_a_target_out_for_four_weeks(app, ctx, owner_id, monkeypatch):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    facts, signals = _week(company_id, *_support_signals())
    audit(company_id, management.NOT_NOW, actor=USER, details={"target": "support"})
    db.session.commit()
    start = now_utc()

    def targets(days: int) -> set[str]:
        monkeypatch.setattr(management, "now_utc", lambda: start + timedelta(days=days))
        return {each.target for each in management.candidates(company_id, facts, signals)}

    assert "support" not in targets(0)
    assert "support" not in targets(27)
    assert "support" in targets(29)


def _setting(company_id, value: int, **more):
    facts, signals = _week(company_id, _late_answers(value, **more))
    return next(
        (
            each
            for each in management.candidates(company_id, facts, signals)
            if each.kind == "change_setting"
        ),
        None,
    )


def test_change_setting_works_out_the_new_value_within_its_bounds(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    # Never set: the process uses 7 days
    found = _setting(company_id, 12)
    assert found.target == "quote.follow_up_after_days"
    assert found.value == {"before": 7, "after": 12}
    assert found.title == "Follow up quotes after 12 days instead of 7"
    # Most clients took 90 days: the setting goes only as far as 60
    assert _setting(company_id, 90).value == {"before": 7, "after": 60}
    assert _setting(company_id, 0).value == {"before": 7, "after": 1}
    # The same number, or not most answers late: nothing to change
    assert _setting(company_id, 7) is None
    assert _setting(company_id, 12, count=2, of=4) is None

    row = db.session.scalar(
        select(Workflow).where(Workflow.company_id == company_id, Workflow.key == "quote")
    )
    row.definition = row.definition | {"settings": {"follow_up_after_days": 20}}
    db.session.commit()
    assert _setting(company_id, 12).value == {"before": 20, "after": 12}


def test_every_candidate_cites_at_least_one_fact_and_names_no_one(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    people.add_person(
        company_id,
        name="Farah Khan",
        title="Designer",
        department_id=None,
        reports_to_id=None,
        skills=[],
        actor=Actor.system(),
    )
    db.session.commit()
    facts, signals = _week(
        company_id,
        *_support_signals(),
        _late_answers(12),
        Signal(None, "records_90d", 40, days=0, value=90),
        Signal(None, "finished_90d", 6, days=0, value=90),
    )
    found = management.candidates(company_id, facts, signals)
    ids = {fact["id"] for fact in facts}
    assert {"support", "social_media", "quote.follow_up_after_days"} <= {
        each.target for each in found
    }
    for each in found:
        assert each.facts and set(each.facts) <= ids
        said = f"{each.title} {each.about}"
        assert "Farah" not in said and "Khan" not in said and "Banyan" not in said
    # With no fact to cite, nothing may be proposed
    assert management.candidates(company_id, [], signals) == []


def test_rules_file_refuses_an_unknown_fact_or_kind(app):
    with app.app_context():
        assert management.rules()
        data = team_health.words()
        good = data["rules"][0]
        with pytest.raises(RulesError, match="there is no fact 'moon_phase'"):
            management.check_rules(
                {"rules": [good | {"when": [{"fact": "moon_phase", "above": 1}]}]}
            )
        with pytest.raises(RulesError, match="there is no kind 'hire_everyone'"):
            management.check_rules({"rules": [good | {"kind": "hire_everyone"}]})
        with pytest.raises(RulesError, match="there is no team 'circus'"):
            management.check_rules({"rules": [good | {"team": "circus"}]})
        with pytest.raises(RulesError, match="cannot be changed"):
            management.check_rules(
                {"rules": [data["rules"][-1] | {"setting": "quote.colour_of_paper"}]}
            )
