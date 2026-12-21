"""S7-15: customers and unpaid bills come in from a table (decision D67)."""

import threading
from datetime import date

import pytest
from sqlalchemy import func, select
from studio import set_day

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models.contact import Contact
from app.models.history import AuditEntry
from app.models.ledger import LedgerEntry
from app.services.company.companies import get_company
from app.services.records import ledger
from app.services.records.contacts import create_contact, set_contact_status
from app.services.records.importing import look_at, read_amount, read_date, save
from app.services.records.receivables import late_payments, money_came_in, open_bills
from conftest import make_company, make_user

ME = Actor(kind="user", id="1")
TODAY = date(2026, 12, 14)
HEAD = "Party Name\tMobile No.\tBill No\tBill Date\tBalance (₹)\tArea"
TABLE = "\n".join(
    [
        HEAD,
        "Sharma Store\t98765 43210\t101\t5/3/2026\t₹1,20,000.50\tNorth",
        "Hotel Lotus\t\tINV/26/7\t1-Dec-26\t45,000\tSouth",
        "Sharma Store\t+91 98765 43210\t102\t2026-12-10\tRs. 5,000/-\tNorth",
        "Meera Pillai\t\t\t\t0\tNorth",
    ]
)


@pytest.fixture
def real(app, ctx, monkeypatch):
    company_id = make_company(app, make_user(app), is_sample=False)
    set_day(monkeypatch, TODAY)
    return company_id


def count(model, company_id, *where) -> int:
    query = select(func.count()).select_from(model).where(model.company_id == company_id, *where)
    return db.session.scalar(query)


def table(*rows: str, head="Name,Phone,Email,Amount,Date,Bill no,What for") -> str:
    return "\n".join([head, *rows])


def problems(company_id, *rows, **more) -> list[tuple[int, str]]:
    return [(each.line, each.text) for each in look_at(company_id, table(*rows, **more)).problems]


# --- What it understands ------------------------------------------------------------------


def test_a_table_from_excel_is_understood_and_nothing_is_saved(real):
    look = look_at(real, TABLE)

    assert look.problems == []
    assert [(c.written, c.meaning) for c in look.columns] == [
        ("Party Name", "name"),
        ("Mobile No.", "phone"),
        ("Bill No", "reference"),
        ("Bill Date", "date"),
        ("Balance (₹)", "amount"),
        ("Area", None),
    ]
    first, hotel, second, meera = look.lines
    assert (first.line, first.name, first.phone) == (2, "Sharma Store", "98765 43210")
    assert (first.amount_minor, first.on, first.reference) == (
        1_20_000_50,
        date(2026, 3, 5),
        "Bill 101",
    )
    assert (hotel.reference, hotel.on) == ("INV/26/7", date(2026, 12, 1))
    # The same customer, though the number is written in another way
    assert (first.customer_is_new, second.customer_is_new) == (True, False)
    assert (meera.customer_is_new, meera.bill_is_new) == (True, None)
    assert (look.new_customers, len(look.new_bills)) == (3, 3)
    assert look.total_minor == 1_20_000_50 + 45_000_00 + 5_000_00
    assert count(Contact, real) == count(LedgerEntry, real) == 0


@pytest.mark.parametrize(
    ("text", "paise"),
    [
        ("₹1,20,000.50", 1_20_000_50),
        ("120,000.5", 1_20_000_50),
        ("120000", 1_20_000_00),
        ("Rs. 5,000/-", 5_000_00),
        ("INR 5000", 5_000_00),
        ("5000 ₹", 5_000_00),
        ("7,500.00 Dr", 7_500_00),
        ("1,00,00,000", 1_00_00_000_00),
        ("", 0),
        ("-", 0),
        ("0.00", 0),
    ],
)
def test_amounts_as_people_write_them(text, paise):
    assert read_amount(text) == paise


@pytest.mark.parametrize(
    "text", ["1.200,50", "5,00", "-500", "(500)", "12.345", "5k", "five", "1,2,3", "500 Cr", "₹"]
)
def test_an_amount_that_could_mean_two_things_is_asked_back(text):
    with pytest.raises(ValueError, match="not clear|you owe"):
        read_amount(text)


@pytest.mark.parametrize(
    "text",
    ["5/3/2026", "05-03-2026", "5.3.26", "2026-03-05", "2026-03-05 00:00:00"]
    + ["5 Mar 2026", "5-Mar-26", "5th March 2026", "05 MAR, 2026"],
)
def test_the_day_comes_first(text):
    assert read_date(text) == date(2026, 3, 5)


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("3/25/2026", "month seems to come first"),
        ("31/2/2026", "no such day"),
        ("March", "not clear"),
        ("46086", "not clear"),
        ("5 Foo 2026", "not clear"),
        ("5/3/1026", "too long ago"),
    ],
)
def test_a_wrong_date_is_asked_back(text, says):
    with pytest.raises(ValueError, match=says):
        read_date(text)


