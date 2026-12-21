"""S7-02 to S7-07: from what a client wrote to a quote that the owner approved."""

from datetime import date, timedelta

import pytest
from sqlalchemy import select
from studio import CAFE, CAFE_READING, LETTER, TODAY, USER, reading

from app.core.errors import AppError, ValidationFailedError
from app.extensions import db
from app.models.contact import Contact
from app.models.history import AuditEntry
from app.packs.client_work.enquiries import NewClient, add_enquiry, progress_of
from app.packs.client_work.prices import add_price_item, change_price_item, price_list
from app.packs.client_work.quotes import lines_of
from app.services.records import ledger
from app.services.records.contacts import create_contact
from desk import at_once


def stage(studio, enquiry):
    return progress_of(studio.company_id, [enquiry])[enquiry.id].stage


# --- The worked example of the board --------------------------------------------------------------


def test_the_example_of_the_board(studio):
    enquiry = studio.enquiry()
    assert stage(studio, enquiry) == "new"

    task = studio.prepare(enquiry)
    assert stage(studio, enquiry) == "preparing"
    studio.work()

    request = studio.request(task)
    card = request.card["quote"]
    assert stage(studio, enquiry) == "to_approve"
    assert [(line["name"], line["quantity"], line["total_minor"]) for line in card["lines"]] == [
        ("Logo", "1", 12_000_00),
        ("Website page", "7", 49_000_00),
        ("Social media", "3", 54_000_00),
    ]
    assert card["total_minor"] == 1_15_000_00
    assert card["parts"] == [
        {"key": "start", "amount_minor": 38_333_00},
        {"key": "middle", "amount_minor": 38_333_00},
        {"key": "end", "amount_minor": 38_334_00},
    ]
    assert card["valid_until"] == "2026-12-29"
    assert request.card["warnings"] == [
        'You have no price for this: "photos of our food".',
        'The client asks for a lower price: "Any discount possible?". None is given. With '
        '"Change" you can give one, for example "10 percent less".',
        'The client writes about a date: "We open on 1 March". The quote promises none.',
        "The client wrote no number for Logo, so it is 1.",
    ]
    assert request.summary == "Quote for Green Leaf Cafe: ₹1,15,000."
    assert request.amount_minor is None and "money" not in request.card

    studio.decide()

    [quote] = studio.quotes()
    assert (quote.number, quote.total_minor, quote.status) == (1, 1_15_000_00, "sent")
    assert quote.valid_until == date(2026, 12, 29)
    assert stage(studio, enquiry) == "quoted"
    # A quote is not money yet
    assert not ledger.has_entries(studio.company_id)


def test_the_letter_holds_the_figures_of_the_code(studio):
    assert studio.quote().letter == (
        "Hello Green Leaf Cafe,\n\n"
        f"{LETTER['opening']}\n\n"
        "- Logo: 1 x ₹12,000 = ₹12,000\n"
        "- Website page: 7 pages x ₹7,000 = ₹49,000\n"
        "- Social media: 3 months x ₹18,000 = ₹54,000\n"
        "Total: ₹1,15,000\n\n"
        "You pay in parts:\n"
        "- ₹38,333 before the start\n"
        "- ₹38,333 when half of the work is done\n"
        "- ₹38,334 when the work is finished\n\n"
        'Not part of this quote: "photos of our food".\n\n'
        "This quote is valid until 29 December 2026.\n\n"
        f"{LETTER['closing']}\n\n"
        "Banyan Studio"
    )


def test_a_quote_costs_two_calls_and_goes_through_the_ceo(studio):
    task = studio.prepare(studio.enquiry())
    outcomes = studio.work()

    assert len(studio.asked) == 2
    assert outcomes[0] == "waiting for colleagues" and outcomes[-1] == "waiting for the owner"
    assert task.assignee_id == studio.member("ceo").id
    assert [each["name"] for each in studio.request().card["colleagues"]] == [
        "Kabir",
        "Rohan",
        "Kabir",
    ]
    assert task.title == "Quote for Green Leaf Cafe"


