"""S16-03: the one question at the start of a real company, and its answer in the audit log."""

import json

import pytest
from plans import Aditi
from sqlalchemy import select
from test_agreement import TERMS

from app.engine.catalog.paths import catalog_dir
from app.models.history import AuditEntry
from app.services.accounts.agreement import agreement_of
from app.services.work import drafts
from conftest import make_user


@pytest.fixture
def aditi(app, ctx, tmp_path, monkeypatch) -> Aditi:
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes["providers"]["fake"]["terms"] = TERMS
    path = tmp_path / "routes.json"
    path.write_text(json.dumps(routes), "utf-8")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", "owner_agrees")
    return Aditi(make_user(app), monkeypatch)


def real(aditi):
    seen = aditi.read(by_hand=True, is_sample=False)
    return aditi.answer(seen, "line:makes")


def test_a_yes_at_the_start_is_the_agreement(aditi):
    seen = real(aditi)
    company = aditi.create(seen, ai_reads=True)

    assert agreement_of(company.id).agreed
    actions = db_actions(company.id)
    assert actions.count("company.ai_agreement_given") == 1


@pytest.mark.parametrize("answer", [False, None])
def test_no_answer_or_a_no_is_not_an_agreement(aditi, answer):
    company = aditi.create(real(aditi), ai_reads=answer)

    assert not agreement_of(company.id).agreed
    assert "company.ai_agreement_given" not in db_actions(company.id)


def test_the_plan_asks_only_a_real_company(aditi):
    real_plan = real(aditi)
    sample = Aditi.read(aditi, by_hand=True, is_sample=True)

    assert drafts.look_at(real_plan.company.id).company.is_sample is False
    assert sample.company.is_sample


def db_actions(company_id) -> list[str]:
    from app.extensions import db

    return list(
        db.session.scalars(select(AuditEntry.action).where(AuditEntry.company_id == company_id))
    )