@pytest.mark.parametrize("sign", [",", ";", "\t"])
def test_csv_files_with_quotes_and_empty_lines(real, sign):
    rows = [
        ["﻿Customer", "Amount due", "Due date", "Date"],
        [],
        ['"Rao, Pallavi"', '"1,500"', "20/12/2026", "1/12/2026"],
    ]
    look = look_at(real, "\r\n".join(sign.join(row) for row in rows))

    assert look.problems == []
    line = look.lines[0]
    # The number is the one that Excel shows
    assert (line.line, line.name, line.amount_minor) == (3, "Rao, Pallavi", 1_500_00)
    assert line.on == date(2026, 12, 1)
    assert [column.meaning for column in look.columns] == ["name", "amount", None, "date"]


# --- What is wrong ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("row", "says"),
    [
        (",98765 43210,,500,1/12/2026,7,", "name of the customer is missing"),
        ("Total,,,50000,,,", "looks like the sum"),
        ("Ravi,9.87654E+09,,500,1/12/2026,7,", "Excel has shortened"),
        ("Ravi,ask his son,,500,1/12/2026,7,", "does not look like one phone number"),
        ("Ravi,,ravi at home,500,1/12/2026,7,", "does not look like an email"),
        ("Ravi,,,500,,7,", "needs the date of the bill"),
        ("Ravi,,,500,15/12/2026,7,", "in the future"),
        ("Ravi,,,1,500,1/12/2026,7,", "more columns than the first one|not clear"),
        (f"{'R' * 121},,,500,1/12/2026,7,", "too long"),
    ],
)
def test_every_problem_names_its_line(real, row, says):
    import re

    found = problems(real, "Meera,,,100,1/12/2026,1,", row)
    assert [line for line, _ in found] == [3]
    assert re.search(says, found[0][1])


def test_one_wrong_line_and_nothing_is_saved(real):
    text = table("Meera,,,100,1/12/2026,1,", "Ravi,,,abc,1/12/2026,2,", "Anil,,,5,40/1/2026,3,")
    assert [problem.line for problem in look_at(real, text).problems] == [3, 4]

    with pytest.raises(ValidationFailedError, match="Nothing is saved yet. Line 3"):
        save(real, text, actor=ME)

    assert count(Contact, real) == count(LedgerEntry, real) == 0


def test_all_mistakes_of_a_line_are_named_at_once(real):
    found = problems(real, "Meera,12,nowhere,5k,31/2/2026,1,")
    assert [line for line, _ in found] == [2, 2, 2, 2]
    for part in ("5k", "31/2/2026", "phone number", "email address"):
        assert any(part in text for _, text in found), part


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "Paste a table"),
        ("  \n \n", "Paste a table"),
        ("Ravi,500\nMeera,600", "first line has to say"),
        ("Name,Amount", "no customer below"),
        ("Name\n" + "Ravi\n" * 501, "at most 500"),
        ("Name\n" + "x" * 300_001, "too long"),
    ],
)
def test_what_is_not_a_table_is_refused(real, text, says):
    with pytest.raises(ValidationFailedError, match=says):
        look_at(real, text)


def test_the_same_bill_twice_in_one_table(real):
    found = problems(
        real,
        "Ravi,,,500,1/12/2026,7,",
        "Ravi,,,500,1/12/2026,7,",
        "Ravi,,,200,1/12/2026,,chairs",
        "Ravi,,,200,1/12/2026,,chairs",
        "Ravi,,,200,1/12/2026,,tables",
    )
    assert found == [
        (3, "This bill stands in line 2 already."),
        (
            5,
            "This bill stands in line 4 already. If these are two bills, give each one a number.",
        ),
    ]


# --- Saving -------------------------------------------------------------------------------


def test_the_bills_are_owed_and_the_late_ones_are_reminded(real):
    save(real, TABLE, actor=ME)

    company = get_company(real)
    assert ledger.totals(real).owed_to_you_minor == 1_70_000_50
    assert [(b.name, b.bill.reference, b.is_late) for b in open_bills(company)] == [
        ("Sharma Store", "Bill 101", True),
        ("Hotel Lotus", "INV/26/7", False),
        ("Sharma Store", "Bill 102", False),
    ]
    late = late_payments(company).to_remind
    assert [(who.name, who.references) for who in late] == [("Sharma Store", ("Bill 101",))]
    audited = select(AuditEntry.details).where(
        AuditEntry.company_id == real, AuditEntry.action == "records.imported"
    )
    assert db.session.scalars(audited).all() == [
        {"customers": 3, "bills": 3, "total_minor": 1_70_000_50}
    ]
    # They are the owner's own records, not made-up ones
    assert count(Contact, real, Contact.data_origin == "generated") == 0