def test_the_model_never_sees_names_or_prices(studio):
    create_contact(studio.company_id, kind="client", name="Meera Rao", actor=USER)
    text = (
        "Green Leaf Cafe here, Meera Rao sent us. A logo please. Call +91 98765 43210 or write "
        "to farah@greenleaf.example."
    )
    studio.reads = [reading({"Logo": (1, "A logo")})]
    studio.prepare(studio.enquiry(text))
    studio.work()

    asked = "\n".join(str(request) for request in studio.asked)
    for secret in (CAFE, "Meera", "98765", "greenleaf", "12,000", "1200000"):
        assert secret not in asked
    assert "the client here, a customer sent us" in asked


# --- Several at once, and twice -------------------------------------------------------------------


def test_two_enquiries_run_side_by_side_and_do_not_mix(studio):
    first = studio.enquiry()
    second = studio.enquiry("We want a logo for our school.", client="Sunrise School")
    studio.reads = [CAFE_READING, reading({"Logo": (1, "a logo")})]
    one, two = studio.prepare(first), studio.prepare(second)
    assert one.id != two.id
    studio.work()

    assert studio.request(one).card["quote"]["client"] == CAFE
    assert studio.request(two).card["quote"]["client"] == "Sunrise School"
    assert studio.request(two).card["quote"]["total_minor"] == 12_000_00

    studio.decide(task=two)
    studio.decide(task=one)
    assert [(quote.number, quote.enquiry_id) for quote in studio.quotes()] == [
        (1, second.id),
        (2, first.id),
    ]


def test_starting_twice_gives_the_same_work(studio):
    enquiry = studio.enquiry()
    assert studio.prepare(enquiry).id == studio.prepare(enquiry).id
    studio.work()
    assert len(studio.tasks("cw.quote")) == 1

    studio.decide()
    with pytest.raises(AppError, match="Quote 1 is there") as refused:
        studio.prepare(enquiry)
    assert refused.value.code == "already_quoted"


def test_approving_twice_at_the_same_moment_makes_one_quote(app, studio):
    studio.prepare(studio.enquiry())
    studio.work()
    request_id = studio.request().id
    db.session.commit()

    answers = at_once(app, studio.company_id, request_id, ["approve"] * 4)

    assert answers == ["approved"] * 4
    assert len(studio.quotes()) == 1


def test_numbers_have_no_gaps_when_several_are_approved_at_once(app, studio):
    import threading

    from app.services.work.approvals import decide

    studio.reads = [reading({"Logo": (1, "a logo")})]
    for name in ("A", "B", "C", "D"):
        studio.prepare(studio.enquiry("We need a logo.", client=f"Client {name}"))
    studio.work()
    from app.models.control import Approval

    ids = list(db.session.scalars(select(Approval.id)))
    company_id = studio.company_id
    db.session.commit()
    together = threading.Barrier(len(ids))

    def click(request_id):
        with app.app_context():
            together.wait(timeout=10)
            decide(company_id, request_id, "approve", actor=USER)
            db.session.remove()

    clicks = [threading.Thread(target=click, args=(each,)) for each in ids]
    for each in clicks:
        each.start()
    for each in clicks:
        each.join(timeout=30)

    assert [quote.number for quote in studio.quotes()] == [1, 2, 3, 4]


# --- The price list changes -----------------------------------------------------------------------


def test_a_price_that_changed_meanwhile_gives_a_new_request(studio):
    task = studio.prepare(studio.enquiry())
    studio.work()
    logo = studio.items["Logo"]
    change_price_item(studio.company_id, logo, price_minor=15_000_00, actor=USER)

    assert studio.decide().status == "outdated"
    assert studio.quotes() == []
    studio.work()

    request = studio.request(task)
    assert request.card["because"] == (
        "You changed the price of Logo: it was ₹12,000 and is ₹15,000 now."
    )
    assert request.card["quote"]["total_minor"] == 1_18_000_00
    studio.decide()
    assert studio.quotes()[0].total_minor == 1_18_000_00
    # The text was read only once
    assert len(studio.tasks("cw.read_enquiry")) == 1


def test_a_line_that_was_put_away_is_left_out_and_told(studio):
    task = studio.prepare(studio.enquiry())
    studio.work()
    change_price_item(studio.company_id, studio.items["Logo"], status="archived", actor=USER)
    studio.decide()
    studio.work()

    card = studio.request(task).card
    assert [line["name"] for line in card["quote"]["lines"]] == ["Website page", "Social media"]
    assert "Logo is not in your price list any more." in card["warnings"]


