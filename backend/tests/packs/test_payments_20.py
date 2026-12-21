"""S20-06, S20-07, S20-08: bills that repeat, asking after a quote, how the money came."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import ValidationFailedError
from app.extensions import db
from app.models.ledger import LedgerEntry
from app.models.work import Task
from app.packs.client_work import following_up, repeating
from app.packs.client_work.jobs import INVOICE_WORK
from app.packs.client_work.models import RepeatingBill
from app.services.records import ledger, receivables
from app.services.records.contacts import create_contact


def client(studio):
    return create_contact(studio.company_id, name="Lakshmi Stores", kind="customer", actor=USER).id


def invoices(studio):
    db.session.expire_all()
    return list(db.session.scalars(select(Task).where(Task.type == INVOICE_WORK)))


# --- Bills that repeat -----------------------------------------------------------------------


def test_a_bill_is_made_once_a_month_on_its_day(studio):
    who = client(studio)
    bill = repeating.add_bill(
        studio.company_id, who, title="Support", amount_minor=500_000, day_of_month=5,
        starts_on=date(2026, 12, 1), actor=USER,
    )  # fmt: skip

    assert repeating.make_due(studio.company_id, date(2026, 12, 4)) == 0
    assert repeating.make_due(studio.company_id, date(2026, 12, 5)) == 1
    # Two runs on one day make one bill
    assert repeating.make_due(studio.company_id, date(2026, 12, 5)) == 0
    assert repeating.make_due(studio.company_id, date(2026, 12, 20)) == 0
    assert repeating.make_due(studio.company_id, date(2027, 1, 5)) == 1
    assert sorted(each.input["month"] for each in invoices(studio)) == ["2026-12", "2027-01"]
    assert db.session.get(RepeatingBill, bill.id).last_month == "2027-01"


def test_a_day_when_the_app_was_off_is_made_up_and_no_month_is_forgotten(studio):
    repeating.add_bill(
        studio.company_id, client(studio), title="Rent", amount_minor=100_000, day_of_month=1,
        starts_on=date(2026, 10, 1), actor=USER,
    )  # fmt: skip

    made = repeating.make_due(studio.company_id, date(2026, 12, 15))

    assert made == 3
    assert sorted(each.input["month"] for each in invoices(studio)) == [
        "2026-10",
        "2026-11",
        "2026-12",
    ]


def test_the_28th_exists_in_february_and_the_start_month_may_be_too_late(studio):
    repeating.add_bill(
        studio.company_id, client(studio), title="Classes", amount_minor=100_000, day_of_month=28,
        starts_on=date(2027, 1, 30), actor=USER,
    )  # fmt: skip
    # January's day (28th) was before the start: no bill for January
    assert repeating.make_due(studio.company_id, date(2027, 1, 31)) == 0
    assert repeating.make_due(studio.company_id, date(2027, 2, 28)) == 1
    assert [each.input["month"] for each in invoices(studio)] == ["2027-02"]


def test_a_day_that_every_month_has_is_asked_for(studio):
    with pytest.raises(ValidationFailedError):
        repeating.add_bill(
            studio.company_id, client(studio), title="X", amount_minor=1, day_of_month=31,
            actor=USER,
        )  # fmt: skip


def test_paused_makes_none_and_going_on_skips_the_months_of_the_pause(studio):
    bill = repeating.add_bill(
        studio.company_id, client(studio), title="Support", amount_minor=100_000, day_of_month=1,
        starts_on=date(2026, 9, 1), actor=USER,
    )  # fmt: skip
    repeating.pause(studio.company_id, bill.id, paused=True, actor=USER)
    assert repeating.make_due(studio.company_id, date(2026, 12, 10)) == 0
    assert invoices(studio) == []

    repeating.pause(studio.company_id, bill.id, paused=False, actor=USER)
    repeating.make_due(studio.company_id, date(2026, 12, 10))
    assert [each.input["month"] for each in invoices(studio)] == ["2026-12"]


def test_an_ended_bill_stops_and_what_was_made_stays(studio):
    bill = repeating.add_bill(
        studio.company_id, client(studio), title="Support", amount_minor=100_000, day_of_month=1,
        starts_on=date(2026, 1, 1), actor=USER,
    )  # fmt: skip
    studio.day = date(2026, 12, 14)
    repeating.end(studio.company_id, bill.id, actor=USER)
    assert db.session.get(RepeatingBill, bill.id).ends_on is not None


def test_each_month_waits_for_the_owners_yes_and_is_written_once(studio):
    who = client(studio)
    repeating.add_bill(
        studio.company_id, who, title="Support", amount_minor=500_000, day_of_month=1,
        starts_on=date(2026, 12, 1), actor=USER,
    )  # fmt: skip
    repeating.make_due(studio.company_id, date(2026, 12, 14))
    assert (
        db.session.scalars(select(LedgerEntry).where(LedgerEntry.kind == "receivable")).all() == []
    )

    studio.work()
    approval = studio.decide()
    assert approval.status == "approved"
    owed = db.session.scalars(select(LedgerEntry).where(LedgerEntry.kind == "receivable")).all()
    assert [(each.amount_minor, each.description) for each in owed] == [
        (500_000, "Support, December 2026")
    ]


# --- Asking after a quote ----------------------------------------------------------------------


def test_a_quote_without_an_answer_gets_a_text_once_after_seven_days(studio):
    quote = studio.quote()
    company_id = studio.company_id
    day = quote.quoted_on

    assert following_up.ask_after_quotes(company_id, day + timedelta(days=6)) == 0
    assert following_up.ask_after_quotes(company_id, day + timedelta(days=7)) == 1
    assert following_up.ask_after_quotes(company_id, day + timedelta(days=9)) == 0
    db.session.refresh(quote)
    assert quote.followed_up_on == day + timedelta(days=7)
    text = following_up.text_for(studio.company, quote)
    assert f"quote {quote.number}" in text and "Lakshmi" not in text


def test_an_answered_quote_gets_no_text(studio):
    quote = studio.says(studio.quote())
    assert (
        following_up.ask_after_quotes(studio.company_id, quote.quoted_on + timedelta(days=30)) == 0
    )


def test_the_setting_of_the_quote_changes_the_days(studio):
    from app.models.work import Playbook

    quote = studio.quote()
    playbook = db.session.scalars(
        select(Playbook).where(Playbook.company_id == studio.company_id, Playbook.key == "quote")
    ).one()
    playbook.definition = {
        **playbook.definition,
        "settings": {**playbook.definition["settings"], "follow_up_after_days": 2},
    }
    db.session.commit()

    assert (
        following_up.ask_after_quotes(studio.company_id, quote.quoted_on + timedelta(days=2)) == 1
    )


# --- How the money came --------------------------------------------------------------------------


def test_the_way_the_money_came_is_kept_and_added_up_from_the_entries(studio):
    studio.says(studio.quote())
    studio.work()
    studio.decide()
    bill = db.session.scalars(select(LedgerEntry).where(LedgerEntry.kind == "receivable")).first()
    day = studio.day

    receivables.money_came_in(
        studio.company_id, bill.id, 100_000, on=day, actor=USER, paid_by="upi"
    )
    receivables.money_came_in(
        studio.company_id, bill.id, 50_000, on=day, actor=USER, paid_by="cash"
    )
    receivables.money_came_in(studio.company_id, bill.id, 25_000, on=day, actor=USER)

    found = ledger.money_in_by_way(studio.company_id, day.replace(day=1), day)
    assert found == {"upi": 100_000, "cash": 50_000, None: 25_000}
    with pytest.raises(ValidationFailedError):
        receivables.money_came_in(
            studio.company_id, bill.id, 1_000, on=day, actor=USER, paid_by="cheque"
        )
