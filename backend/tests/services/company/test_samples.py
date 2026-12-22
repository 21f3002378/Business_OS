"""S29-02: a ready-made sample company is full, like the samples of ``demo-fresh``."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models.chat import ChatMessage
from app.models.contact import Contact
from app.models.ledger import LedgerEntry
from app.models.org import Member
from conftest import csrf_headers


def make(owner_client, template: str, *, sample: bool) -> str:
    response = owner_client.post(
        "/api/v1/companies",
        json={"name": "Trial Works", "template_key": template, "is_sample": sample},
        headers=csrf_headers(owner_client),
    )
    assert response.status_code == 201
    return response.get_json()["id"]


@pytest.mark.parametrize(
    "template", ["software_firm", "service_firm", "product_maker", "generic_business"]
)
def test_a_ready_made_sample_has_records_money_and_chat_lines(app, owner_client, template):
    company = make(owner_client, template, sample=True)
    with app.app_context():
        count = lambda model: db.session.scalar(  # noqa: E731
            select(func.count()).select_from(model).where(model.company_id == company)
        )
        assert count(Contact) > 0
        assert count(LedgerEntry) > 0
        assert count(ChatMessage) > 0
        # Not one lonely line: a product maker talks about its orders too (review 3)
        assert count(ChatMessage) >= 5


def test_the_software_sample_has_its_software_team(app, owner_client):
    company = make(owner_client, "software_firm", sample=True)
    with app.app_context():
        keys = set(db.session.scalars(select(Member.role_key).where(Member.company_id == company)))
        assert {"product_manager", "frontend_developer", "tester"} <= keys


def test_a_real_company_from_a_template_stays_empty(app, owner_client):
    company = make(owner_client, "software_firm", sample=False)
    with app.app_context():
        assert not db.session.scalar(
            select(func.count()).select_from(Contact).where(Contact.company_id == company)
        )


def test_a_software_sample_has_lines_in_a_department_room_too(app, owner_client):
    from app.models.chat import ChatRoom

    company = make(owner_client, "software_firm", sample=True)
    with app.app_context():
        kinds = set(
            db.session.scalars(
                select(ChatRoom.kind)
                .join(ChatMessage, ChatMessage.room_id == ChatRoom.id)
                .where(ChatMessage.company_id == company)
            )
        )
        assert "department" in kinds


def test_the_look_at_work_also_tells_aditi_who_pays_late(app, owner_client):
    """Review 3: 'what is open?' got "Nothing is late today" while a client was 14 days late."""
    from app.core.names import Names
    from app.packs.client_work import looks
    from app.services.company.companies import get_company

    company_id = make(owner_client, "service_firm", sample=True)
    with app.app_context():
        company = get_company(company_id)
        seen = looks.work(company, None, Names(company.id))

        assert seen.facts["morning_list"] == ["No work of the team is late today."]
        assert seen.facts["late_payments"]
        assert all(each["days_late"] > 0 for each in seen.facts["late_payments"])

        # The days are taught to the check, so a right answer is not sent back
        from app.core.fact_check import FactBook

        book = FactBook()
        seen.teach(book)
        first = seen.facts["late_payments"][0]
        assert first["days_late"] in book.about(first["who"]).days


def test_an_answer_that_says_nothing_is_late_is_sent_back_when_payments_are_late():
    """Review 3: the model copied "Nothing is late today." from its older answer."""
    from app.core.looks import Seen
    from app.workforce.talk import _nothing_late_but_late

    late = {"job_work": Seen({"late_payments": [{"who": "Client C", "days_late": 14}]})}
    calm = {"job_work": Seen({"morning_list": ["No work of the team is late today."]})}
    said = {"lines": ["Client C said yes.", "Nothing is late today."]}
    fine = {"lines": ["No work of the team is late today.", "Client C pays 14 days late."]}

    assert _nothing_late_but_late(said, late)
    assert not _nothing_late_but_late(fine, late)
    assert not _nothing_late_but_late(said, calm)