def test_an_approved_quote_keeps_its_prices(studio):
    quote = studio.quote()
    change_price_item(
        studio.company_id, studio.items["Logo"], name="Brand", price_minor=1, actor=USER
    )

    line = lines_of(studio.company_id, [quote.id])[quote.id][0]
    assert (line.name, line.price_minor) == ("Logo", 12_000_00)


# --- No from the owner, and old quotes ------------------------------------------------------------


def test_after_a_no_the_quote_can_be_prepared_again(studio):
    enquiry = studio.enquiry()
    studio.prepare(enquiry)
    studio.work()
    studio.decide("reject")
    assert stage(studio, enquiry) == "new" and studio.quotes() == []

    assert studio.quote(enquiry).number == 1


def test_a_quote_that_is_too_old_is_replaced_by_a_new_one(studio):
    enquiry = studio.enquiry()
    studio.quote(enquiry)
    studio.days_later(15)
    with pytest.raises(AppError):
        studio.prepare(enquiry)
    studio.days_later(1)

    studio.quote(enquiry)

    assert [(quote.number, quote.status) for quote in studio.quotes()] == [
        (1, "replaced"),
        (2, "sent"),
    ]


# --- Without the AI, or when it fails -------------------------------------------------------------


def test_the_owner_chooses_the_lines_and_nobody_reads_the_text(studio):
    studio.company.is_sample = False
    db.session.commit()
    studio.prepare(studio.enquiry(), {"Logo": 2, "Social media": "1.5"})
    studio.work()

    assert studio.asked == []
    card = studio.request().card
    assert card["quote"]["total_minor"] == 24_000_00 + 27_000_00
    assert card["warnings"] == []
    assert card["quote"]["letter"].startswith(
        "Hello Green Leaf Cafe,\n\nThank you for your enquiry. Here is our quote"
    )
    studio.decide()
    assert studio.quotes()[0].total_minor == 51_000_00


def test_a_real_company_that_chose_no_lines_is_asked_to(studio):
    studio.company.is_sample = False
    db.session.commit()
    enquiry = studio.enquiry()
    studio.prepare(enquiry)
    studio.work()

    progress = progress_of(studio.company_id, [enquiry])[enquiry.id]
    assert progress.stage == "needs_help"
    assert "Please choose the lines of your price list yourself." in progress.stuck.status_reason
    assert studio.asked == []

    # The owner does it, and the same work goes on
    task = studio.prepare(enquiry, {"Logo": 1})
    # A second click changes nothing; other lines come too late
    assert studio.prepare(enquiry, {"Logo": 1}).id == task.id
    with pytest.raises(AppError, match="working on this enquiry already"):
        studio.prepare(enquiry, {"Logo": 2})
    studio.work()
    assert studio.request(task).card["quote"]["total_minor"] == 12_000_00


def test_nothing_is_taken_over_while_the_text_is_being_read(studio):
    enquiry = studio.enquiry()
    studio.prepare(enquiry)
    with pytest.raises(AppError) as refused:
        studio.prepare(enquiry, {"Logo": 1})
    assert refused.value.code == "already_working"


def test_an_enquiry_about_nothing_we_sell_asks_the_owner(studio):
    enquiry = studio.enquiry("Do you sell used cars?")
    studio.reads = [reading({}, no_price=["used cars"])]
    studio.prepare(enquiry)
    studio.work()

    stuck = progress_of(studio.company_id, [enquiry])[enquiry.id].stuck
    assert "I found nothing of your price list" in stuck.status_reason
    # "Needs you" lists the part by its title, so it has to say whose enquiry it is.
    assert stuck.title.endswith(": Green Leaf Cafe")


def test_an_empty_price_list_is_said_before_any_work(studio):
    enquiry = studio.enquiry()
    for item in price_list(studio.company_id):
        change_price_item(studio.company_id, item.id, status="archived", actor=USER)
    with pytest.raises(AppError) as refused:
        studio.prepare(enquiry)
    assert refused.value.code == "no_prices"


# --- Rohan looks at the client --------------------------------------------------------------------


