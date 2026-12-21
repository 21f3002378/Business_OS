"""Sprint 22: Home never says "nothing needs you" beside "0 days of stock left"."""

import pytest
from studio import USER

from app.core.key_numbers import KeyNumberValue, get_key_number
from app.services.company.companies import get_company
from app.services.talk import overview, talk
from app.services.work import asking
from conftest import make_company


@pytest.fixture
def company_id(app, ctx, owner_id):
    return make_company(app, owner_id, template_key="product_maker")


class _Fixed:
    def __init__(self, number, value):
        self.key, self.value = number.key, value

    def calculate(self, company):
        return self.value


def answering(monkeypatch, value):
    number = get_key_number("stock_days_left")
    monkeypatch.setattr(overview, "get_key_number", lambda key: _Fixed(number, value))


def lasting(monkeypatch, days):
    answering(monkeypatch, KeyNumberValue(days, "", subject="Glass jars"))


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
    answering(monkeypatch, KeyNumberValue(None))
    assert overview.runs_out(get_company(company_id)) is None


def test_nothing_is_told_while_a_restock_is_under_way(company_id, monkeypatch, sent_jobs):
    lasting(monkeypatch, 0)
    found = overview.runs_out(get_company(company_id))
    asking.ask(company_id, found.member_id, found.type, actor=USER)
    assert overview.runs_out(get_company(company_id)) is None
