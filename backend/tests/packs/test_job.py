"""S7-09, S7-10 and S7-12: from the client's yes to the last payment, and the reminder."""

import pytest
from studio import TODAY, USER, reading

from app.core.errors import AppError
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work import jobs
from app.packs.client_work.enquiries import progress_of
from app.packs.client_work.invoices import NOT_A_TAX_INVOICE
from app.packs.client_work.reconcile import check_jobs
from app.services.company.companies import get_company
from app.services.records import ledger
from app.services.records.receivables import late_payments

FIRST, SECOND, LAST = 38_333_00, 38_333_00, 38_334_00
SMALL = {"Logo": 2}


def stage(studio, quote):
    from app.packs.client_work.enquiries import get_enquiry

    enquiry = get_enquiry(studio.company_id, quote.enquiry_id)
    return progress_of(studio.company_id, [enquiry])[enquiry.id].stage


def problems(studio) -> list[str]:
    return [problem for check in check_jobs(studio.company_id) for problem in check.problems]


# --- The client's answer --------------------------------------------------------------------------


def test_a_yes_prepares_the_first_invoice_on_the_same_day(studio):
    quote = studio.quote()
    studio.days_later(3)
    studio.says(quote)

    parts = studio.parts(quote)
    assert (parts["start"].done_on, parts["middle"].done_on) == (studio.day, None)
    assert stage(studio, quote) == "job"
    [task] = studio.tasks("cw.invoice")
    assert task.assignee_id == studio.member("finance_manager").id
    assert task.title == "Invoice for Green Leaf Cafe, before the start"
    studio.asked.clear()
    studio.work()

    request = studio.request()
    assert request.summary == "Invoice for Green Leaf Cafe: ₹38,333, before the start."
    invoice = request.card["invoice"]
    assert (invoice["amount_minor"], invoice["pay_by"]) == (FIRST, "2026-12-31")
    assert NOT_A_TAX_INVOICE in invoice["text"]
    assert studio.asked == [], "an invoice costs no model call"
    # Nothing is owed before the owner says yes
    assert studio.money().owed_to_you_minor == 0


def test_a_second_yes_changes_nothing(studio):
    quote = studio.quote()
    studio.says(quote)
    studio.says(quote)
    assert len(studio.tasks("cw.invoice")) == 1
    with pytest.raises(AppError) as refused:
        studio.says(quote, "declined")
    assert refused.value.code == "already_answered"


def test_a_no_ends_it_and_a_new_quote_is_possible(studio):
    quote = studio.quote()
    studio.says(quote, "declined")
    assert stage(studio, quote) == "declined"
    assert studio.tasks("cw.invoice") == []
    with pytest.raises(AppError, match="Prepare a new quote"):
        studio.says(quote)

    from app.packs.client_work.enquiries import get_enquiry

    again = studio.quote(get_enquiry(studio.company_id, quote.enquiry_id))
    assert (again.number, again.status) == (2, "sent")


def test_a_quote_that_is_too_old_is_not_accepted_silently(studio):
    quote = studio.quote()
    studio.days_later(15)
    assert quote.valid_until == studio.day
    studio.days_later(1)
    with pytest.raises(AppError, match="was valid until 29 December") as refused:
        studio.says(quote)
    assert refused.value.code == "quote_too_old"
    assert studio.tasks("cw.invoice") == []

    assert studio.says(quote, even_if_late=True).status == "accepted"


# --- The parts ------------------------------------------------------------------------------------


def test_done_twice_counts_once_and_parts_come_in_order(studio):
    quote = studio.job()
    with pytest.raises(AppError, match="Another part comes first"):
        studio.done(quote, "end")
    studio.done(quote, "middle")
    studio.days_later(1)
    assert studio.done(quote, "middle").done_on == TODAY
    assert len(studio.tasks("cw.invoice")) == 2


def test_nothing_is_done_before_the_client_said_yes(studio):
    quote = studio.quote()
    with pytest.raises(AppError, match="not said yes"):
        studio.done(quote, "start")


# --- Invoices and money ---------------------------------------------------------------------------