def owes(studio, amount_minor, days_ago):
    client = db.session.scalar(select(Contact).where(Contact.name == CAFE))
    return ledger.record_receivable(
        studio.company_id,
        amount_minor,
        contact_id=client.id,
        category="sales",
        on=TODAY - timedelta(days=days_ago),
        description="Old job",
        actor=USER,
    )


@pytest.mark.parametrize(
    ("bills", "says", "warns"),
    [
        ([], "This is a new client. Nothing is open.", False),
        ([(5_000_00, 3)], "This client still owes ₹5,000, and nothing of it is late.", False),
        ([(5_000_00, 3), (2_000_50, 40)], "This client is late with ₹2,000.50.", True),
    ],
)
def test_rohan_says_what_the_ledger_says(studio, bills, says, warns):
    enquiry = studio.enquiry()
    for amount_minor, days_ago in bills:
        owes(studio, amount_minor, days_ago)
    studio.prepare(enquiry)
    studio.work()

    [check] = studio.tasks("cw.client_check")
    assert check.result["headline"] == says
    assert check.result["open_minor"] == sum(amount for amount, _ in bills)
    assert (says in studio.request().card["warnings"]) == warns


def test_a_client_who_paid_is_known(studio):
    enquiry = studio.enquiry()
    bill = owes(studio, 100_00, 5)
    ledger.receive_payment(
        studio.company_id, bill.id, 100_00, on=TODAY, description="Paid", actor=USER
    )
    studio.prepare(enquiry)
    studio.work()
    assert studio.tasks("cw.client_check")[0].result["headline"] == (
        "This client has paid everything."
    )


# --- Enquiries ------------------------------------------------------------------------------------


def test_a_double_click_gives_one_enquiry(studio):
    import uuid

    request_id = uuid.uuid4()
    first, is_new = add_enquiry(
        studio.company_id, client=NewClient("A"), text="Hi", request_id=request_id, actor=USER
    )
    again, again_new = add_enquiry(
        studio.company_id, client=NewClient("A"), text="Hi", request_id=request_id, actor=USER
    )
    assert (first.id, is_new, again_new) == (again.id, True, False)
    assert len(db.session.scalars(select(Contact).where(Contact.name == "A")).all()) == 1


def test_a_known_client_is_not_written_down_twice(studio):
    first = studio.enquiry(client=CAFE)
    assert studio.enquiry(client="green leaf cafe").contact_id == first.contact_id
    other = add_enquiry(
        studio.company_id, client=NewClient(CAFE, phone="12345678"), text="Hi", actor=USER
    )[0]
    assert other.contact_id != first.contact_id


@pytest.mark.parametrize("text", ["", "   \n ", "x" * 4001])
def test_an_empty_or_very_long_text_is_refused(studio, text):
    with pytest.raises(ValidationFailedError) as refused:
        studio.enquiry(text)
    assert refused.value.fields[0]["field"] == "text"


# --- The price list -------------------------------------------------------------------------------


@pytest.mark.parametrize("price", [0, -5, 1.5, True, 10_000_000_01])
def test_a_price_is_a_whole_number_of_paise(studio, price):
    with pytest.raises(ValidationFailedError):
        add_price_item(studio.company_id, name="X", unit="each", price_minor=price, actor=USER)


def test_one_name_is_one_line(studio):
    with pytest.raises(AppError, match="already") as refused:
        add_price_item(studio.company_id, name=" logo ", unit="each", price_minor=1, actor=USER)
    assert refused.value.status == 409

    # A line that was put away gives its name free, until it comes back
    change_price_item(studio.company_id, studio.items["Logo"], status="archived", actor=USER)
    add_price_item(studio.company_id, name="Logo", unit="each", price_minor=1, actor=USER)
    with pytest.raises(AppError):
        change_price_item(studio.company_id, studio.items["Logo"], status="active", actor=USER)


def test_a_changed_price_stands_in_the_audit_log(studio):
    change_price_item(studio.company_id, studio.items["Logo"], price_minor=100, actor=USER)
    # The same again is no change
    change_price_item(studio.company_id, studio.items["Logo"], price_minor=100, actor=USER)

    [entry] = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "cw.price_item_changed")
    )
    assert entry.details["before"]["price_minor"] == 12_000_00
    assert entry.details["after"]["price_minor"] == 100
