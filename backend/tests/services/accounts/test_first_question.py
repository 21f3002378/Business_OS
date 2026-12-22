"""S30-02: the AI question comes first; a yes is recorded before anything is read."""

import json

import pytest
from plans import Aditi, execute_task
from sqlalchemy import select
from test_agreement import TERMS

from app.core.errors import AppError
from app.engine.catalog.paths import catalog_dir
from app.extensions import db
from app.models.history import AuditEntry
from app.services.accounts.agreement import agreement_of
from app.services.work import drafts
from conftest import make_user

TEXT = "We are a small video editing company. We edit reels for clients and send files."


@pytest.fixture
def aditi(app, ctx, tmp_path, monkeypatch) -> Aditi:
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes["providers"]["fake"]["terms"] = TERMS
    path = tmp_path / "routes.json"
    path.write_text(json.dumps(routes), "utf-8")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", "owner_agrees")
    return Aditi(make_user(app), monkeypatch)


def actions(company_id) -> list[str]:
    return list(
        db.session.scalars(select(AuditEntry.action).where(AuditEntry.company_id == company_id))
    )


def start(aditi, **more):
    return drafts.start_draft(
        aditi.user_id, TEXT, is_sample=False, by_hand=False, actor=aditi.actor, **more
    )[0]


def test_a_yes_at_the_start_lets_the_ai_read(aditi):
    company = start(aditi, ai_reads=True, terms_version=TERMS["version"])

    assert agreement_of(company.id).agreed
    plan = drafts.get_plan(company.id)
    assert plan.by_hand is False
    assert plan.task_id is not None
    assert actions(company.id).count("company.ai_agreement_given") == 1


def test_a_yes_is_not_written_a_second_time_at_create(aditi):
    company = start(aditi, ai_reads=True, terms_version=TERMS["version"])
    seen = drafts.look_at(company.id)
    execute_task(seen.plan.task_id)
    if drafts.look_at(company.id).state == "questions":
        drafts.answer(company.id, {})
    created = aditi.create(drafts.look_at(company.id), ai_reads=True)

    assert actions(created.id).count("company.ai_agreement_given") == 1


@pytest.mark.parametrize("answer", [None, False])
def test_no_answer_goes_by_hand_and_writes_nothing(aditi, answer):
    company = drafts.start_draft(
        aditi.user_id,
        TEXT,
        is_sample=False,
        by_hand=answer is False,
        actor=aditi.actor,
        ai_reads=answer,
    )[0]

    assert not agreement_of(company.id).agreed
    assert drafts.get_plan(company.id).by_hand is True
    assert drafts.get_plan(company.id).task_id is None
    assert "company.ai_agreement_given" not in actions(company.id)


def test_an_old_text_makes_nothing(aditi):
    with pytest.raises(AppError) as error:
        start(aditi, ai_reads=True, terms_version=TERMS["version"] + 5)

    assert error.value.code == "text_changed"
    assert drafts.list_drafts(aditi.user_id) == []


def test_a_sample_ignores_the_answer(aditi):
    company = drafts.start_draft(
        aditi.user_id,
        TEXT,
        is_sample=True,
        by_hand=False,
        actor=aditi.actor,
        ai_reads=True,
        terms_version=1,
    )[0]

    assert "company.ai_agreement_given" not in actions(company.id)
