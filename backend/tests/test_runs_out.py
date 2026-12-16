"""Sprint 22: Home never says "nothing needs you" beside "0 days of stock left"."""

import pytest
from studio import USER

from app.packs.inventory import insights
from app.services import asking, overview, talk
from app.services.companies import get_company
from conftest import make_company


@pytest.fixture
def company_id(app, ctx, owner_id):
    return make_company(app, owner_id, template_key="product_maker")


def lasting(monkeypatch, days):
    monkeypatch.setattr(insights, "first_to_run_out", lambda company: (days, "Glass jars"))


def test_a_material_that_is_gone_is_told_with_whom_to_ask(company_id, monkeypatch):
    lasting(monkeypatch, 0)
    found = overview.runs_out(get_company(company_id))
    assert found is not None and found.material == "Glass jars"
    contact = next(c for c in talk.contacts(company_id) if c.id == found.member_id)
    assert contact.owner_contact


def test_nothing_is_told_while_there_is_stock_for_a_day(company_id, monkeypatch):
    lasting(monkeypatch, 1)
    assert overview.runs_out(get_company(company_id)) is None


def test_nothing_is_told_when_nothing_is_known(company_id, monkeypatch):
    monkeypatch.setattr(insights, "first_to_run_out", lambda company: None)
    assert overview.runs_out(get_company(company_id)) is None


def test_nothing_is_told_while_a_restock_is_under_way(company_id, monkeypatch, sent_jobs):
    lasting(monkeypatch, 0)
    found = overview.runs_out(get_company(company_id))
    asking.ask(company_id, found.member_id, found.type, actor=USER)
    assert overview.runs_out(get_company(company_id)) is None