def test_twice_doubles_nothing_also_after_a_payment(real):
    save(real, TABLE, actor=ME)
    bill = open_bills(get_company(real))[0].bill
    money_came_in(real, bill.id, bill.open_minor, on=TODAY, actor=ME)

    again = save(real, TABLE, actor=ME)

    assert (again.new_customers, again.new_bills, again.total_minor) == (0, [], 0)
    assert [line.bill_is_new for line in again.lines] == [False, False, False, None]
    assert count(Contact, real) == 3
    assert count(LedgerEntry, real, LedgerEntry.kind == "receivable") == 3


def test_without_numbers_twice_doubles_nothing_either(real):
    text = table("Ravi,,,500,1/12/2026,,", "Ravi,,,200,1/12/2026,,chairs")
    save(real, text, actor=ME)
    save(real, text, actor=ME)
    assert count(LedgerEntry, real) == 2


def test_a_longer_table_brings_only_what_is_new(real):
    save(real, TABLE, actor=ME)
    look = save(real, f"{TABLE}\nHotel Lotus\t\tINV/26/8\t11/12/2026\t900\tSouth", actor=ME)

    assert (look.new_customers, len(look.new_bills), look.total_minor) == (0, 1, 900_00)
    assert count(Contact, real) == 3


def test_a_bill_with_another_amount_is_asked_back(real):
    save(real, table("Ravi,,,500,1/12/2026,7,"), actor=ME)
    found = problems(real, "Ravi,,,300,1/12/2026,7,")
    assert [line for line, _ in found] == [2]
    assert "Bill 7 of Ravi is here already, with ₹500" in found[0][1]


def test_two_at_the_same_moment_save_it_once(app, real):
    db.session.remove()
    errors = []

    def click():
        with app.app_context():
            try:
                save(real, TABLE, actor=ME)
            except Exception as error:  # noqa: BLE001
                errors.append(error)
            db.session.remove()

    threads = [threading.Thread(target=click) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert count(Contact, real) == 3
    assert count(LedgerEntry, real) == 3


# --- Who is who ---------------------------------------------------------------------------


def test_two_people_with_the_same_name_are_told_apart_by_their_numbers(real):
    rows = ["Ravi,98765 00001,,100,1/12/2026,1,", "ravi,98765 00002,,200,1/12/2026,2,"]
    look = save(real, table(*rows), actor=ME)
    assert look.new_customers == 2
    assert save(real, table(*rows), actor=ME).new_customers == 0

    found = problems(real, "Ravi,,,300,1/12/2026,3,")
    assert "more than one customer called Ravi" in found[0][1]


def test_a_name_without_a_number_before_two_people_is_asked_back(real):
    found = problems(
        real,
        "Ravi,,,300,1/12/2026,3,",
        "Ravi,98765 00001,,100,1/12/2026,1,",
        "Ravi,98765 00002,,200,1/12/2026,2,",
    )
    assert [line for line, _ in found] == [2]


def test_a_customer_who_is_there_gets_the_bill(real):
    known = create_contact(real, kind="client", name="Ravi", phone="98765 00001", actor=ME)
    look = save(real, table("RAVI,09876500001,r@example.com,100,1/12/2026,1,"), actor=ME)

    assert look.new_customers == 0
    assert db.session.scalars(select(LedgerEntry.contact_id)).one() == known.id


def test_suppliers_and_archived_customers_are_not_meant(real):
    create_contact(real, kind="supplier", name="Ravi", actor=ME)
    old = create_contact(real, kind="customer", name="Ravi", actor=ME)
    set_contact_status(real, old.id, "archived", actor=ME)

    assert save(real, table("Ravi,,,100,1/12/2026,1,"), actor=ME).new_customers == 1


def test_a_sample_company_takes_no_real_customers(app, ctx):
    sample = make_company(app, make_user(app))
    for work in (look_at, lambda *args: save(*args, actor=ME)):
        with pytest.raises(AppError, match="do not belong in a sample"):
            work(sample, TABLE)
    assert count(Contact, sample) == 0


def test_companies_do_not_see_each_others_customers(app, real):
    save(real, TABLE, actor=ME)
    other = make_company(app, make_user(app, "other@example.com"), is_sample=False)
    assert look_at(other, TABLE).new_customers == 3