def test_the_whole_job_from_the_yes_to_the_last_rupee(studio):
    quote = studio.job()
    approved = studio.invoice()
    assert approved.outcome["number"] == 1
    assert approved.outcome["text"].startswith("Invoice 1\nBanyan Studio\n14 December 2026")
    money = studio.money()
    assert (money.owed_to_you_minor, money.cash_minor, money.held_minor) == (FIRST, 0, 0)

    studio.pays(quote, "start")
    money = studio.money()
    assert (money.cash_minor, money.held_minor, money.yours_minor) == (FIRST, FIRST, 0)
    assert problems(studio) == []

    studio.done(quote, "middle")
    studio.invoice()
    studio.pays(quote, "middle")
    money = studio.money()
    assert (money.cash_minor, money.held_minor) == (FIRST + SECOND, FIRST)

    studio.done(quote, "end")
    money = studio.money()
    assert money.held_minor == 0, "the work is finished, so all of it is the owner's"
    studio.invoice()
    studio.pays(quote, "end")

    money = studio.money()
    assert (money.cash_minor, money.yours_minor, money.owed_to_you_minor) == (
        quote.total_minor,
        quote.total_minor,
        0,
    )
    assert stage(studio, quote) == "finished"
    assert [part.invoice_number for part in studio.parts(quote).values()] == [1, 2, 3]
    assert problems(studio) == []


def test_money_for_the_start_that_comes_after_the_end_is_not_held(studio):
    quote = studio.job(lines=SMALL)
    studio.invoice()
    studio.pays(quote, "start", 5_000_00)
    studio.done(quote, "end")
    assert studio.money().held_minor == 0

    studio.pays(quote, "start")
    money = studio.money()
    assert (money.cash_minor, money.held_minor) == (12_000_00, 0)
    assert problems(studio) == []


def test_an_invoice_for_the_start_approved_after_the_end_is_a_sale(studio):
    quote = studio.job(lines=SMALL)
    studio.work()
    first = studio.request()
    studio.done(quote, "end")
    studio.work()
    from app.services.work.approvals import decide

    decide(studio.company_id, first.id, "approve", actor=USER)
    studio.decide()
    studio.pays(quote, "start")
    assert studio.money().held_minor == 0
    assert problems(studio) == []


def test_approving_an_invoice_twice_at_once_gives_one_bill(app, studio):
    from desk import at_once

    quote = studio.job()
    studio.work()
    request_id = studio.request().id
    db.session.commit()

    assert at_once(app, studio.company_id, request_id, ["approve"] * 4) == ["approved"] * 4
    assert len(ledger.open_entries(studio.company_id, "receivable")) == 1
    assert studio.parts(quote)["start"].invoice_number == 1


def test_after_a_no_the_invoice_can_be_prepared_again_without_a_gap(studio):
    quote = studio.job()
    part = studio.parts(quote)["start"]
    studio.work()
    studio.decide("reject")
    assert studio.parts(quote)["start"].invoice_number is None

    first = jobs.prepare_invoice(studio.company_id, part.id, actor=USER)
    assert jobs.prepare_invoice(studio.company_id, part.id, actor=USER).id == first.id
    assert studio.invoice().outcome["number"] == 1
    with pytest.raises(AppError, match="Invoice 1 is there"):
        jobs.prepare_invoice(studio.company_id, part.id, actor=USER)


def test_an_invoice_for_work_that_is_not_done_is_refused(studio):
    quote = studio.job()
    with pytest.raises(AppError, match="not done yet"):
        jobs.prepare_invoice(studio.company_id, studio.parts(quote)["end"].id, actor=USER)


def test_numbers_go_on_over_several_clients(studio):
    studio.reads = [reading({"Logo": (1, "a logo")})]
    for client in ("A", "B", "C"):
        quote = studio.job(enquiry=studio.enquiry("We need a logo.", client=f"Client {client}"))
        studio.invoice()
    assert studio.parts(quote)["start"].invoice_number == 3
    assert [entry.reference for entry in ledger.open_entries(studio.company_id, "receivable")] == [
        "Invoice 1",
        "Invoice 2",
        "Invoice 3",
    ]


def test_the_check_of_all_records_finds_a_wrong_bill(studio):
    quote = studio.job()
    studio.invoice()
    assert problems(studio) == []
    studio.parts(quote)["start"].amount_minor -= 1
    db.session.flush()
    found = " ".join(problems(studio))
    assert "parts add up to" in found and "is owed" in found


# --- The reminder ---------------------------------------------------------------------------------


def test_an_unpaid_invoice_is_in_the_reminders_with_its_number(studio):
    quote = studio.job()
    studio.invoice()
    client = db.session.get_one(Contact, quote.contact_id)
    client.attributes = {"pay_within_days": 7}
    db.session.flush()

    studio.days_later(7)
    assert late_payments(get_company(studio.company_id)).to_remind == ()
    studio.days_later(1)
    [late] = late_payments(get_company(studio.company_id)).to_remind
    assert (late.late_minor, late.days_late, late.references) == (FIRST, 1, ("Invoice 1",))

    studio.pays(quote, "start")
    assert late_payments(get_company(studio.company_id)).to_remind == ()
