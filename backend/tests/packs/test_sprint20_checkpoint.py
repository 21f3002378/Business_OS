"""S20-09: the checkpoint of sprint 20, played from the owner's side."""

from __future__ import annotations

from datetime import date, timedelta

from studio import USER

from app.packs.client_work import following_up, repeating
from app.services.records.contacts import create_contact
from conftest import csrf_headers, login


def test_a_login_chooses_hindi_and_it_comes_back(app, client, owner_id):
    login(client)
    response = client.put(
        "/api/v1/me/language", json={"language": "hi"}, headers=csrf_headers(client)
    )
    assert response.status_code == 200
    assert client.get("/api/v1/me").get_json()["user"]["language"] == "hi"


def test_a_quote_paid_before_the_work_and_the_client_says_yes_per_part(studio):
    quote = studio.says(studio.quote(payment_way="before"))
    parts = studio.parts(quote)
    assert list(parts) == ["start"]
    assert parts["start"].client_ok_on is not None


def test_a_monthly_bill_comes_on_its_day_also_after_a_day_off(studio):
    who = create_contact(studio.company_id, name="Lakshmi Stores", kind="customer", actor=USER).id
    repeating.add_bill(
        studio.company_id, who, title="Support", amount_minor=500_000, day_of_month=5,
        starts_on=date(2026, 11, 1), actor=USER,
    )  # fmt: skip
    assert repeating.make_due(studio.company_id, date(2026, 12, 20)) == 2


def test_a_quote_without_an_answer_gets_a_text_after_a_week(studio):
    quote = studio.quote()
    day = quote.quoted_on
    assert following_up.ask_after_quotes(studio.company_id, day + timedelta(days=7)) == 1
